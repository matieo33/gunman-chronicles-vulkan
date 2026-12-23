//=========================================================
// server_admin.h - who may do what on a server with several players
//=========================================================
#ifndef SERVER_ADMIN_H
#define SERVER_ADMIN_H

enum
{
	PERM_PLAYER = 0,
	PERM_MODERATOR,		// kick, mute, pause
	PERM_ADMIN,			// ban, change the map, game settings
	PERM_GAMEMASTER,	// cheats: items, teleport, spawn, entity tools
	PERM_OWNER,			// gives and takes the levels. The player who hosts from the game always is one
	PERM_CONSOLE		// the server console and rcon
};

void AdminInit( void );								// GameDLLInit
void AdminServerActivate( BOOL fActive );
void AdminFrame( void );
BOOL AdminClientConnect( edict_t *pEntity, const char *pszAddress );	// FALSE: banned
void AdminClientSpawned( edict_t *pEntity );		// has an entity
void AdminClientReady( CBasePlayer *pPlayer );		// can receive user messages
void AdminClientGone( edict_t *pEntity );
BOOL AdminClientCommand( edict_t *pEntity, const char *pszCommand );	// TRUE: handled
void AdminChatCommand( edict_t *pEntity, const char *pszText );			// "/kick somebody"
BOOL AdminMayTalk( edict_t *pEntity );

int PlayerPermission( CBaseEntity *pPlayer );
BOOL PlayerMayCheat( CBaseEntity *pPlayer );		// also in single player

#endif	// SERVER_ADMIN_H
