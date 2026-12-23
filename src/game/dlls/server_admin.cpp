//=========================================================
// server_admin.cpp - permission levels and admin commands
//
// The server alone decides. A level belongs to a player slot from the moment the player has proved who they are:
// - the player who hosts from the game is the owner: the engine gives their address as "loopback"
// - "admin grant" asks the player's game for a key pair. The secret half stays in its admin_keys.txt, encrypted for the
//   Windows account; the public half goes to admins.txt here. On every connection the server sends a random challenge,
//   which the client signs (signature.h).
// The engine reads two physics info keys, which only the server can set: "perm" (the level) and "cheat". It writes one,
// "uid": the ID that the player's engine makes from the hardware, hashed with the address of the server. For bans.
// All commands are "admin <command>", in the console of a player or of the server, or "/<command>" in the chat.
// See docs/development/SERVER_ADMINISTRATION.md.
//=========================================================
#include	<stdlib.h>
#include	<time.h>
#include	<stdarg.h>
#include	<ctype.h>

#include	"extdll.h"
#include	"util.h"
#include	"cbase.h"
#include	"player.h"
#include	"weapons.h"
#include	"gamerules.h"
#include	"game.h"
#include	"server_admin.h"
#include	"signature.h"

extern int gmsgAdminAuth;
extern int gEvilImpulse101;

#define ADMINS_FILE		"admins.txt"
#define BANS_FILE		"id_bans.txt"
#define MAX_ADMINS		64
#define MAX_ID_BANS		256
#define MAX_MUTED		32
#define ENTITY_RESERVE	300		// "admin spawn" leaves this many for the game
#define CHAT_BURST		5
#define CHAT_INTERVAL	0.75	// seconds for one more line

enum { AUTH_CHALLENGE = 1, AUTH_MAKE_KEY = 2 };

static const char *g_rgpszLevels[] = { "player", "moderator", "admin", "gamemaster", "owner", "console" };

typedef struct
{
	int		iLevel;
	BOOL	fHost;
	char	szAddress[64];		// without the port
	char	szId[33];			// "uid", or empty
	char	szChallenge[33];	// waiting for the answer to this
	BOOL	fGranting;			// the answer brings a new key for iLevel
	char	szKey[SIG_HEX + 1];	// public, the one that was proved
	float	flChatTokens;
	float	flChatTime;
} permission_t;

static permission_t g_Permissions[33];	// by entity index
static char g_szMuted[MAX_MUTED][64];	// see PersonOf
static BOOL g_fActive;
static float g_flPublishedCheats = -1;
static float g_flPublishedAdmins = -1;

typedef struct
{
	int		iLevel;
	char	szKey[SIG_HEX + 1];
	char	szName[32];
} adminrecord_t;

typedef struct
{
	long long	iEnd;			// time(), 0: for ever
	char		szId[33];
	char		szName[32];
} idban_t;

typedef struct
{
	int		argc;
	char	argv[10][128];
} adminargs_t;

typedef struct
{
	const char	*pszName;
	const char	*pszUsage;
	int			iLevel;
	const char	*pszHelp;
	void		(*pfnRun)( CBasePlayer *pActor, adminargs_t &args );	// NULL: a console command of its own
} admincommand_t;

static BOOL g_fReplyInChat;

//=========================================================
// Tools
//=========================================================
static permission_t *PermissionOf( edict_t *pEntity )
{
	int i = pEntity ? ENTINDEX( pEntity ) : 0;
	return ( i >= 1 && i < ARRAYSIZE( g_Permissions ) && i <= gpGlobals->maxClients ) ? &g_Permissions[i] : NULL;
}

static CBasePlayer *PlayerAt( int i )
{
	CBaseEntity *pPlayer = UTIL_PlayerByIndex( i );
	return ( pPlayer && pPlayer->IsPlayer() && ( pPlayer->pev->flags & FL_CLIENT ) ) ? (CBasePlayer *)pPlayer : NULL;
}

int PlayerPermission( CBaseEntity *pPlayer )
{
	permission_t *pPerm = pPlayer ? PermissionOf( pPlayer->edict() ) : NULL;
	if ( !pPerm || gpGlobals->maxClients <= 1 )
		return PERM_PLAYER;
	if ( pPerm->fHost )
		return PERM_OWNER;
	return sv_player_admins.value ? pPerm->iLevel : PERM_PLAYER;
}

BOOL PlayerMayCheat( CBaseEntity *pPlayer )
{
	if ( CVAR_GET_FLOAT( "sv_cheats" ) )
		return TRUE;
	return gpGlobals->maxClients > 1 && ( coop_cheats.value || PlayerPermission( pPlayer ) >= PERM_GAMEMASTER );
}

static int LevelOf( CBasePlayer *pActor )
{
	return pActor ? PlayerPermission( pActor ) : PERM_CONSOLE;
}

static const char *NameOf( CBasePlayer *pPlayer )
{
	return pPlayer ? STRING( pPlayer->pev->netname ) : "The server";
}

static void Reply( CBasePlayer *pActor, const char *pszFormat, ... )
{
	char szText[512];
	va_list args;
	va_start( args, pszFormat );
	_vsnprintf( szText, sizeof( szText ) - 1, pszFormat, args );
	va_end( args );
	szText[ sizeof( szText ) - 1 ] = 0;

	if ( !pActor )
	{
		g_engfuncs.pfnServerPrint( szText );
		return;
	}
	CLIENT_PRINTF( pActor->edict(), print_console, szText );
	if ( g_fReplyInChat )
	{
		// the first line: the rest would push everything else away
		szText[120] = 0;
		ClientPrint( pActor->pev, HUD_PRINTTALK, szText );
		g_fReplyInChat = FALSE;
	}
}

static void LogAction( CBasePlayer *pActor, const char *pszWhat, adminargs_t &args )
{
	char szLine[512];
	if ( pActor )
		_snprintf( szLine, sizeof( szLine ) - 1, "Admin: \"%s\" #%d %s (%s) %s:", NameOf( pActor ), GETPLAYERUSERID( pActor->edict() ),
			PermissionOf( pActor->edict() )->szAddress, g_rgpszLevels[ LevelOf( pActor ) ], pszWhat );
	else
		_snprintf( szLine, sizeof( szLine ) - 1, "Admin: console %s:", pszWhat );
	szLine[ sizeof( szLine ) - 1 ] = 0;

	for ( int i = 0; i < args.argc; i++ )
	{
		strncat( szLine, " ", sizeof( szLine ) - strlen( szLine ) - 1 );
		strncat( szLine, args.argv[i], sizeof( szLine ) - strlen( szLine ) - 1 );
	}
	strncat( szLine, "\n", sizeof( szLine ) - strlen( szLine ) - 1 );
	UTIL_LogPrintf( "%s", szLine );
	if ( pActor )
		g_engfuncs.pfnServerPrint( szLine );
}

// Text that goes into a console command: nothing that could end the string or start another command
static void CleanText( char *psz )
{
	for ( ; *psz; psz++ )
	{
		if ( (unsigned char)*psz < 32 || strchr( "\"';$\\%", *psz ) )
			*psz = ' ';
	}
}

static void JoinArgs( adminargs_t &args, int iFirst, char *pszOut, int iSize )
{
	pszOut[0] = 0;
	for ( int i = iFirst; i < args.argc; i++ )
	{
		if ( i > iFirst )
			strncat( pszOut, " ", iSize - strlen( pszOut ) - 1 );
		strncat( pszOut, args.argv[i], iSize - strlen( pszOut ) - 1 );
	}
	CleanText( pszOut );
}

// "#12" or "12" is a user id, else a name, or a part of one that fits only one player
static CBasePlayer *FindPlayer( CBasePlayer *pActor, const char *psz )
{
	if ( pActor && !stricmp( psz, "me" ) )
		return pActor;

	const char *pszNumber = psz[0] == '#' ? psz + 1 : psz;
	BOOL fNumber = pszNumber[0] && strspn( pszNumber, "0123456789" ) == strlen( pszNumber );
	CBasePlayer *pFound = NULL;
	int iFound = 0;
	int i;

	for ( i = 1; fNumber && i <= gpGlobals->maxClients; i++ )
	{
		CBasePlayer *pPlayer = PlayerAt( i );
		if ( pPlayer && GETPLAYERUSERID( pPlayer->edict() ) == atoi( pszNumber ) )
			return pPlayer;
	}
	for ( i = 1; psz[0] && psz[0] != '#' && i <= gpGlobals->maxClients; i++ )
	{
		CBasePlayer *pPlayer = PlayerAt( i );
		if ( !pPlayer )
			continue;
		if ( !stricmp( NameOf( pPlayer ), psz ) )
			return pPlayer;

		char szName[64], szPart[128];
		strncpy( szName, NameOf( pPlayer ), sizeof( szName ) - 1 );
		szName[ sizeof( szName ) - 1 ] = 0;
		strcpy( szPart, psz );
		if ( strstr( _strlwr( szName ), _strlwr( szPart ) ) )
		{
			pFound = pPlayer;
			iFound++;
		}
	}
	if ( iFound == 1 )
		return pFound;
	Reply( pActor, iFound ? "\"%s\" fits several players. Use the number from \"admin players\".\n" : "There is no player \"%s\". See \"admin players\".\n", psz );
	return NULL;
}

// The player that args[i] names, else the one who asks. The console of a listen server speaks for its host.
static CBasePlayer *TargetPlayer( CBasePlayer *pActor, adminargs_t &args, int i )
{
	if ( args.argc > i )
		return FindPlayer( pActor, args.argv[i] );
	if ( !pActor && !IS_DEDICATED_SERVER() )
		pActor = PlayerAt( 1 );
	if ( !pActor )
		Reply( NULL, "Which player?\n" );
	return pActor;
}

// Nobody acts against somebody of the same or a higher level
static BOOL MayActOn( CBasePlayer *pActor, CBasePlayer *pTarget )
{
	if ( pTarget == pActor || LevelOf( pActor ) > LevelOf( pTarget ) )
		return TRUE;
	Reply( pActor, "%s is %s: your level is not high enough.\n", NameOf( pTarget ), g_rgpszLevels[ LevelOf( pTarget ) ] );
	return FALSE;
}

static void Publish( edict_t *pEntity )
{
	CBaseEntity *pPlayer = CBaseEntity::Instance( pEntity );
	char szLevel[8];
	sprintf( szLevel, "%d", PlayerPermission( pPlayer ) );
	g_engfuncs.pfnSetPhysicsKeyValue( pEntity, "perm", szLevel );
	g_engfuncs.pfnSetPhysicsKeyValue( pEntity, "cheat", PlayerMayCheat( pPlayer ) ? "1" : "0" );
}

static void MakeChallenge( char *pszOut )		// 128 random bits
{
	for ( int i = 0; i < 4; i++ )
	{
		unsigned int iRandom = 0;
		rand_s( &iRandom );
		sprintf( pszOut + i * 8, "%08x", iRandom );
	}
}

//=========================================================
// admins.txt: one line for each admin, "<level> <key> <name>"
//=========================================================
static void AdminsPath( char *pszOut )
{
	GET_GAME_DIR( pszOut );
	strcat( pszOut, "/" ADMINS_FILE );
}

static int LoadAdmins( adminrecord_t *pRecords )
{
	char szPath[300], szLine[256];
	AdminsPath( szPath );
	FILE *pFile = fopen( szPath, "r" );
	if ( !pFile )
		return 0;

	int iCount = 0;
	while ( iCount < MAX_ADMINS && fgets( szLine, sizeof( szLine ), pFile ) )
	{
		adminrecord_t *pRecord = &pRecords[iCount];
		memset( pRecord, 0, sizeof( *pRecord ) );
		if ( sscanf( szLine, "%d %128s %31[^\r\n]", &pRecord->iLevel, pRecord->szKey, pRecord->szName ) >= 2
			&& pRecord->iLevel > PERM_PLAYER && pRecord->iLevel <= PERM_OWNER && SigIsHex( pRecord->szKey, SIG_HEX ) )
			iCount++;
	}
	fclose( pFile );
	return iCount;
}

static BOOL SaveAdmins( const adminrecord_t *pRecords, int iCount )
{
	char szPath[300];
	AdminsPath( szPath );
	FILE *pFile = fopen( szPath, "w" );
	if ( !pFile )
		return FALSE;
	fprintf( pFile, "// Written by \"admin grant\". Level, public key, name.\n" );
	for ( int i = 0; i < iCount; i++ )
		fprintf( pFile, "%d %s %s\n", pRecords[i].iLevel, pRecords[i].szKey, pRecords[i].szName );
	fclose( pFile );
	return TRUE;
}

static int FindRecord( const adminrecord_t *pRecords, int iCount, const char *pszKey )
{
	for ( int i = 0; pszKey[0] && i < iCount; i++ )
	{
		if ( !strcmp( pRecords[i].szKey, pszKey ) )
			return i;
	}
	return -1;
}

static void SendAuth( CBasePlayer *pPlayer, int iType, const char *pszText )
{
	MESSAGE_BEGIN( MSG_ONE, gmsgAdminAuth, NULL, pPlayer->pev );
		WRITE_BYTE( iType );
		WRITE_STRING( pszText );
	MESSAGE_END();
}

// The key that the client made after "admin grant". The signature shows that it has the secret half.
static void AcceptKey( CBasePlayer *pPlayer, const char *pszKey, const char *pszSignature )
{
	permission_t *pPerm = PermissionOf( pPlayer->edict() );
	if ( !pPerm || !pPerm->fGranting )
		return;
	pPerm->fGranting = FALSE;

	adminargs_t args = { 0 };
	static adminrecord_t records[MAX_ADMINS];
	int iCount = LoadAdmins( records );
	if ( !SigVerify( pszKey, pPerm->szChallenge, pszSignature ) || FindRecord( records, iCount, pszKey ) >= 0 || iCount >= MAX_ADMINS )
	{
		LogAction( pPlayer, "sent a new key that cannot be used", args );
		return;
	}
	pPerm->szChallenge[0] = 0;

	adminrecord_t *pRecord = &records[iCount++];
	memset( pRecord, 0, sizeof( *pRecord ) );
	pRecord->iLevel = pPerm->iLevel;
	strcpy( pRecord->szKey, pszKey );
	strncpy( pRecord->szName, NameOf( pPlayer ), sizeof( pRecord->szName ) - 1 );
	CleanText( pRecord->szName );
	if ( !SaveAdmins( records, iCount ) )
	{
		LogAction( pPlayer, "has rights only until the next map: cannot write " ADMINS_FILE, args );
		return;
	}
	strcpy( pPerm->szKey, pszKey );
	LogAction( pPlayer, "has a new key", args );
}

// The client's answer. One try for each challenge, and one challenge for each connection to a map.
static void CheckAnswer( CBasePlayer *pPlayer, const char *pszAnswer )
{
	permission_t *pPerm = PermissionOf( pPlayer->edict() );
	if ( !pPerm || !pPerm->szChallenge[0] || pPerm->fGranting )
		return;

	static adminrecord_t records[MAX_ADMINS];
	int iCount = LoadAdmins( records );
	int iMatch = -1;
	for ( int i = 0; iMatch < 0 && i < iCount; i++ )
	{
		if ( SigVerify( records[i].szKey, pPerm->szChallenge, pszAnswer ) )
			iMatch = i;
	}
	pPerm->szChallenge[0] = 0;

	adminargs_t args = { 0 };
	if ( iMatch < 0 )
	{
		LogAction( pPlayer, "sent a key that is not valid (any more)", args );
		return;
	}
	pPerm->iLevel = records[iMatch].iLevel;
	strcpy( pPerm->szKey, records[iMatch].szKey );
	Publish( pPlayer->edict() );
	LogAction( pPlayer, "proved the key", args );
	if ( PlayerPermission( pPlayer ) )
		CLIENT_PRINTF( pPlayer->edict(), print_console, UTIL_VarArgs( "You are %s here. \"admin help\" lists your commands.\n", g_rgpszLevels[pPerm->iLevel] ) );
}

//=========================================================
// The settings that "admin set" may change
//=========================================================
static const struct
{
	const char	*pszName;
	int			iLevel;
	float		flMin, flMax;	// both 0: text
	const char	*pszHelp;
} g_Settings[] =
{
	{ "coop_protect_friends",	PERM_ADMIN,	0, 1,	"players cannot hurt friendly characters" },
	{ "coop_start_weapons",		PERM_ADMIN,	0, 1,	"new players get what the team has, or what the campaign has given so far. 0: nothing" },
	{ "coop_banned_weapons",	PERM_ADMIN,	0, 0,	"weapons that players cannot have, for example \"weapon_dml weapon_minigun\". \"none\": no bans" },
	{ "coop_drop_weapon",		PERM_ADMIN,	0, 1,	"players lose a weapon on death" },
	{ "coop_respawn",			PERM_ADMIN,	0, 1,	"the dead respawn in the same level" },
	{ "coop_respawn_delay",		PERM_ADMIN,	0, 600,	"seconds before respawning" },
	{ "coop_respawn_limit",		PERM_ADMIN,	0, 100,	"respawns per player and level. 0: no limit" },
	{ "coop_monster_health",	PERM_ADMIN,	0, 10,	"how much more monsters withstand for every player after the first" },
	{ "coop_unlag",				PERM_ADMIN,	0, 1,	"shots hit monsters where the shooter saw them" },
	{ "coop_empty_pause",		PERM_ADMIN,	0, 1,	"the campaign waits while nobody is there" },
	{ "sv_player_admins",		PERM_CONSOLE,	0, 1,	"players can have admin rights. 0: only the host and the console" },
	{ "coop_cheats",			PERM_OWNER,	0, 1,	"everyone may cheat" },
	{ "sv_flood_protect",		PERM_OWNER,	0, 1,	"limits how much one player can send" },
};

static void Cmd_Settings( CBasePlayer *pActor, adminargs_t &args )
{
	for ( int i = 0; i < ARRAYSIZE( g_Settings ); i++ )
		Reply( pActor, "%-22s %-6s %s [%s]\n", g_Settings[i].pszName, CVAR_GET_STRING( g_Settings[i].pszName ),
			g_Settings[i].pszHelp, g_rgpszLevels[ g_Settings[i].iLevel ] );
}

static void Cmd_Set( CBasePlayer *pActor, adminargs_t &args )
{
	for ( int i = 0; i < ARRAYSIZE( g_Settings ); i++ )
	{
		if ( stricmp( args.argv[1], g_Settings[i].pszName ) )
			continue;
		if ( LevelOf( pActor ) < g_Settings[i].iLevel )
		{
			Reply( pActor, "%s needs the level %s.\n", g_Settings[i].pszName, g_rgpszLevels[ g_Settings[i].iLevel ] );
			return;
		}

		char szValue[128];
		if ( g_Settings[i].flMin == g_Settings[i].flMax )
		{
			JoinArgs( args, 2, szValue, sizeof( szValue ) );
			if ( !stricmp( szValue, "none" ) )
				szValue[0] = 0;
		}
		else
		{
			char *pszEnd;
			double flValue = strtod( args.argv[2], &pszEnd );
			if ( pszEnd == args.argv[2] || *pszEnd || !( flValue >= g_Settings[i].flMin && flValue <= g_Settings[i].flMax ) )
			{
				Reply( pActor, "%s takes a number from %g to %g.\n", g_Settings[i].pszName, g_Settings[i].flMin, g_Settings[i].flMax );
				return;
			}
			sprintf( szValue, "%g", flValue );
		}
		CVAR_SET_STRING( g_Settings[i].pszName, szValue );
		UTIL_ClientPrintAll( HUD_PRINTNOTIFY, UTIL_VarArgs( "%s set %s to \"%s\"\n", NameOf( pActor ), g_Settings[i].pszName, szValue ) );
		Reply( pActor, "%s is \"%s\" now, until the server restarts. coop.cfg keeps it.\n", g_Settings[i].pszName, szValue );
		return;
	}
	Reply( pActor, "There is no setting \"%s\". See \"admin settings\".\n", args.argv[1] );
}

//=========================================================
// Players
//=========================================================
// What a mute goes by. The ID tells the players of one home apart and stays with a new address.
static const char *PersonOf( const permission_t *pPerm )
{
	return pPerm->szId[0] ? pPerm->szId : pPerm->szAddress;
}

static BOOL IsMuted( const char *pszPerson )
{
	for ( int i = 0; i < MAX_MUTED; i++ )
	{
		if ( g_szMuted[i][0] && !strcmp( g_szMuted[i], pszPerson ) )
			return TRUE;
	}
	return FALSE;
}

static void Cmd_Players( CBasePlayer *pActor, adminargs_t &args )
{
	for ( int i = 1; i <= gpGlobals->maxClients; i++ )
	{
		CBasePlayer *pPlayer = PlayerAt( i );
		if ( !pPlayer )
			continue;
		permission_t *pPerm = PermissionOf( pPlayer->edict() );
		Reply( pActor, "#%-4d %-11s %s%s%s%s\n", GETPLAYERUSERID( pPlayer->edict() ), g_rgpszLevels[ LevelOf( pPlayer ) ], NameOf( pPlayer ),
			IsMuted( PersonOf( pPerm ) ) ? " (muted)" : "",
			LevelOf( pActor ) >= PERM_ADMIN ? "  " : "", LevelOf( pActor ) >= PERM_ADMIN ? pPerm->szAddress : "" );
	}
}

static void Cmd_Kick( CBasePlayer *pActor, adminargs_t &args )
{
	CBasePlayer *pTarget = FindPlayer( pActor, args.argv[1] );
	if ( !pTarget || !MayActOn( pActor, pTarget ) )
		return;
	if ( PermissionOf( pTarget->edict() )->fHost )
	{
		Reply( pActor, "The host cannot be kicked.\n" );
		return;
	}
	char szReason[128];
	JoinArgs( args, 2, szReason, sizeof( szReason ) );
	Reply( pActor, "%s is kicked.\n", NameOf( pTarget ) );
	SERVER_COMMAND( UTIL_VarArgs( "kick #%d \"%s\"\n", GETPLAYERUSERID( pTarget->edict() ), szReason[0] ? szReason : "Kicked by an admin" ) );
}

static void Cmd_Mute( CBasePlayer *pActor, adminargs_t &args )
{
	CBasePlayer *pTarget = FindPlayer( pActor, args.argv[1] );
	if ( !pTarget || !MayActOn( pActor, pTarget ) )
		return;

	const char *pszPerson = PersonOf( PermissionOf( pTarget->edict() ) );
	BOOL fMute = !stricmp( args.argv[0], "mute" );
	int i;
	for ( i = 0; i < MAX_MUTED; i++ )
	{
		if ( !strcmp( g_szMuted[i], pszPerson ) )
			g_szMuted[i][0] = 0;
	}
	for ( i = 0; fMute && i < MAX_MUTED; i++ )
	{
		if ( g_szMuted[i][0] )
			continue;
		strcpy( g_szMuted[i], pszPerson );
		break;
	}
	Reply( pActor, "%s can%s chat.\n", NameOf( pTarget ), fMute ? "not" : "" );
	ClientPrint( pTarget->pev, HUD_PRINTTALK, fMute ? "An admin has muted you.\n" : "You can chat again.\n" );
}

static BOOL IsAddress( const char *psz )
{
	return psz[0] && strspn( psz, "0123456789abcdefABCDEF.:/" ) == strlen( psz );
}

// -1: not a time
static int BanMinutes( CBasePlayer *pActor, adminargs_t &args )
{
	if ( args.argc < 3 )
		return 60;
	int iLength = strlen( args.argv[2] );
	if ( iLength >= 1 && iLength <= 7 && (int)strspn( args.argv[2], "0123456789" ) == iLength )
		return atoi( args.argv[2] );
	Reply( pActor, "The time is in minutes. 0 is for ever.\n" );
	return -1;
}

static void Cmd_Ban( CBasePlayer *pActor, adminargs_t &args )
{
	CBasePlayer *pTarget = FindPlayer( pActor, args.argv[1] );
	if ( !pTarget || !MayActOn( pActor, pTarget ) )
		return;
	permission_t *pPerm = PermissionOf( pTarget->edict() );
	if ( pTarget == pActor || pPerm->fHost || !IsAddress( pPerm->szAddress ) )
	{
		Reply( pActor, "This player cannot be banned.\n" );
		return;
	}
	// one home, one address: the ban would hit these too
	for ( int i = 1; i <= gpGlobals->maxClients; i++ )
	{
		CBasePlayer *pOther = PlayerAt( i );
		if ( !pOther || pOther == pTarget || strcmp( PermissionOf( pOther->edict() )->szAddress, pPerm->szAddress ) )
			continue;
		Reply( pActor, "%s plays from the same address and would be banned too. Use \"kick\".\n", NameOf( pOther ) );
		return;
	}
	int iMinutes = BanMinutes( pActor, args );
	if ( iMinutes < 0 )
		return;
	Reply( pActor, iMinutes ? "%s (%s) is banned for %d minutes.\n" : "%s (%s) is banned for ever.\n", NameOf( pTarget ), pPerm->szAddress, iMinutes );
	SERVER_COMMAND( UTIL_VarArgs( "addip %d %s\nwriteip\n", iMinutes, pPerm->szAddress ) );
}

static void Cmd_Unban( CBasePlayer *pActor, adminargs_t &args )
{
	if ( !IsAddress( args.argv[1] ) )
	{
		Reply( pActor, "Give the address. The server console lists the bans with \"listip\".\n" );
		return;
	}
	SERVER_COMMAND( UTIL_VarArgs( "removeip %s\nwriteip\n", args.argv[1] ) );
	Reply( pActor, "%s is not banned any more.\n", args.argv[1] );
}

//=========================================================
// id_bans.txt: one line for each computer, "<end> <id> <name>". The IP bans are the engine's, these are not: its "banid"
// forgets who is banned with the next start.
//=========================================================
static idban_t g_IdBans[MAX_ID_BANS];

static void IdBansPath( char *pszOut )
{
	GET_GAME_DIR( pszOut );
	strcat( pszOut, "/" BANS_FILE );
}

// Leaves out those that are over
static int LoadIdBans( void )
{
	char szPath[300], szLine[256];
	IdBansPath( szPath );
	FILE *pFile = fopen( szPath, "r" );
	int iCount = 0;
	while ( pFile && iCount < MAX_ID_BANS && fgets( szLine, sizeof( szLine ), pFile ) )
	{
		idban_t *pBan = &g_IdBans[iCount];
		memset( pBan, 0, sizeof( *pBan ) );
		if ( sscanf( szLine, "%lld %32s %31[^\r\n]", &pBan->iEnd, pBan->szId, pBan->szName ) >= 2 && SigIsHex( pBan->szId, 32 )
			&& ( !pBan->iEnd || pBan->iEnd > (long long)time( NULL ) ) )
			iCount++;
	}
	if ( pFile )
		fclose( pFile );
	return iCount;
}

static BOOL SaveIdBans( int iCount )
{
	char szPath[300];
	IdBansPath( szPath );
	FILE *pFile = fopen( szPath, "w" );
	if ( !pFile )
		return FALSE;
	fprintf( pFile, "// Written by \"admin banid\". End (seconds since 1970, 0: for ever), hardware ID, name.\n" );
	for ( int i = 0; i < iCount; i++ )
		fprintf( pFile, "%lld %s %s\n", g_IdBans[i].iEnd, g_IdBans[i].szId, g_IdBans[i].szName );
	fclose( pFile );
	return TRUE;
}

static void Cmd_BanId( CBasePlayer *pActor, adminargs_t &args )
{
	CBasePlayer *pTarget = FindPlayer( pActor, args.argv[1] );
	if ( !pTarget || !MayActOn( pActor, pTarget ) )
		return;
	permission_t *pPerm = PermissionOf( pTarget->edict() );
	if ( pTarget == pActor || pPerm->fHost || !pPerm->szId[0] )
	{
		Reply( pActor, "This player cannot be banned.\n" );
		return;
	}
	for ( int i = 1; i <= gpGlobals->maxClients; i++ )
	{
		CBasePlayer *pOther = PlayerAt( i );
		if ( !pOther || pOther == pTarget || strcmp( PermissionOf( pOther->edict() )->szId, pPerm->szId ) )
			continue;
		Reply( pActor, "%s plays on the same computer and would be banned too. Use \"kick\".\n", NameOf( pOther ) );
		return;
	}
	int iMinutes = BanMinutes( pActor, args );
	if ( iMinutes < 0 )
		return;

	int iCount = LoadIdBans();
	if ( iCount >= MAX_ID_BANS )
	{
		Reply( pActor, "There are %d ID bans already. See \"admin bans\".\n", MAX_ID_BANS );
		return;
	}
	idban_t *pBan = &g_IdBans[iCount++];
	memset( pBan, 0, sizeof( *pBan ) );
	pBan->iEnd = iMinutes ? (long long)time( NULL ) + iMinutes * 60LL : 0;
	strcpy( pBan->szId, pPerm->szId );
	strncpy( pBan->szName, NameOf( pTarget ), sizeof( pBan->szName ) - 1 );
	CleanText( pBan->szName );
	if ( !SaveIdBans( iCount ) )
	{
		Reply( pActor, BANS_FILE " cannot be written: nobody is banned.\n" );
		return;
	}
	Reply( pActor, iMinutes ? "The computer of %s is banned for %d minutes.\n" : "The computer of %s is banned for ever.\n", NameOf( pTarget ), iMinutes );
	SERVER_COMMAND( UTIL_VarArgs( "kick #%d \"You are banned\"\n", GETPLAYERUSERID( pTarget->edict() ) ) );
}

static void Cmd_Bans( CBasePlayer *pActor, adminargs_t &args )
{
	int iCount = LoadIdBans();
	if ( !iCount )
		Reply( pActor, "No computer is banned.\n" );
	for ( int i = 0; i < iCount; i++ )
	{
		char szTime[32] = "for ever";
		if ( g_IdBans[i].iEnd )
			sprintf( szTime, "%lld minutes", ( g_IdBans[i].iEnd - (long long)time( NULL ) + 59 ) / 60 );
		Reply( pActor, "%2d  %-16s %s  %s\n", i + 1, szTime, g_IdBans[i].szId, g_IdBans[i].szName );
	}
}

static void Cmd_UnbanId( CBasePlayer *pActor, adminargs_t &args )
{
	int iCount = LoadIdBans();
	int iBan = -1;
	for ( int i = 0; i < iCount; i++ )
	{
		if ( !strcmp( args.argv[1], g_IdBans[i].szId ) || ( strlen( args.argv[1] ) < 4 && atoi( args.argv[1] ) == i + 1 ) )
			iBan = i;
	}
	if ( iBan < 0 )
	{
		Reply( pActor, "Give the number from \"admin bans\".\n" );
		return;
	}
	idban_t ban = g_IdBans[iBan];
	memmove( &g_IdBans[iBan], &g_IdBans[iBan + 1], ( iCount - iBan - 1 ) * sizeof( g_IdBans[0] ) );
	Reply( pActor, SaveIdBans( iCount - 1 ) ? "%s is not banned any more.\n" : BANS_FILE " cannot be written: %s stays banned.\n", ban.szName );
}

static void Cmd_Grant( CBasePlayer *pActor, adminargs_t &args )
{
	CBasePlayer *pTarget = FindPlayer( pActor, args.argv[1] );
	if ( !pTarget )
		return;

	int iLevel = -1;
	if ( !stricmp( args.argv[0], "revoke" ) )
		iLevel = PERM_PLAYER;
	else if ( args.argc > 2 )
	{
		for ( int i = PERM_PLAYER; i <= PERM_OWNER; i++ )
		{
			if ( !stricmp( args.argv[2], g_rgpszLevels[i] ) || ( isdigit( (unsigned char)args.argv[2][0] ) && !args.argv[2][1] && args.argv[2][0] - '0' == i ) )
				iLevel = i;
		}
	}
	if ( iLevel < 0 )
	{
		Reply( pActor, "The levels are: player, moderator, admin, gamemaster, owner (or 0 to 4).\n" );
		return;
	}

	permission_t *pPerm = PermissionOf( pTarget->edict() );
	if ( pPerm->fHost )
	{
		Reply( pActor, "The host always is the owner.\n" );
		return;
	}
	if ( pTarget != pActor && !MayActOn( pActor, pTarget ) )
		return;

	static adminrecord_t records[MAX_ADMINS];
	int iCount = LoadAdmins( records );
	int iOld = FindRecord( records, iCount, pPerm->szKey );
	if ( iOld >= 0 )
		records[iOld] = records[--iCount];
	if ( iLevel > PERM_PLAYER && iCount >= MAX_ADMINS )
	{
		Reply( pActor, "There are %d admins already. See \"admin admins\".\n", MAX_ADMINS );
		return;
	}
	// always a new key: the old one is worth nothing from now on
	BOOL fSaved = SaveAdmins( records, iCount );

	pPerm->iLevel = iLevel;
	pPerm->szChallenge[0] = 0;
	pPerm->szKey[0] = 0;
	pPerm->fGranting = iLevel > PERM_PLAYER && fSaved;
	if ( pPerm->fGranting )
	{
		MakeChallenge( pPerm->szChallenge );
		SendAuth( pTarget, AUTH_MAKE_KEY, pPerm->szChallenge );	// AcceptKey writes the record
	}
	Publish( pTarget->edict() );

	Reply( pActor, "%s is %s now%s.\n", NameOf( pTarget ), g_rgpszLevels[iLevel],
		!fSaved ? ", but " ADMINS_FILE " cannot be written: only until the next map" : "" );
	if ( iLevel > PERM_PLAYER && !sv_player_admins.value )
		Reply( pActor, "It has no effect while sv_player_admins is 0.\n" );
	ClientPrint( pTarget->pev, HUD_PRINTTALK, UTIL_VarArgs( "You are %s now.%s\n", g_rgpszLevels[iLevel], iLevel ? " Type /help" : "" ) );
}

static void Cmd_Admins( CBasePlayer *pActor, adminargs_t &args )
{
	static adminrecord_t records[MAX_ADMINS];
	int iCount = LoadAdmins( records );
	if ( !iCount )
		Reply( pActor, "No player has admin rights.\n" );
	for ( int i = 0; i < iCount; i++ )
		Reply( pActor, "%2d  %-11s %s\n", i + 1, g_rgpszLevels[ records[i].iLevel ], records[i].szName );
}

static void Cmd_Forget( CBasePlayer *pActor, adminargs_t &args )
{
	static adminrecord_t records[MAX_ADMINS];
	int iCount = LoadAdmins( records );
	int iRecord = atoi( args.argv[1] ) - 1;
	if ( iRecord < 0 || iRecord >= iCount )
	{
		Reply( pActor, "Give the number from \"admin admins\".\n" );
		return;
	}

	permission_t *pOwn = pActor ? PermissionOf( pActor->edict() ) : NULL;
	if ( records[iRecord].iLevel >= LevelOf( pActor ) && !( pOwn && !strcmp( pOwn->szKey, records[iRecord].szKey ) ) )
	{
		Reply( pActor, "Your level is not high enough.\n" );
		return;
	}
	for ( int i = 1; i <= gpGlobals->maxClients; i++ )
	{
		CBasePlayer *pPlayer = PlayerAt( i );
		permission_t *pPerm = pPlayer ? PermissionOf( pPlayer->edict() ) : NULL;
		if ( !pPerm || strcmp( pPerm->szKey, records[iRecord].szKey ) )
			continue;
		pPerm->iLevel = PERM_PLAYER;
		pPerm->szKey[0] = 0;
		Publish( pPlayer->edict() );
	}
	Reply( pActor, "%s has no admin rights any more.\n", records[iRecord].szName );
	memmove( &records[iRecord], &records[iRecord + 1], ( iCount - iRecord - 1 ) * sizeof( records[0] ) );
	if ( !SaveAdmins( records, iCount - 1 ) )
		Reply( pActor, ADMINS_FILE " cannot be written: the key stays valid.\n" );
}

//=========================================================
// The game
//=========================================================
static void Cmd_Map( CBasePlayer *pActor, adminargs_t &args )
{
	const char *pszMap = args.argv[1];
	if ( strspn( pszMap, "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" ) != strlen( pszMap ) || strlen( pszMap ) > 32
		|| !IS_MAP_VALID( (char *)pszMap ) )
	{
		Reply( pActor, "There is no map \"%s\".\n", pszMap );
		return;
	}
	UTIL_ClientPrintAll( HUD_PRINTTALK, UTIL_VarArgs( "%s changes the map to %s\n", NameOf( pActor ), pszMap ) );
	CHANGE_LEVEL( (char *)STRING( ALLOC_STRING( pszMap ) ), NULL );
}

static void Cmd_Restart( CBasePlayer *pActor, adminargs_t &args )
{
	UTIL_ClientPrintAll( HUD_PRINTTALK, UTIL_VarArgs( "%s restarts the level\n", NameOf( pActor ) ) );
	if ( g_pGameRules->IsCoOp() )
		CoopRestartLevel();
	else
		CHANGE_LEVEL( (char *)STRING( gpGlobals->mapname ), NULL );
}

static const char *g_rgpszItems[] =
{
	"weapon_fists", "weapon_gausspistol", "weapon_shotgun", "weapon_minigun", "weapon_beamgun", "weapon_dml", "weapon_dmlGrenade",
	"weapon_SPchemicalgun", "cust_1fistsKnife", "cust_2GaussPistolSniper", "cust_2MinigunCooled",
	"ammo_gaussclip", "ammo_buckshot", "ammo_minigunClip", "ammo_beamgunclip", "ammo_dmlclip", "ammo_chemical",
	"item_healthkit", "item_armor", "item_gascan",
};

static void Cmd_Give( CBasePlayer *pActor, adminargs_t &args )
{
	CBasePlayer *pTarget = TargetPlayer( pActor, args, 2 );
	if ( !pTarget )
		return;
	for ( int i = 0; i < ARRAYSIZE( g_rgpszItems ); i++ )
	{
		// "shotgun" is enough
		const char *pszShort = strchr( g_rgpszItems[i], '_' ) + 1;
		if ( stricmp( args.argv[1], g_rgpszItems[i] ) && stricmp( args.argv[1], pszShort ) )
			continue;
		if ( !pTarget->IsAlive() )
			Reply( pActor, "%s is dead.\n", NameOf( pTarget ) );
		else if ( CoopIsWeaponBanned( g_rgpszItems[i] ) )
			Reply( pActor, "%s is in coop_banned_weapons.\n", g_rgpszItems[i] );
		else
		{
			g_fCoopGift = TRUE;
			pTarget->GiveNamedItem( g_rgpszItems[i] );
			g_fCoopGift = FALSE;
			Reply( pActor, "%s gets %s.\n", NameOf( pTarget ), g_rgpszItems[i] );
		}
		return;
	}
	Reply( pActor, "There is no item \"%s\". The items are:\n", args.argv[1] );
	for ( int j = 0; j < ARRAYSIZE( g_rgpszItems ); j += 4 )
		Reply( pActor, "  %s %s %s %s\n", g_rgpszItems[j], g_rgpszItems[j + 1], g_rgpszItems[j + 2], g_rgpszItems[j + 3] );
}

static void Cmd_Strip( CBasePlayer *pActor, adminargs_t &args )
{
	CBasePlayer *pTarget = TargetPlayer( pActor, args, 1 );
	if ( !pTarget || !MayActOn( pActor, pTarget ) || !pTarget->IsAlive() )
		return;
	pTarget->RemoveAllItems( FALSE );
	Reply( pActor, "%s has no weapons any more.\n", NameOf( pTarget ) );
}

static void Cmd_Heal( CBasePlayer *pActor, adminargs_t &args )
{
	CBasePlayer *pTarget = TargetPlayer( pActor, args, 1 );
	if ( !pTarget || !pTarget->IsAlive() )
		return;
	pTarget->pev->health = pTarget->pev->max_health;
	Reply( pActor, "%s is healed.\n", NameOf( pTarget ) );
}

static void Cmd_God( CBasePlayer *pActor, adminargs_t &args )
{
	CBasePlayer *pTarget = TargetPlayer( pActor, args, 1 );
	if ( !pTarget || !MayActOn( pActor, pTarget ) || !pTarget->IsAlive() )
		return;

	BOOL fOn;
	if ( !stricmp( args.argv[0], "noclip" ) )
	{
		fOn = pTarget->pev->movetype != MOVETYPE_NOCLIP;
		pTarget->pev->movetype = fOn ? MOVETYPE_NOCLIP : MOVETYPE_WALK;
	}
	else
	{
		int iFlag = !stricmp( args.argv[0], "god" ) ? FL_GODMODE : FL_NOTARGET;
		pTarget->pev->flags ^= iFlag;
		fOn = ( pTarget->pev->flags & iFlag ) != 0;
	}
	Reply( pActor, "%s: %s %s\n", NameOf( pTarget ), args.argv[0], fOn ? "on" : "off" );
}

static void MovePlayer( CBasePlayer *pPlayer, const Vector &vecSpot )
{
	pPlayer->pev->velocity = g_vecZero;
	pPlayer->pev->groundentity = NULL;
	pPlayer->pev->flags &= ~FL_ONGROUND;
	pPlayer->pev->effects |= EF_NOINTERP;
	UTIL_SetOrigin( pPlayer->pev, vecSpot );
}

static void Cmd_Goto( CBasePlayer *pActor, adminargs_t &args )
{
	BOOL fBring = !stricmp( args.argv[0], "bring" );
	CBasePlayer *pOther = FindPlayer( pActor, args.argv[1] );
	CBasePlayer *pSelf = pActor ? pActor : IS_DEDICATED_SERVER() ? NULL : PlayerAt( 1 );
	if ( !pSelf )
		Reply( pActor, "Only a player can do this.\n" );
	if ( !pSelf || !pOther || pSelf == pOther || ( fBring && !MayActOn( pActor, pOther ) ) )
		return;

	CBasePlayer *pMoved = fBring ? pOther : pSelf;
	CBasePlayer *pThere = fBring ? pSelf : pOther;
	if ( !pMoved->IsAlive() || pMoved->m_pVehicle != NULL )
	{
		Reply( pActor, "%s is dead or in a vehicle.\n", NameOf( pMoved ) );
		return;
	}
	pMoved->pev->flags |= pThere->pev->flags & FL_DUCKING;
	MovePlayer( pMoved, pThere->pev->origin );
	Reply( pActor, "%s is with %s now.\n", NameOf( pMoved ), NameOf( pThere ) );
}

static void Cmd_Teleport( CBasePlayer *pActor, adminargs_t &args )
{
	CBasePlayer *pTarget = TargetPlayer( pActor, args, 4 );
	if ( !pTarget || !MayActOn( pActor, pTarget ) || !pTarget->IsAlive() )
		return;
	Vector vecSpot( atof( args.argv[1] ), atof( args.argv[2] ), atof( args.argv[3] ) );
	if ( !( fabs( vecSpot.x ) <= 4096 && fabs( vecSpot.y ) <= 4096 && fabs( vecSpot.z ) <= 4096 ) )
	{
		Reply( pActor, "That is outside every map.\n" );
		return;
	}
	MovePlayer( pTarget, vecSpot );
	Reply( pActor, "%s is at %g %g %g.\n", NameOf( pTarget ), vecSpot.x, vecSpot.y, vecSpot.z );
}

static void Cmd_Where( CBasePlayer *pActor, adminargs_t &args )
{
	CBasePlayer *pTarget = TargetPlayer( pActor, args, 1 );
	if ( pTarget )
		Reply( pActor, "%s is at %.0f %.0f %.0f in %s, health %.0f, %d entities of %d in use\n", NameOf( pTarget ), pTarget->pev->origin.x, pTarget->pev->origin.y,
			pTarget->pev->origin.z, STRING( gpGlobals->mapname ), pTarget->pev->health, NUMBER_OF_ENTITIES(), gpGlobals->maxEntities );
}

static void Cmd_Spawn( CBasePlayer *pActor, adminargs_t &args )
{
	CBasePlayer *pPlayer = pActor ? pActor : IS_DEDICATED_SERVER() ? NULL : PlayerAt( 1 );
	const char *pszClass = args.argv[1];
	if ( !pPlayer )
	{
		Reply( pActor, "Only a player can do this: it appears in front of them.\n" );
		return;
	}
	if ( strncmp( pszClass, "monster_", 8 ) || strspn( pszClass, "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_" ) != strlen( pszClass ) )
	{
		Reply( pActor, "Only monster_... can be spawned.\n" );
		return;
	}
	if ( NUMBER_OF_ENTITIES() > gpGlobals->maxEntities - ENTITY_RESERVE )
	{
		Reply( pActor, "There are too many entities in the map already.\n" );
		return;
	}

	TraceResult tr;
	UTIL_MakeVectors( Vector( 0, pPlayer->pev->v_angle.y, 0 ) );
	Vector vecEyes = pPlayer->pev->origin + pPlayer->pev->view_ofs;
	UTIL_TraceHull( vecEyes, vecEyes + gpGlobals->v_forward * 160, dont_ignore_monsters, human_hull, pPlayer->edict(), &tr );
	if ( tr.fStartSolid || tr.flFraction < 0.5 )
	{
		Reply( pActor, "There is no room in front of you.\n" );
		return;
	}
	CBaseEntity *pNew = CBaseEntity::Create( (char *)STRING( ALLOC_STRING( pszClass ) ), tr.vecEndPos, Vector( 0, pPlayer->pev->v_angle.y + 180, 0 ) );
	if ( pNew )
		Reply( pActor, "%s is there.\n", pszClass );
	else
		Reply( pActor, "There is no \"%s\".\n", pszClass );
}

static void Cmd_Remove( CBasePlayer *pActor, adminargs_t &args )
{
	CBasePlayer *pPlayer = pActor ? pActor : IS_DEDICATED_SERVER() ? NULL : PlayerAt( 1 );
	if ( !pPlayer )
	{
		Reply( pActor, "Only a player can do this: it acts on what they look at.\n" );
		return;
	}
	TraceResult tr;
	UTIL_MakeVectors( pPlayer->pev->v_angle );
	Vector vecEyes = pPlayer->pev->origin + pPlayer->pev->view_ofs;
	UTIL_TraceLine( vecEyes, vecEyes + gpGlobals->v_forward * 2048, dont_ignore_monsters, pPlayer->edict(), &tr );
	CBaseEntity *pHit = tr.pHit ? CBaseEntity::Instance( tr.pHit ) : NULL;
	if ( !pHit || pHit->IsPlayer() || !( pHit->pev->flags & FL_MONSTER ) )
	{
		Reply( pActor, "You are not looking at a monster.\n" );
		return;
	}
	Reply( pActor, "%s is gone.\n", STRING( pHit->pev->classname ) );
	UTIL_Remove( pHit );
}

static void Cmd_Help( CBasePlayer *pActor, adminargs_t &args );

static const admincommand_t g_Commands[] =
{
	{ "help",		"[command]",			PERM_PLAYER,	"this list, or one command", Cmd_Help },
	{ "players",	"",						PERM_PLAYER,	"who is here: number, level, name", Cmd_Players },
	{ "settings",	"",						PERM_PLAYER,	"the settings of this server", Cmd_Settings },
	{ "kick",		"<player> [reason]",	PERM_MODERATOR,	"throw a player out", Cmd_Kick },
	{ "mute",		"<player>",				PERM_MODERATOR,	"a player cannot chat until \"unmute\"", Cmd_Mute },
	{ "unmute",		"<player>",				PERM_MODERATOR,	"a player can chat again", Cmd_Mute },
	{ "pause",		"",						PERM_MODERATOR,	"pause or go on. Without \"admin\" in front", NULL },
	{ "ban",		"<player> [minutes]",	PERM_ADMIN,		"ban the address of a player. 60 minutes, 0: for ever", Cmd_Ban },
	{ "unban",		"<address>",			PERM_ADMIN,		"end a ban", Cmd_Unban },
	{ "banid",		"<player> [minutes]",	PERM_ADMIN,		"ban the computer of a player, whatever its address. 60 minutes, 0: for ever", Cmd_BanId },
	{ "bans",		"",						PERM_ADMIN,		"the banned computers", Cmd_Bans },
	{ "unbanid",	"<number>",				PERM_ADMIN,		"end a ban from \"bans\"", Cmd_UnbanId },
	{ "map",		"<map>",				PERM_ADMIN,		"start a new campaign at a map", Cmd_Map },
	{ "restart",	"",						PERM_ADMIN,		"back to the last checkpoint", Cmd_Restart },
	{ "set",		"<setting> <value>",	PERM_ADMIN,		"change a setting, see \"settings\"", Cmd_Set },
	{ "give",		"<item> [player]",		PERM_GAMEMASTER, "give a weapon, ammo or item", Cmd_Give },
	{ "strip",		"[player]",				PERM_GAMEMASTER, "take all weapons away", Cmd_Strip },
	{ "heal",		"[player]",				PERM_GAMEMASTER, "full health", Cmd_Heal },
	{ "god",		"[player]",				PERM_GAMEMASTER, "no damage, on or off", Cmd_God },
	{ "noclip",		"[player]",				PERM_GAMEMASTER, "fly through walls, on or off", Cmd_God },
	{ "notarget",	"[player]",				PERM_GAMEMASTER, "monsters do not see the player, on or off", Cmd_God },
	{ "goto",		"<player>",				PERM_GAMEMASTER, "go to a player", Cmd_Goto },
	{ "bring",		"<player>",				PERM_GAMEMASTER, "bring a player to you", Cmd_Goto },
	{ "teleport",	"<x> <y> <z> [player]",	PERM_GAMEMASTER, "move to a place", Cmd_Teleport },
	{ "where",		"[player]",				PERM_GAMEMASTER, "the place of a player", Cmd_Where },
	{ "spawn",		"<monster_...>",		PERM_GAMEMASTER, "a monster in front of you", Cmd_Spawn },
	{ "remove",		"",						PERM_GAMEMASTER, "remove the monster you look at", Cmd_Remove },
	{ "grant",		"<player> <level>",		PERM_OWNER,		"moderator, admin, gamemaster or owner. Lasts until \"revoke\"", Cmd_Grant },
	{ "revoke",		"<player>",				PERM_OWNER,		"take the level away", Cmd_Grant },
	{ "admins",		"",						PERM_OWNER,		"everyone who has a level, also those who are not here", Cmd_Admins },
	{ "forget",		"<number>",				PERM_OWNER,		"take the level away from somebody in \"admins\"", Cmd_Forget },
};

static void Cmd_Help( CBasePlayer *pActor, adminargs_t &args )
{
	int iShown = 0, iHidden = 0;
	if ( args.argc < 2 )
		Reply( pActor, "You are %s. Commands: \"admin <command>\" in the console, or \"/<command>\" in the chat.\n", g_rgpszLevels[ LevelOf( pActor ) ] );
	for ( int i = 0; i < ARRAYSIZE( g_Commands ); i++ )
	{
		const admincommand_t *pCommand = &g_Commands[i];
		if ( args.argc > 1 ? stricmp( args.argv[1], pCommand->pszName ) && stricmp( args.argv[1], "all" ) : pCommand->iLevel > LevelOf( pActor ) )
		{
			iHidden++;
			continue;
		}
		char szUsage[64];
		sprintf( szUsage, "%s %s", pCommand->pszName, pCommand->pszUsage );
		Reply( pActor, "  %-30s [%s] %s\n", szUsage, g_rgpszLevels[ pCommand->iLevel ], pCommand->pszHelp );
		iShown++;
	}
	if ( args.argc < 2 && iHidden )
		Reply( pActor, "%d more need a higher level: \"admin help all\".\n", iHidden );
	if ( !iShown )
		Reply( pActor, "There is no command \"%s\".\n", args.argv[1] );
}

static int RequiredArgs( const char *pszUsage )
{
	int iCount = 0;
	for ( ; *pszUsage; pszUsage++ )
		iCount += *pszUsage == '<';
	return iCount;
}

static void RunCommand( CBasePlayer *pActor, adminargs_t &args )
{
	if ( gpGlobals->maxClients <= 1 || !g_pGameRules )
	{
		Reply( pActor, "Admin commands are for a server with several players.\n" );
		return;
	}
	if ( !args.argc )
	{
		strcpy( args.argv[0], "help" );
		args.argc = 1;
	}

	for ( int i = 0; i < ARRAYSIZE( g_Commands ); i++ )
	{
		const admincommand_t *pCommand = &g_Commands[i];
		if ( stricmp( args.argv[0], pCommand->pszName ) )
			continue;

		if ( LevelOf( pActor ) < pCommand->iLevel )
		{
			LogAction( pActor, "was refused", args );
			Reply( pActor, "\"%s\" needs the level %s. You are %s.\n", pCommand->pszName, g_rgpszLevels[ pCommand->iLevel ], g_rgpszLevels[ LevelOf( pActor ) ] );
		}
		else if ( !pCommand->pfnRun )
			Reply( pActor, "Type \"%s\" without \"admin\".\n", pCommand->pszName );
		else if ( args.argc - 1 < RequiredArgs( pCommand->pszUsage ) )
			Reply( pActor, "Usage: admin %s %s\n", pCommand->pszName, pCommand->pszUsage );
		else
		{
			if ( pCommand->iLevel > PERM_PLAYER )
				LogAction( pActor, "runs", args );
			pCommand->pfnRun( pActor, args );
		}
		return;
	}
	Reply( pActor, "There is no command \"%s\". See \"admin help\".\n", args.argv[0] );
}

static void ArgsFromCommand( adminargs_t &args )
{
	memset( &args, 0, sizeof( args ) );
	for ( int i = 1; i < CMD_ARGC() && args.argc < ARRAYSIZE( args.argv ); i++ )
		strncpy( args.argv[ args.argc++ ], CMD_ARGV( i ), sizeof( args.argv[0] ) - 1 );
}

// "admin" in the console of the server, through rcon, or in the console of the player who hosts
static void ServerCommand_Admin( void )
{
	adminargs_t args;
	ArgsFromCommand( args );
	if ( g_fActive )
	{
		RunCommand( NULL, args );
		return;
	}

	// This game has hosted before and is a client now: the command is for that server
	char szArgs[512];
	JoinArgs( args, 0, szArgs, sizeof( szArgs ) );
	SERVER_COMMAND( UTIL_VarArgs( "cmd admin %s\n", szArgs ) );
}

//=========================================================
// Called from the rest of the DLL
//=========================================================
void AdminInit( void )
{
	g_engfuncs.pfnAddServerCommand( "admin", ServerCommand_Admin );
}

void AdminServerActivate( BOOL fActive )
{
	static BOOL fBansRead = FALSE;
	g_fActive = fActive;
	if ( fActive && gpGlobals->maxClients > 1 && !fBansRead )
	{
		fBansRead = TRUE;
		SERVER_COMMAND( "exec listip.cfg\n" );
	}
}

void AdminFrame( void )
{
	if ( gpGlobals->maxClients <= 1 || ( coop_cheats.value == g_flPublishedCheats && sv_player_admins.value == g_flPublishedAdmins ) )
		return;
	g_flPublishedCheats = coop_cheats.value;
	g_flPublishedAdmins = sv_player_admins.value;
	for ( int i = 1; i <= gpGlobals->maxClients; i++ )
	{
		if ( PlayerAt( i ) )
			Publish( INDEXENT( i ) );
	}
}

// FALSE: banned
BOOL AdminClientConnect( edict_t *pEntity, const char *pszAddress )
{
	permission_t *pPerm = PermissionOf( pEntity );
	if ( !pPerm )
		return TRUE;
	memset( pPerm, 0, sizeof( *pPerm ) );
	pPerm->fHost = !strcmp( pszAddress, "loopback" );

	// "1.2.3.4:27005" or "[1:2::3]:27005"
	if ( pszAddress[0] == '[' )
		pszAddress++;
	strncpy( pPerm->szAddress, pszAddress, sizeof( pPerm->szAddress ) - 1 );
	char *pszPort = strchr( pPerm->szAddress, ']' );
	if ( !pszPort && strchr( pPerm->szAddress, ':' ) == strrchr( pPerm->szAddress, ':' ) )
		pszPort = strchr( pPerm->szAddress, ':' );
	if ( pszPort )
		*pszPort = 0;

	const char *pszId = g_engfuncs.pfnGetPhysicsKeyValue( pEntity, "uid" );
	if ( pPerm->fHost || !SigIsHex( pszId, 32 ) )
		return TRUE;
	strcpy( pPerm->szId, pszId );
	if ( gpGlobals->maxClients <= 1 )
		return TRUE;
	for ( int i = LoadIdBans() - 1; i >= 0; i-- )
	{
		if ( strcmp( g_IdBans[i].szId, pszId ) )
			continue;
		char szLine[160];
		sprintf( szLine, "Admin: %s was refused: banned as %s\n", pPerm->szAddress, g_IdBans[i].szName );
		UTIL_LogPrintf( "%s", szLine );
		g_engfuncs.pfnServerPrint( szLine );
		return FALSE;
	}
	return TRUE;
}

void AdminClientSpawned( edict_t *pEntity )
{
	if ( PermissionOf( pEntity ) && gpGlobals->maxClients > 1 )
		Publish( pEntity );
}

void AdminClientReady( CBasePlayer *pPlayer )
{
	permission_t *pPerm = PermissionOf( pPlayer->edict() );
	if ( !pPerm || gpGlobals->maxClients <= 1 || pPerm->fHost || pPerm->iLevel )
		return;
	MakeChallenge( pPerm->szChallenge );
	SendAuth( pPlayer, AUTH_CHALLENGE, pPerm->szChallenge );
}

void AdminClientGone( edict_t *pEntity )
{
	permission_t *pPerm = PermissionOf( pEntity );
	if ( pPerm )
		memset( pPerm, 0, sizeof( *pPerm ) );
}

BOOL AdminClientCommand( edict_t *pEntity, const char *pszCommand )
{
	BOOL fAnswer = FStrEq( pszCommand, "_admin_auth" );
	BOOL fKey = FStrEq( pszCommand, "_admin_key" );
	if ( !fAnswer && !fKey && !FStrEq( pszCommand, "admin" ) )
		return FALSE;

	CBasePlayer *pPlayer = (CBasePlayer *)CBaseEntity::Instance( pEntity );
	if ( fAnswer )
	{
		CheckAnswer( pPlayer, CMD_ARGV( 1 ) );
		return TRUE;
	}
	if ( fKey )
	{
		char szKey[SIG_HEX + 1];
		strncpy( szKey, CMD_ARGV( 1 ), SIG_HEX );
		szKey[SIG_HEX] = 0;
		AcceptKey( pPlayer, szKey, CMD_ARGV( 2 ) );
		return TRUE;
	}
	adminargs_t args;
	ArgsFromCommand( args );
	RunCommand( pPlayer, args );
	return TRUE;
}

void AdminChatCommand( edict_t *pEntity, const char *pszText )
{
	adminargs_t args;
	memset( &args, 0, sizeof( args ) );
	while ( args.argc < ARRAYSIZE( args.argv ) )
	{
		pszText += strspn( pszText, " \t\"" );
		int iLength = strcspn( pszText, " \t\"" );
		if ( !iLength )
			break;
		strncpy( args.argv[ args.argc++ ], pszText, min( iLength, (int)sizeof( args.argv[0] ) - 1 ) );
		pszText += iLength;
	}
	g_fReplyInChat = TRUE;
	RunCommand( (CBasePlayer *)CBaseEntity::Instance( pEntity ), args );
	g_fReplyInChat = FALSE;
}

BOOL AdminMayTalk( edict_t *pEntity )
{
	permission_t *pPerm = PermissionOf( pEntity );
	if ( !pPerm || gpGlobals->maxClients <= 1 )
		return TRUE;
	if ( IsMuted( PersonOf( pPerm ) ) )
	{
		CLIENT_PRINTF( pEntity, print_console, "An admin has muted you.\n" );
		return FALSE;
	}

	float flNow = g_engfuncs.pfnTime();		// gpGlobals->time starts again on every map
	pPerm->flChatTokens = min( (float)CHAT_BURST, pPerm->flChatTokens + ( flNow - pPerm->flChatTime ) / (float)CHAT_INTERVAL );
	pPerm->flChatTime = flNow;
	if ( pPerm->flChatTokens < 1 )
		return FALSE;
	pPerm->flChatTokens -= 1;
	return TRUE;
}
