//=========================================================
// coop_gamerules.cpp - rules for the cooperative campaign
//
// Used when "coop" is set and the server has more than one slot. Built on the single player rules, not the
// deathmatch ones: IsMultiplayer() stays FALSE, because the weapons use it to choose deathmatch balance.
// Code that has to know that there are several players asks IsCoOp().
//=========================================================

#include	"extdll.h"
#include	"util.h"
#include	"cbase.h"
#include	"player.h"
#include	"weapons.h"
#include	"gamerules.h"
#include	"game.h"
#include	"server_admin.h"
#include	"effects.h"
#include	"dmlrocket.h"
#include	"chemgrenade.h"
#include	"fists.h"
#include	"gausspistol.h"
#include	"shotgun.h"
#include	"minigun.h"
#include	"beamgun.h"
#include	"dml.h"
#include	"dmlgrenade.h"
#include	"spchemicalgun.h"
#include	"gunman_build_id.h"

extern int gmsgGameMode;
extern int gmsgScoreInfo;

edict_t *CChangeLevel_FindLandmark( const char *pszName );	// triggers.cpp

static BOOL IsConnectedPlayer( CBaseEntity *pEntity )
{
	// ClientDisconnected takes FL_CLIENT away: the engine keeps the entity of a player who left
	return pEntity && pEntity->IsPlayer() && ( pEntity->pev->flags & FL_CLIENT );
}

// The player that a level change, camera and the like act on. Single player: always entity 1, as in the original.
// Co-op: the player who caused it, else a living player, else anyone. NULL if nobody is there.
CBaseEntity *UTIL_EventPlayer( CBaseEntity *pActivator )
{
	if ( !g_pGameRules->IsCoOp() )
		return CBaseEntity::Instance( INDEXENT( 1 ) );

	if ( IsConnectedPlayer( pActivator ) )
		return pActivator;

	CBaseEntity *pAnyone = NULL;
	for ( int i = 1; i <= gpGlobals->maxClients; i++ )
	{
		CBaseEntity *pPlayer = UTIL_PlayerByIndex( i );
		if ( !IsConnectedPlayer( pPlayer ) )
			continue;
		if ( pPlayer->IsAlive() )
			return pPlayer;
		if ( !pAnyone )
			pAnyone = pPlayer;
	}
	return pAnyone;
}

// For monsters that look at "the player". Single player: entity 1, as in the original.
CBaseEntity *UTIL_NearestPlayer( const Vector &vecFrom )
{
	if ( !g_pGameRules->IsCoOp() )
		return CBaseEntity::Instance( INDEXENT( 1 ) );

	CBaseEntity *pNearest = NULL;
	float flNearest = 0;
	for ( int i = 1; i <= gpGlobals->maxClients; i++ )
	{
		CBaseEntity *pPlayer = UTIL_PlayerByIndex( i );
		if ( !IsConnectedPlayer( pPlayer ) || !pPlayer->IsAlive() )
			continue;
		float flDistance = ( pPlayer->pev->origin - vecFrom ).Length();
		if ( !pNearest || flDistance < flNearest )
		{
			pNearest = pPlayer;
			flNearest = flDistance;
		}
	}
	return pNearest ? pNearest : UTIL_EventPlayer( NULL );
}

// The players that an event for "the player" acts on: everyone who is alive in co-op, else one. Start with NULL.
CBasePlayer *UTIL_NextEventPlayer( CBasePlayer *pPrevious, CBaseEntity *pActivator )
{
	if ( !g_pGameRules->IsCoOp() )
	{
		if ( pPrevious )
			return NULL;
		if ( pActivator && pActivator->IsPlayer() )
			return (CBasePlayer *)pActivator;
		return g_pGameRules->IsDeathmatch() ? NULL : (CBasePlayer *)CBaseEntity::Instance( INDEXENT( 1 ) );
	}

	for ( int i = pPrevious ? pPrevious->entindex() + 1 : 1; i <= gpGlobals->maxClients; i++ )
	{
		CBaseEntity *pPlayer = UTIL_PlayerByIndex( i );
		if ( IsConnectedPlayer( pPlayer ) && pPlayer->IsAlive() )
			return (CBasePlayer *)pPlayer;
	}
	return NULL;
}

// Players pass through each other, and through each other's shots.
// The engine asks this for every trace; player movement is handled in pm_shared.c (PM_IgnorePlayers).
int ShouldCollide( edict_t *pentTouched, edict_t *pentOther )
{
	if ( !g_pGameRules || !g_pGameRules->IsCoOp() || !pentTouched || !pentOther )
		return 1;

	if ( !( pentTouched->v.flags & FL_CLIENT ) )
		return 1;

	if ( pentOther->v.flags & FL_CLIENT )
		return 0;

	// a rocket or grenade in flight
	if ( pentOther->v.owner && ( pentOther->v.owner->v.flags & FL_CLIENT ) )
		return 0;

	return 1;
}

//=========================================================
// Loadouts: what each player carries from one map to the next.
//
// The engine restores the maps, but players connect to every map afresh, so the DLL, which stays loaded, keeps these.
// The entry loadout is taken when the team leaves a map. It is given back on arrival, and again, with full health, when
// the new map restarts after a mission failure: its items are back then too.
// The death loadout is taken when a player dies. The player respawns with it, or takes it to the next map.
//=========================================================
#define MAX_LOADOUT_SETTINGS	6

// On an item: a gift of an admin or a cheat. New players do not get these with the weapons of the team. It is gone when
// the player touches the same item in the map.
#define SF_COOP_GIFT		( 1 << 28 )
BOOL g_fCoopGift;

typedef struct
{
	char	szName[32];
	int		iClip;
	BOOL	fGift;			// see SF_COOP_GIFT
	float	flSettings[MAX_LOADOUT_SETTINGS];	// customization, see ExchangeSettings
} loadoutitem_t;

typedef struct
{
	BOOL	fValid;
	BOOL	fArriving;		// not spawned on the new map yet: health and armor still count
	float	flHealth;
	float	flArmor;
	BOOL	fGasTank;
	char	szActive[32];
	int		rgAmmo[MAX_AMMO_SLOTS];		// W_Precache registers the ammo types in the same order on every map
	int		iItems;
	loadoutitem_t	rgItems[MAX_WEAPONS];
} loadout_t;

// By player slot. A level change reconnects every client: the engine gives them their old slot, found by address, but a
// new user id. ClientDisconnected runs only for players who really leave: see g_Absent.
static loadout_t g_EntryLoadouts[32];
static loadout_t g_DeathLoadouts[32];	// only for the current map
static char g_szLoadoutMap[64];			// the map they are for

static loadout_t *LoadoutForPlayer( loadout_t *pLoadouts, CBasePlayer *pPlayer )
{
	int i = pPlayer->entindex() - 1;
	return ( i >= 0 && i < ARRAYSIZE( g_EntryLoadouts ) ) ? &pLoadouts[i] : NULL;
}

template <class T> static void Exchange( T &field, float &flStored, BOOL fStore )
{
	if ( fStore )
		flStored = (float)field;
	else
		field = (T)flStored;
}

// Copies a weapon's customization to (fStore) or from a loadout.
static void ExchangeSettings( CBasePlayerItem *pItem, float *pfl, BOOL fStore )
{
	switch ( pItem->m_iId )
	{
	case WEAPON_FISTS:
		{
			CFists *pFists = (CFists *)pItem;
			Exchange( pFists->m_iWeapon, pfl[0], fStore );
			Exchange( pFists->pev->body, pfl[1], fStore );
		}
		break;
	case WEAPON_GAUSSPISTOL:
		{
			CGaussPistol *pGauss = (CGaussPistol *)pItem;
			Exchange( pGauss->m_iFireType, pfl[0], fStore );
			Exchange( pGauss->m_iSlidePos, pfl[1], fStore );
			Exchange( pGauss->m_iHaveSniperRifle, pfl[2], fStore );
			Exchange( pGauss->pev->body, pfl[3], fStore );	// the sniper barrel
		}
		break;
	case WEAPON_SHOTGUN:
		{
			CShotgun *pShotgun = (CShotgun *)pItem;
			Exchange( pShotgun->m_iSlidePos, pfl[0], fStore );
			Exchange( pShotgun->m_iNumShells, pfl[1], fStore );
		}
		break;
	case WEAPON_MINIGUN:
		{
			CMinigun *pMinigun = (CMinigun *)pItem;
			Exchange( pMinigun->pev->body, pfl[0], fStore );
			pMinigun->m_bWaterCooled = pMinigun->pev->body != 0;
		}
		break;
	case WEAPON_BEAMGUN:
		{
			CBeamGun *pBeamGun = (CBeamGun *)pItem;
			Exchange( pBeamGun->Configuration.frequency, pfl[0], fStore );
			Exchange( pBeamGun->Configuration.current, pfl[1], fStore );
			Exchange( pBeamGun->Configuration.voltage, pfl[2], fStore );
		}
		break;
	case WEAPON_DML:
		{
			CDml *pDml = (CDml *)pItem;
			Exchange( pDml->m_Config.launch, pfl[0], fStore );
			Exchange( pDml->m_Config.flightpath, pfl[1], fStore );
			Exchange( pDml->m_Config.detonate, pfl[2], fStore );
			Exchange( pDml->m_Config.payload, pfl[3], fStore );
			Exchange( pDml->m_fSpotActive, pfl[4], fStore );
		}
		break;
	case WEAPON_DMLGRENADE:
		{
			CDmlGrenade *pGrenade = (CDmlGrenade *)pItem;
			Exchange( pGrenade->m_Config.detonate, pfl[0], fStore );
			Exchange( pGrenade->m_Config.payload, pfl[1], fStore );
		}
		break;
	case WEAPON_SPCHEMICALGUN:
		{
			CSPChemicalGun *pChemGun = (CSPChemicalGun *)pItem;
			Exchange( pChemGun->m_iPressure, pfl[0], fStore );
			Exchange( pChemGun->m_iVelocity, pfl[1], fStore );
			Exchange( pChemGun->m_vSpread.x, pfl[2], fStore );	// the same in every direction
			pChemGun->m_vSpread.y = pChemGun->m_vSpread.z = pChemGun->m_vSpread.x;
			Exchange( pChemGun->ChemicalMixture.acid, pfl[3], fStore );
			Exchange( pChemGun->ChemicalMixture.base, pfl[4], fStore );
			Exchange( pChemGun->ChemicalMixture.nuet, pfl[5], fStore );
		}
		break;
	}
}

static void StoreLoadout( CBasePlayer *pPlayer, loadout_t *pLoadout )
{
	memset( pLoadout, 0, sizeof( *pLoadout ) );
	pLoadout->fValid = TRUE;
	pLoadout->fArriving = TRUE;
	pLoadout->flHealth = pPlayer->pev->health;
	pLoadout->flArmor = pPlayer->pev->armorvalue;
	pLoadout->fGasTank = pPlayer->m_bGasTank;
	memcpy( pLoadout->rgAmmo, pPlayer->m_rgAmmo, sizeof( pLoadout->rgAmmo ) );

	if ( pPlayer->m_pActiveItem )
		strncpy( pLoadout->szActive, STRING( pPlayer->m_pActiveItem->pev->classname ), sizeof( pLoadout->szActive ) - 1 );

	for ( int i = 0; i < MAX_ITEM_TYPES; i++ )
	{
		for ( CBasePlayerItem *pItem = pPlayer->m_rgpPlayerItems[i]; pItem; pItem = pItem->m_pNext )
		{
			if ( pLoadout->iItems >= ARRAYSIZE( pLoadout->rgItems ) )
				break;

			loadoutitem_t *pStored = &pLoadout->rgItems[ pLoadout->iItems++ ];
			strncpy( pStored->szName, STRING( pItem->pev->classname ), sizeof( pStored->szName ) - 1 );
			CBasePlayerWeapon *pWeapon = (CBasePlayerWeapon *)pItem->GetWeaponPtr();
			pStored->iClip = pWeapon ? pWeapon->m_iClip : -1;
			pStored->fGift = ( pItem->pev->spawnflags & SF_COOP_GIFT ) != 0;
			ExchangeSettings( pItem, pStored->flSettings, TRUE );
		}
	}
}

static CBasePlayerItem *FindPlayerItem( CBasePlayer *pPlayer, const char *pszName )
{
	for ( int i = 0; i < MAX_ITEM_TYPES; i++ )
	{
		for ( CBasePlayerItem *pItem = pPlayer->m_rgpPlayerItems[i]; pItem; pItem = pItem->m_pNext )
		{
			if ( FClassnameIs( pItem->pev, pszName ) )
				return pItem;
		}
	}
	return NULL;
}

static void GiveLoadout( CBasePlayer *pPlayer, loadout_t *pLoadout )
{
	int i;

	// Backwards: customization items are in slot 0, and a weapon brings its own. Given first, they would be there twice,
	// and the second one would lie on the floor for the next player.
	for ( i = pLoadout->iItems - 1; i >= 0; i-- )
	{
		loadoutitem_t *pStored = &pLoadout->rgItems[i];
		if ( CoopIsWeaponBanned( pStored->szName ) )
			continue;

		CBasePlayerItem *pItem = FindPlayerItem( pPlayer, pStored->szName );
		if ( !pItem )
		{
			// a copy of the name: the entity keeps the string, and this array is overwritten later
			pPlayer->GiveNamedItem( STRING( ALLOC_STRING( pStored->szName ) ) );
			pItem = FindPlayerItem( pPlayer, pStored->szName );
		}
		if ( !pItem )
		{
			ALERT( at_console, "Co-op: could not give %s back\n", pStored->szName );
			continue;
		}

		CBasePlayerWeapon *pWeapon = (CBasePlayerWeapon *)pItem->GetWeaponPtr();
		if ( pWeapon )
			pWeapon->m_iClip = pStored->iClip;
		if ( pStored->fGift )
			pItem->pev->spawnflags |= SF_COOP_GIFT;
		ExchangeSettings( pItem, pStored->flSettings, FALSE );
		pItem->UpdateOwner();	// the sliders on the customization screen
	}

	// after the weapons, which come with ammo
	memcpy( pPlayer->m_rgAmmo, pLoadout->rgAmmo, sizeof( pPlayer->m_rgAmmo ) );
	pPlayer->m_bGasTank = pLoadout->fGasTank != FALSE;

	if ( pLoadout->fArriving )
	{
		pPlayer->pev->health = pLoadout->flHealth;
		pPlayer->pev->armorvalue = pLoadout->flArmor;
		pLoadout->fArriving = FALSE;
	}

	if ( pLoadout->szActive[0] )
		pPlayer->SelectItem( pLoadout->szActive );
	if ( !pPlayer->m_pActiveItem )
		pPlayer->SelectItem( "weapon_gausspistol" );	// for example after driving the tank
	if ( !pPlayer->m_pActiveItem )
		pPlayer->SelectItem( "weapon_fists" );
}

//=========================================================
// What a player gets who has no loadout: a new one, or anyone at the start of a campaign (coop_start_weapons).
//
// The server decides, from the campaign: a new player gets the kinds of weapons that the team has. The first player gets
// what the campaign has given up to the map, by the weapons that lie in the maps: nothing before the pistol range.
//=========================================================
static const char *g_rgpszStartWeapons[] =
{
	"weapon_fists", "weapon_gausspistol", "cust_2GaussPistolSniper", "weapon_shotgun", "weapon_minigun", "cust_2MinigunCooled",
	"weapon_beamgun", "weapon_dml", "weapon_dmlGrenade", "weapon_SPchemicalgun",
};
enum
{
	START_FISTS = 1<<0, START_GAUSS = 1<<1, START_SNIPER = 1<<2, START_SHOTGUN = 1<<3, START_MINIGUN = 1<<4, START_COOLERS = 1<<5,
	START_BEAMGUN = 1<<6, START_DML = 1<<7, START_CHEMGUN = 1<<9,
	START_BASIC = START_FISTS | START_GAUSS
};

// In the order of the campaign, compared by the beginning of the name: the first match counts
static const struct
{
	const char	*pszMap;
	int			iWeapons;
} g_StartWeapons[] =
{
	{ "city1",		0 },
	{ "city2",		0 },	// the fists are in city2b
	{ "city3",		START_FISTS },
	{ "mayan0",		START_BASIC },
	{ "mayan1",		START_BASIC | START_SHOTGUN },
	{ "mayan3",		START_BASIC | START_SHOTGUN },
	{ "demo",		START_BASIC | START_SHOTGUN },
	{ "mayan4",		START_BASIC | START_SHOTGUN | START_DML },
	{ "mayan6",		START_BASIC | START_SHOTGUN | START_DML },
	{ "mayan8",		START_BASIC | START_SHOTGUN | START_DML | START_MINIGUN },
	{ "rust1",		START_BASIC | START_SHOTGUN | START_DML | START_MINIGUN },
	{ "rust2",		START_BASIC | START_SHOTGUN | START_DML | START_MINIGUN },	// the beam gun is in rust2a
	{ "rust",		START_BASIC | START_SHOTGUN | START_DML | START_MINIGUN | START_BEAMGUN },
	{ "west1",		START_BASIC },	// everything was taken away
	{ "west2",		START_BASIC | START_SHOTGUN | START_DML | START_SNIPER },
	{ "west3a",		START_BASIC | START_SHOTGUN | START_DML | START_SNIPER | START_MINIGUN },
	{ "west",		START_BASIC | START_SHOTGUN | START_DML | START_SNIPER | START_MINIGUN | START_COOLERS },
	{ "rebar3",		START_BASIC | START_SHOTGUN | START_DML | START_SNIPER | START_MINIGUN | START_COOLERS | START_CHEMGUN },
	{ "rebar",		START_BASIC | START_SHOTGUN | START_DML | START_SNIPER | START_MINIGUN | START_COOLERS },
};

static int WeaponsOfTeam( CBasePlayer *pNew, BOOL &fTeam )
{
	int iWeapons = 0;
	fTeam = FALSE;
	for ( int i = 1; i <= gpGlobals->maxClients; i++ )
	{
		CBasePlayer *pPlayer = (CBasePlayer *)UTIL_PlayerByIndex( i );
		if ( !IsConnectedPlayer( pPlayer ) || pPlayer == pNew || !pPlayer->IsAlive() )
			continue;
		fTeam = TRUE;
		for ( int j = 0; j < ARRAYSIZE( g_rgpszStartWeapons ); j++ )
		{
			CBasePlayerItem *pItem = FindPlayerItem( pPlayer, g_rgpszStartWeapons[j] );
			if ( pItem && !( pItem->pev->spawnflags & SF_COOP_GIFT ) )
				iWeapons |= 1 << j;
		}
	}
	return iWeapons;
}

static void GiveStartWeapons( CBasePlayer *pPlayer )
{
	int i, iWeapons = START_BASIC;		// maps that are not in the campaign
	BOOL fTeam = FALSE;

	if ( !coop_start_weapons.value )
		return;
	for ( i = 0; i < ARRAYSIZE( g_StartWeapons ); i++ )
	{
		if ( strnicmp( STRING( gpGlobals->mapname ), g_StartWeapons[i].pszMap, strlen( g_StartWeapons[i].pszMap ) ) )
			continue;
		iWeapons = g_StartWeapons[i].iWeapons;
		break;
	}
	int iTeam = WeaponsOfTeam( pPlayer, fTeam );
	if ( fTeam )
		iWeapons = iTeam;

	for ( i = 0; i < ARRAYSIZE( g_rgpszStartWeapons ); i++ )
	{
		if ( ( iWeapons & ( 1 << i ) ) && !CoopIsWeaponBanned( g_rgpszStartWeapons[i] ) && !FindPlayerItem( pPlayer, g_rgpszStartWeapons[i] ) )
			pPlayer->GiveNamedItem( g_rgpszStartWeapons[i] );
	}
	pPlayer->SelectItem( FindPlayerItem( pPlayer, "weapon_gausspistol" ) ? "weapon_gausspistol" : "weapon_fists" );
	ALERT( at_console, "Co-op: player %d starts with weapons %x, from %s\n", pPlayer->entindex(), iWeapons, fTeam ? "the team" : "the campaign" );
}

//=========================================================
// Dropping a weapon on death (coop_drop_weapon)
//=========================================================
#define SF_COOP_DROPPED		( 1 << 29 )

typedef struct
{
	int		iId;
	const char	*pszAmmo;
	const char	*rgpszCustomization[4];
} droppable_t;

// Not the fists and the Gauss pistol: everyone keeps those.
static const droppable_t g_Droppable[] =
{
	{ WEAPON_SHOTGUN,		"buckshot",		{ "cust_1ShotgunSpread", "cust_2ShotgunShells" } },
	{ WEAPON_MINIGUN,		"9mm",			{ "cust_1MinigunSpin", "cust_2MinigunCooled" } },
	{ WEAPON_BEAMGUN,		"battery",		{ "cust_1BeamFrequency", "cust_2BeamCurrent", "cust_3BeamVoltage" } },
	{ WEAPON_DML,			"missiles",		{ "cust_1DMLLaunch", "cust_2DMLFlightpath", "cust_3DMLDetonate", "cust_4DMLPayload" } },
	{ WEAPON_DMLGRENADE,	"missiles",		{ "cust_1DMLGrenDetonate", "cust_2DMLGrenPayload" } },
	{ WEAPON_SPCHEMICALGUN,	"ChemicalAcid",	{ "cust_1SPChemicalGunPressure", "cust_2ChemAcid", "cust_3ChemBase", "cust_4ChemNuet" } },
};

static const droppable_t *FindDroppable( CBasePlayerItem *pItem )
{
	for ( int i = 0; pItem && i < ARRAYSIZE( g_Droppable ); i++ )
	{
		if ( g_Droppable[i].iId == pItem->m_iId )
			return &g_Droppable[i];
	}
	return NULL;
}

static void RemoveFromLoadout( loadout_t *pLoadout, const char *pszName )
{
	for ( int i = 0; pszName && i < pLoadout->iItems; i++ )
	{
		if ( stricmp( pLoadout->rgItems[i].szName, pszName ) )
			continue;
		pLoadout->iItems--;
		memmove( &pLoadout->rgItems[i], &pLoadout->rgItems[i + 1], ( pLoadout->iItems - i ) * sizeof( loadoutitem_t ) );
		return;
	}
}

// coop_banned_weapons: class names with spaces between them
BOOL CoopIsWeaponBanned( const char *pszName )
{
	const char *psz = coop_banned_weapons.string;
	if ( !g_pGameRules->IsCoOp() || !psz )
		return FALSE;
	while ( *psz )
	{
		psz += strspn( psz, " ,;" );
		int iLength = strcspn( psz, " ,;" );
		if ( iLength && iLength == (int)strlen( pszName ) && !strnicmp( psz, pszName, iLength ) )
			return TRUE;
		psz += iLength;
	}
	return FALSE;
}

// Puts a copy of the weapon in hand on the ground, or a random other one if that cannot be dropped, and takes it out of
// the loadout that the player respawns with. The weapon itself goes with the rest of the dead player's items.
static void DropWeapon( CBasePlayer *pPlayer, loadout_t *pLoadout )
{
	CBasePlayerItem *pDrop = FindDroppable( pPlayer->m_pActiveItem ) ? pPlayer->m_pActiveItem : NULL;
	int i, iSeen = 0;

	for ( i = 0; !FindDroppable( pPlayer->m_pActiveItem ) && i < MAX_ITEM_TYPES; i++ )
	{
		for ( CBasePlayerItem *pItem = pPlayer->m_rgpPlayerItems[i]; pItem; pItem = pItem->m_pNext )
		{
			if ( FindDroppable( pItem ) && RANDOM_LONG( 0, iSeen++ ) == 0 )
				pDrop = pItem;
		}
	}
	if ( !pDrop )
		return;

	const char *pszName = STRING( pDrop->pev->classname );
	CBaseEntity *pEntity = CBaseEntity::Create( (char *)pszName, pPlayer->pev->origin, Vector( 0, pPlayer->pev->angles.y, 0 ) );
	CBasePlayerItem *pNew = (CBasePlayerItem *)pEntity;
	if ( !pNew )
		return;
	pNew->pev->spawnflags |= SF_NORESPAWN | SF_COOP_DROPPED | ( pDrop->pev->spawnflags & SF_COOP_GIFT );
	pNew->pev->velocity = pPlayer->pev->velocity * 0.5 + Vector( 0, 0, 100 );

	float flSettings[MAX_LOADOUT_SETTINGS] = { 0 };
	ExchangeSettings( pDrop, flSettings, TRUE );
	ExchangeSettings( pNew, flSettings, FALSE );

	// Its ammo goes along, unless another weapon of the player uses the same
	const droppable_t *pType = FindDroppable( pDrop );
	BOOL fShared = FALSE;
	for ( i = 0; i < MAX_ITEM_TYPES; i++ )
	{
		for ( CBasePlayerItem *pItem = pPlayer->m_rgpPlayerItems[i]; pItem; pItem = pItem->m_pNext )
		{
			const droppable_t *pOther = FindDroppable( pItem );
			if ( pItem != pDrop && pOther && !strcmp( pOther->pszAmmo, pType->pszAmmo ) )
				fShared = TRUE;
		}
	}

	CBasePlayerWeapon *pNewWeapon = (CBasePlayerWeapon *)pNew;
	pNewWeapon->m_iClip = ( (CBasePlayerWeapon *)pDrop )->m_iClip;
	pNewWeapon->m_iDefaultAmmo = 0;
	int iAmmo = CBasePlayer::GetAmmoIndex( pType->pszAmmo );
	if ( !fShared && iAmmo > 0 )
	{
		pNewWeapon->m_iDefaultAmmo = pLoadout->rgAmmo[iAmmo];
		pLoadout->rgAmmo[iAmmo] = 0;
	}

	RemoveFromLoadout( pLoadout, pszName );
	for ( i = 0; i < ARRAYSIZE( pType->rgpszCustomization ); i++ )
		RemoveFromLoadout( pLoadout, pType->rgpszCustomization[i] );
	if ( !stricmp( pLoadout->szActive, pszName ) )
		pLoadout->szActive[0] = 0;

	ALERT( at_console, "Co-op: player %d drops %s with %d ammo\n", pPlayer->entindex(), pszName, pNewWeapon->m_iDefaultAmmo );
}

// A dropped weapon waits for a player who does not have it. Others would take only its ammo, and the weapon would be gone.
BOOL CCoopRules::CanHavePlayerItem( CBasePlayer *pPlayer, CBasePlayerItem *pWeapon )
{
	if ( CoopIsWeaponBanned( STRING( pWeapon->pev->classname ) ) )
		return FALSE;

	// here and not in PlayerGotWeapon, which a player with full ammo does not get to
	CBasePlayerItem *pOwn = ( g_fCoopGift || pPlayer->pev->deadflag != DEAD_NO ) ? NULL : FindPlayerItem( pPlayer, STRING( pWeapon->pev->classname ) );
	if ( pOwn && pOwn != pWeapon && !( pWeapon->pev->spawnflags & SF_COOP_GIFT ) )
		pOwn->pev->spawnflags &= ~SF_COOP_GIFT;

	if ( ( pWeapon->pev->spawnflags & SF_COOP_DROPPED ) && pPlayer->HasPlayerItem( pWeapon ) )
		return FALSE;
	return CHalfLifeRules::CanHavePlayerItem( pPlayer, pWeapon );
}

void CCoopRules::PlayerGotWeapon( CBasePlayer *pPlayer, CBasePlayerItem *pWeapon )
{
	CHalfLifeRules::PlayerGotWeapon( pPlayer, pWeapon );
	if ( g_fCoopGift )
		pWeapon->pev->spawnflags |= SF_COOP_GIFT;
	if ( !( pWeapon->pev->spawnflags & SF_COOP_DROPPED ) )
		return;

	pWeapon->pev->spawnflags &= ~SF_COOP_DROPPED;
	ALERT( at_console, "Co-op: player %d picks up a dropped %s\n", pPlayer->entindex(), STRING( pWeapon->pev->classname ) );

	// the coolers are an item of their own, which the minigun does not bring along
	if ( pWeapon->m_iId == WEAPON_MINIGUN && pWeapon->pev->body && !pPlayer->HasNamedPlayerItem( "cust_2MinigunCooled" ) )
	{
		g_fCoopGift = ( pWeapon->pev->spawnflags & SF_COOP_GIFT ) != 0;
		pPlayer->GiveNamedItem( "cust_2MinigunCooled" );
		g_fCoopGift = FALSE;
	}
}

//=========================================================
// Respawning (coop_respawn, coop_respawn_delay, coop_respawn_limit) and watching the others meanwhile
//=========================================================
#define DEATH_VIEW_TIME		3	// seconds at the own body before the view goes to a teammate
#define TEAM_RESTART_TIME	5	// seconds after the last death
#define CAMERA_DISTANCE		96

typedef struct
{
	float	flDeathTime;
	int		iRespawns;		// used in this level
	BOOL	fStayDead;		// was dead on leaving, and is back
	int		iCountdown;		// the number on the screen
	EHANDLE	hCamera;		// set while watching
	EHANDLE	hWatched;
} deadplayer_t;

static deadplayer_t g_Dead[32];		// by player slot, only for the current map
static float g_flTeamRestart;		// 0: somebody is alive or will be

//=========================================================
// Players who are not here: they left, or the campaign was continued from the checkpoint file and they have not
// connected yet. They get back what they had, and stay dead if they were.
//=========================================================
typedef struct
{
	BOOL	fUsed;
	char	szId[32];		// "_coop_id" of the game folder, made up by the client DLL. The engine does not show it to the other players
	char	szName[32];
	loadout_t	entry;
	// only for the current map:
	loadout_t	current;	// what they had on leaving, or at death
	BOOL	fDead;
	float	flDeathTime;
	int		iRespawns;
} absent_t;

static absent_t g_Absent[32];

static void SetIdentity( absent_t *pAbsent, CBasePlayer *pPlayer )
{
	char *pszInfo = g_engfuncs.pfnGetInfoKeyBuffer( pPlayer->edict() );
	memset( pAbsent, 0, sizeof( *pAbsent ) );
	pAbsent->fUsed = TRUE;
	strncpy( pAbsent->szId, g_engfuncs.pfnInfoKeyValue( pszInfo, "_coop_id" ), sizeof( pAbsent->szId ) - 1 );
	strncpy( pAbsent->szName, STRING( pPlayer->pev->netname ), sizeof( pAbsent->szName ) - 1 );
}

static absent_t *FreeAbsent( void )
{
	for ( int i = 0; i < ARRAYSIZE( g_Absent ); i++ )
	{
		if ( !g_Absent[i].fUsed )
			return &g_Absent[i];
	}
	return &g_Absent[ RANDOM_LONG( 0, ARRAYSIZE( g_Absent ) - 1 ) ];
}

// The same game folder and name, else the same game folder. A name alone proves nothing.
static absent_t *FindAbsent( CBasePlayer *pPlayer )
{
	absent_t who;
	SetIdentity( &who, pPlayer );

	absent_t *pSameFolder = NULL;
	for ( int i = 0; i < ARRAYSIZE( g_Absent ); i++ )
	{
		absent_t *pAbsent = &g_Absent[i];
		if ( !pAbsent->fUsed || strcmp( pAbsent->szId, who.szId ) )
			continue;
		if ( !strcmp( pAbsent->szName, who.szName ) )
			return pAbsent;
		pSameFolder = pAbsent;
	}
	return pSameFolder;
}

//=========================================================
// Where the team arrives: at the spot of the player who caused the level change, measured from the landmark that both
// maps have, as in single player. The info_player_start is often thousands of units away from there.
//=========================================================
typedef struct
{
	BOOL	fValid;
	char	szMap[64];
	char	szLandmark[64];		// empty: vecSpot is a place in the map
	Vector	vecSpot;			// where a standing player's origin is
	Vector	vecAngles;
	char	szMover[64];		// globalname of the train that the player stood on
	Vector	vecOnMover;
} arrival_t;

static arrival_t g_Arrival;
static char g_szCheckpointMap[64];	// the map that the checkpoint file is for
static BOOL g_fNewCampaign;			// nothing saved yet
static BOOL g_fContinued;			// the globals came from the checkpoint file, the map is about to be
static BOOL g_fSaveCheckpoint;		// as soon as everyone is there
static float g_flFirstThink;		// 0: the map has just started
#define CHECKPOINT_MAX_WAIT	20		// seconds

static Vector StandingOrigin( CBaseEntity *pPlayer )
{
	Vector vecOrigin = pPlayer->pev->origin;
	if ( pPlayer->pev->flags & FL_DUCKING )
		vecOrigin.z += VEC_DUCK_HULL_MIN.z - VEC_HULL_MIN.z;
	return vecOrigin;
}

static CBaseEntity *FindMover( const char *pszGlobalName )
{
	if ( !pszGlobalName[0] )
		return NULL;
	CBaseEntity *pMover = CBaseEntity::Instance( FIND_ENTITY_BY_STRING( NULL, "globalname", pszGlobalName ) );
	return ( pMover && !pMover->IsDormant() ) ? pMover : NULL;
}

static void SetArrival( CBaseEntity *pPlayer, const char *pszMap, const char *pszLandmark )
{
	memset( &g_Arrival, 0, sizeof( g_Arrival ) );
	strncpy( g_Arrival.szMap, pszMap, sizeof( g_Arrival.szMap ) - 1 );
	strncpy( g_Arrival.szLandmark, pszLandmark, sizeof( g_Arrival.szLandmark ) - 1 );
	g_Arrival.vecSpot = StandingOrigin( pPlayer );
	g_Arrival.vecAngles = Vector( 0, pPlayer->pev->v_angle.y, 0 );
	g_Arrival.fValid = TRUE;

	if ( pszLandmark[0] )
	{
		edict_t *pentLandmark = CChangeLevel_FindLandmark( pszLandmark );
		if ( FNullEnt( pentLandmark ) )
			g_Arrival.fValid = FALSE;
		else
			g_Arrival.vecSpot = g_Arrival.vecSpot - pentLandmark->v.origin;
	}

	CBaseEntity *pGround = pPlayer->pev->groundentity ? CBaseEntity::Instance( pPlayer->pev->groundentity ) : NULL;
	if ( pGround && pGround->pev->globalname )
	{
		Vector vecForward, vecRight, vecUp;
		UTIL_MakeVectorsPrivate( pGround->pev->angles, vecForward, vecRight, vecUp );
		Vector vecOffset = StandingOrigin( pPlayer ) - pGround->pev->origin;
		strncpy( g_Arrival.szMover, STRING( pGround->pev->globalname ), sizeof( g_Arrival.szMover ) - 1 );
		g_Arrival.vecOnMover = Vector( DotProduct( vecOffset, vecForward ), DotProduct( vecOffset, vecRight ), DotProduct( vecOffset, vecUp ) );
	}
}

static BOOL IsRoomAt( const Vector &vecOrigin, int iHull )
{
	TraceResult tr;
	UTIL_TraceHull( vecOrigin, vecOrigin, ignore_monsters, iHull, NULL, &tr );
	return !tr.fStartSolid && !tr.fAllSolid;
}

// city1a, city1b: the info_player_start is above the first node of the track, where the train is only at the beginning.
// Whoever spawns later would fall down the shaft. Gives the same place on the train where it is now.
static BOOL FindSpotOnTrain( Vector &vecSpot )
{
	CBaseEntity *pTrain = NULL;
	while ( ( pTrain = UTIL_FindEntityByClassname( pTrain, "func_tracktrain" ) ) != NULL )
	{
		if ( pTrain->pev->globalname && !pTrain->IsDormant() )
			break;
	}
	CBaseEntity *pStart = UTIL_FindEntityByClassname( NULL, "info_player_start" );
	if ( !pTrain || !pStart )
		return FALSE;

	CBaseEntity *pNode = NULL;
	while ( ( pNode = UTIL_FindEntityByClassname( pNode, "path_track" ) ) != NULL )
	{
		Vector vecOffset = pStart->pev->origin - pNode->pev->origin;
		if ( vecOffset.Length2D() <= 32 && vecOffset.z > 0 && vecOffset.z <= 128 )
		{
			vecSpot = pTrain->pev->origin + Vector( 0, 0, vecOffset.z );
			return TRUE;
		}
	}
	return FALSE;
}

// Puts the player at the arrival spot. FALSE if there is none, then the player is at the first info_player_start.
static BOOL PlaceAtArrival( CBasePlayer *pPlayer )
{
	CBaseEntity *pMover = g_Arrival.fValid ? FindMover( g_Arrival.szMover ) : NULL;
	Vector vecTrain;
	if ( !pMover && FindSpotOnTrain( vecTrain ) )
	{
		for ( int i = 1; i <= 37; i += 6 )
		{
			if ( IsRoomAt( vecTrain + Vector( 0, 0, i ), human_hull ) )
			{
				pPlayer->pev->origin = vecTrain + Vector( 0, 0, i );
				ALERT( at_console, "Co-op: player %d starts on the train\n", pPlayer->entindex() );
				return TRUE;
			}
		}
	}
	if ( !g_Arrival.fValid )
		return FALSE;

	Vector vecSpot = g_Arrival.vecSpot;
	if ( pMover )
	{
		Vector vecForward, vecRight, vecUp;
		UTIL_MakeVectorsPrivate( pMover->pev->angles, vecForward, vecRight, vecUp );
		vecSpot = pMover->pev->origin + vecForward * g_Arrival.vecOnMover.x + vecRight * g_Arrival.vecOnMover.y + vecUp * g_Arrival.vecOnMover.z;
	}
	else if ( g_Arrival.szLandmark[0] )
	{
		edict_t *pentLandmark = CChangeLevel_FindLandmark( g_Arrival.szLandmark );
		if ( FNullEnt( pentLandmark ) )
			return FALSE;
		vecSpot = vecSpot + pentLandmark->v.origin;
	}

	pPlayer->pev->angles = g_Arrival.vecAngles;
	for ( int iUp = 1; iUp <= 19; iUp += 6 )
	{
		if ( IsRoomAt( vecSpot + Vector( 0, 0, iUp ), human_hull ) )
		{
			pPlayer->pev->origin = vecSpot + Vector( 0, 0, iUp );
			return TRUE;
		}
	}

	Vector vecDucked = vecSpot + VEC_HULL_MIN - VEC_DUCK_HULL_MIN + Vector( 0, 0, 1 );
	vecDucked.x = vecSpot.x;
	vecDucked.y = vecSpot.y;
	if ( IsRoomAt( vecDucked, head_hull ) )
	{
		pPlayer->pev->origin = vecDucked;
		pPlayer->pev->flags |= FL_DUCKING;
		return TRUE;
	}

	// Something is in the way: the nearest start
	CBaseEntity *pStart = NULL, *pNearest = NULL;
	while ( ( pStart = UTIL_FindEntityByClassname( pStart, "info_player_start" ) ) != NULL )
	{
		if ( !pNearest || ( pStart->pev->origin - vecSpot ).Length() < ( pNearest->pev->origin - vecSpot ).Length() )
			pNearest = pStart;
	}
	ALERT( at_console, "Co-op: no room at the arrival spot (%d %d %d)\n", (int)vecSpot.x, (int)vecSpot.y, (int)vecSpot.z );
	if ( !pNearest )
		return FALSE;
	pPlayer->pev->origin = pNearest->pev->origin + Vector( 0, 0, 1 );
	pPlayer->pev->angles = pNearest->pev->angles;
	return TRUE;
}

// A lift that was at the spot may be elsewhere by now: then next to a teammate who stands somewhere
static void AvoidShaft( CBasePlayer *pPlayer )
{
	TraceResult tr;
	Vector vecSpot = pPlayer->pev->origin;
	UTIL_TraceLine( vecSpot, vecSpot - Vector( 0, 0, 256 ), ignore_monsters, NULL, &tr );
	if ( tr.flFraction < 1 )
		return;

	CBasePlayer *pOther = NULL;
	while ( ( pOther = UTIL_NextEventPlayer( pOther, NULL ) ) != NULL )
	{
		if ( pOther == pPlayer || !( pOther->pev->flags & FL_ONGROUND ) || pOther->pev->movetype != MOVETYPE_WALK )
			continue;
		pPlayer->pev->origin = pOther->pev->origin;
		pPlayer->pev->angles = Vector( 0, pOther->pev->v_angle.y, 0 );
		pPlayer->pev->flags |= pOther->pev->flags & FL_DUCKING;
		ALERT( at_console, "Co-op: no floor at the spot, player %d spawns at player %d\n", pPlayer->entindex(), pOther->entindex() );
		return;
	}
}

edict_t *CCoopRules::GetPlayerSpawnSpot( CBasePlayer *pPlayer )
{
	edict_t *pentSpot = CHalfLifeRules::GetPlayerSpawnSpot( pPlayer );
	BOOL fPlaced = PlaceAtArrival( pPlayer );
	AvoidShaft( pPlayer );
	if ( fPlaced )
		ALERT( at_console, "Co-op: player %d arrives at %d %d %d%s\n", pPlayer->entindex(), (int)pPlayer->pev->origin.x,
			(int)pPlayer->pev->origin.y, (int)pPlayer->pev->origin.z, FindMover( g_Arrival.szMover ) ? " on the train" : "" );
	return pentSpot;
}

// An event moved the whole team: whoever respawns, does so there. The way back is usually closed.
void CoopTeamMoved( const Vector &vecSpot )
{
	if ( !g_pGameRules->IsCoOp() )
		return;
	Vector vecAngles = g_Arrival.vecAngles;
	memset( &g_Arrival, 0, sizeof( g_Arrival ) );
	strncpy( g_Arrival.szMap, STRING( gpGlobals->mapname ), sizeof( g_Arrival.szMap ) - 1 );
	g_Arrival.vecSpot = vecSpot;
	g_Arrival.vecAngles = vecAngles;
	g_Arrival.fValid = TRUE;
}

// The way back starts close to the arrival spot. Whoever spawns inside it has to step out before it counts, or the team
// would go back and forth for ever.
typedef struct
{
	float	flSpawnTime;
	float	flLastTouch;
	EHANDLE	hExit;
} spawnexit_t;
static spawnexit_t g_SpawnExits[33];

BOOL CoopSpawnedInExit( CBaseEntity *pPlayer, CBaseEntity *pExit )
{
	if ( !g_pGameRules->IsCoOp() )
		return FALSE;

	spawnexit_t *pSpawn = &g_SpawnExits[ pPlayer->entindex() ];
	if ( gpGlobals->time < pSpawn->flSpawnTime + 0.5 )
		pSpawn->hExit = pExit;
	else if ( pSpawn->hExit != pExit || gpGlobals->time > pSpawn->flLastTouch + 0.5 )
		return FALSE;
	pSpawn->flLastTouch = gpGlobals->time;
	return TRUE;
}

//=========================================================
// Level changes and checkpoints. The engine does the work: see "CO-OP" in sv_save.c.
//=========================================================
void CoopChangeLevel( const char *pszMap, const char *pszLandmark, CBaseEntity *pPlayer )
{
	SetArrival( pPlayer, pszMap, pszLandmark );
	CoopSaveLoadouts( pszMap );
	if ( pszLandmark[0] )
		SERVER_COMMAND( UTIL_VarArgs( "coop_changelevel \"%s\" \"%s\"\n", pszMap, pszLandmark ) );
	else
		CHANGE_LEVEL( (char *)pszMap, NULL );
}

static void WriteCheckpoint( void )
{
	strncpy( g_szCheckpointMap, STRING( gpGlobals->mapname ), sizeof( g_szCheckpointMap ) - 1 );
	SERVER_COMMAND( g_fNewCampaign ? "coop_save new\n" : "coop_save\n" );
	g_fNewCampaign = FALSE;
}

// trigger_autosave
void CoopCheckpoint( CBaseEntity *pPlayer )
{
	for ( int i = 1; i <= gpGlobals->maxClients; i++ )
	{
		CBasePlayer *pOther = (CBasePlayer *)UTIL_PlayerByIndex( i );
		if ( !IsConnectedPlayer( pOther ) )
			continue;

		loadout_t *pEntry = LoadoutForPlayer( g_EntryLoadouts, pOther );
		loadout_t *pDeath = LoadoutForPlayer( g_DeathLoadouts, pOther );
		if ( pOther->IsAlive() )
			StoreLoadout( pOther, pEntry );
		else if ( pDeath->fValid )
			*pEntry = *pDeath;
		pEntry->fArriving = FALSE;		// full health after a failure
	}
	strncpy( g_szLoadoutMap, STRING( gpGlobals->mapname ), sizeof( g_szLoadoutMap ) - 1 );

	// Not on something that moves or in the air: it will be elsewhere then
	if ( ( pPlayer->pev->flags & FL_ONGROUND ) && pPlayer->pev->movetype == MOVETYPE_WALK
		&& ( !pPlayer->pev->groundentity || ENTINDEX( pPlayer->pev->groundentity ) == 0 ) )
		SetArrival( pPlayer, STRING( gpGlobals->mapname ), "" );

	WriteCheckpoint();
	UTIL_ClientPrintAll( HUD_PRINTNOTIFY, "Checkpoint\n" );
}

// Mission failure, or everyone is dead
void CoopRestartLevel( void )
{
	ALERT( at_console, "Co-op: restarting %s\n", STRING( gpGlobals->mapname ) );
	if ( !stricmp( g_szCheckpointMap, STRING( gpGlobals->mapname ) ) )
		SERVER_COMMAND( "coop_continue\n" );
	else
		CHANGE_LEVEL( (char *)STRING( gpGlobals->mapname ), NULL );	// the first map of a campaign
}

// The checkpoint file, after the global states of the map: one header, then one record for each player.
typedef struct
{
	int		iRecordSize;	// another build may have another format
	int		iPlayers;
	char	szMap[64];
	arrival_t	arrival;
} coopheader_t;

static TYPEDESCRIPTION g_HeaderSaveData[] = { { FIELD_CHARACTER, "coopheader", 0, sizeof( coopheader_t ), 0 } };
static TYPEDESCRIPTION g_PlayerSaveData[] = { { FIELD_CHARACTER, "coopplayer", 0, sizeof( absent_t ), 0 } };

void CoopSaveCampaign( CSave &save )
{
	static absent_t rgPlayers[64];
	coopheader_t header;
	memset( &header, 0, sizeof( header ) );
	header.iRecordSize = sizeof( absent_t );
	strncpy( header.szMap, STRING( gpGlobals->mapname ), sizeof( header.szMap ) - 1 );
	header.arrival = g_Arrival;

	int i;
	for ( i = 1; i <= gpGlobals->maxClients; i++ )
	{
		CBasePlayer *pPlayer = (CBasePlayer *)UTIL_PlayerByIndex( i );
		loadout_t *pLoadout = IsConnectedPlayer( pPlayer ) ? LoadoutForPlayer( g_EntryLoadouts, pPlayer ) : NULL;
		if ( !pLoadout || !pLoadout->fValid )
			continue;
		absent_t *pRecord = &rgPlayers[ header.iPlayers++ ];
		SetIdentity( pRecord, pPlayer );
		pRecord->entry = *pLoadout;
	}
	for ( i = 0; i < ARRAYSIZE( g_Absent ); i++ )
	{
		if ( g_Absent[i].fUsed && g_Absent[i].entry.fValid )
			rgPlayers[ header.iPlayers++ ] = g_Absent[i];
	}

	save.WriteFields( "COOP", &header, g_HeaderSaveData, ARRAYSIZE( g_HeaderSaveData ) );
	for ( i = 0; i < header.iPlayers; i++ )
		save.WriteFields( "COOPPLAYER", &rgPlayers[i], g_PlayerSaveData, ARRAYSIZE( g_PlayerSaveData ) );
	ALERT( at_console, "Co-op: checkpoint with %d players\n", header.iPlayers );
}

void CoopRestoreCampaign( CRestore &restore )
{
	coopheader_t header;
	memset( &header, 0, sizeof( header ) );
	memset( g_Absent, 0, sizeof( g_Absent ) );
	memset( g_EntryLoadouts, 0, sizeof( g_EntryLoadouts ) );
	g_fContinued = TRUE;
	g_fNewCampaign = FALSE;

	restore.ReadFields( "COOP", &header, g_HeaderSaveData, ARRAYSIZE( g_HeaderSaveData ) );
	header.szMap[ sizeof( header.szMap ) - 1 ] = 0;
	strcpy( g_szLoadoutMap, header.szMap );
	strcpy( g_szCheckpointMap, header.szMap );
	g_Arrival = header.arrival;
	if ( header.iRecordSize != sizeof( absent_t ) )
	{
		ALERT( at_console, "Co-op: the checkpoint is from another build, everyone starts as a new player\n" );
		memset( &g_Arrival, 0, sizeof( g_Arrival ) );
		return;
	}

	for ( int i = 0; i < header.iPlayers && i < ARRAYSIZE( g_Absent ); i++ )
	{
		absent_t *pAbsent = &g_Absent[i];
		restore.ReadFields( "COOPPLAYER", pAbsent, g_PlayerSaveData, ARRAYSIZE( g_PlayerSaveData ) );
		pAbsent->szId[ sizeof( pAbsent->szId ) - 1 ] = 0;
		pAbsent->szName[ sizeof( pAbsent->szName ) - 1 ] = 0;
		pAbsent->entry.fArriving = FALSE;	// full health
		if ( pAbsent->entry.iItems < 0 || pAbsent->entry.iItems > ARRAYSIZE( pAbsent->entry.rgItems ) )
			memset( pAbsent, 0, sizeof( *pAbsent ) );
	}
}

// Players connect to every map afresh, so nothing of theirs belongs in its saved state.
BOOL CoopIsPlayersEntity( CBaseEntity *pEntity )
{
	if ( !g_pGameRules || !g_pGameRules->IsCoOp() )
		return FALSE;
	if ( pEntity->IsPlayer() )
		return TRUE;
	return ( pEntity->pev->owner && ( pEntity->pev->owner->v.flags & FL_CLIENT ) )
		|| ( pEntity->pev->aiment && ( pEntity->pev->aiment->v.flags & FL_CLIENT ) );
}

//=========================================================
// trigger_camera shows everyone the same
//=========================================================
static int g_rgiCameraView[33];		// by player: entity index of the camera
static int g_iCamera;				// the last one that was started; earlier ones may go on thinking

void CoopCameraStart( CBaseEntity *pCamera )
{
	g_iCamera = pCamera->entindex();
}

// Called every frame, for players who join or respawn meanwhile
void CoopCameraShow( CBaseEntity *pCamera, BOOL fTakeControl )
{
	if ( g_iCamera != pCamera->entindex() )
		return;

	for ( CBasePlayer *pPlayer = UTIL_NextEventPlayer( NULL, NULL ); pPlayer; pPlayer = UTIL_NextEventPlayer( pPlayer, NULL ) )
	{
		int &iView = g_rgiCameraView[ pPlayer->entindex() ];
		if ( iView == pCamera->entindex() )
			continue;
		iView = pCamera->entindex();
		if ( fTakeControl )
			pPlayer->EnableControl( FALSE );
		SET_VIEW( pPlayer->edict(), pCamera->edict() );
	}
}

// As in single player, the end of any camera gives the view back
void CoopCameraEnd( void )
{
	g_iCamera = 0;
	for ( CBasePlayer *pPlayer = UTIL_NextEventPlayer( NULL, NULL ); pPlayer; pPlayer = UTIL_NextEventPlayer( pPlayer, NULL ) )
	{
		int &iView = g_rgiCameraView[ pPlayer->entindex() ];
		if ( !iView )
			continue;
		iView = 0;
		SET_VIEW( pPlayer->edict(), pPlayer->edict() );
		pPlayer->EnableControl( TRUE );
	}
}

// player_giveitems or player_weaponstrip acted on the living. The dead respawn with the same as a teammate, not with what
// they had before.
void CoopItemsChanged( void )
{
	CBasePlayer *pLiving = g_pGameRules->IsCoOp() ? UTIL_NextEventPlayer( NULL, NULL ) : NULL;
	for ( int i = 1; pLiving && i <= gpGlobals->maxClients; i++ )
	{
		CBasePlayer *pPlayer = (CBasePlayer *)UTIL_PlayerByIndex( i );
		if ( !IsConnectedPlayer( pPlayer ) || pPlayer->IsAlive() )
			continue;
		loadout_t *pLoadout = LoadoutForPlayer( g_DeathLoadouts, pPlayer );
		StoreLoadout( pLiving, pLoadout );
		pLoadout->fArriving = FALSE;
		for ( int j = pLoadout->iItems - 1; j >= 0; j-- )
		{
			if ( pLoadout->rgItems[j].fGift )
				RemoveFromLoadout( pLoadout, pLoadout->rgItems[j].szName );
		}
	}
}

// The player who caused the damage: the attacker, who fired or threw it, or who shot the barrel that exploded
CBaseEntity *UTIL_ResponsiblePlayer( entvars_t *pevAttacker )
{
	edict_t *pentAttacker = pevAttacker ? ENT( pevAttacker ) : NULL;
	for ( int i = 0; i < 4 && !FNullEnt( pentAttacker ); i++ )
	{
		CBaseEntity *pAttacker = CBaseEntity::Instance( pentAttacker );
		if ( !pAttacker )
			return NULL;
		if ( pAttacker->IsPlayer() )
			return pAttacker;
		if ( FClassnameIs( pAttacker->pev, "func_breakable" ) || FClassnameIs( pAttacker->pev, "func_pushable" ) )
			pentAttacker = pAttacker->pev->dmg_inflictor;
		else
			pentAttacker = pAttacker->pev->owner;
	}
	return NULL;
}

// coop_protect_friends: players cannot hurt those who are on their side, unless those have turned against the players.
// Monsters, traps and scripts still can.
BOOL CoopIsProtected( CBaseEntity *pVictim, entvars_t *pevAttacker )
{
	if ( !coop_protect_friends.value || !g_pGameRules || !g_pGameRules->IsCoOp() || !( pVictim->pev->flags & FL_MONSTER ) || !pVictim->IsAlive() )
		return FALSE;

	int iClass = pVictim->Classify();
	if ( ( iClass != CLASS_PLAYER_ALLY && iClass != CLASS_HUMAN_PASSIVE ) || FClassnameIs( pVictim->pev, "decore_nest" ) )
		return FALSE;

	CBaseMonster *pMonster = pVictim->MyMonsterPointer();
	if ( pMonster && pMonster->m_hEnemy != NULL && pMonster->m_hEnemy->IsPlayer() )
		return FALSE;
	return UTIL_ResponsiblePlayer( pevAttacker ) != NULL;
}

// Monsters withstand more when there are more players (coop_monster_health)
float CoopMonsterDamage( CBaseEntity *pMonster, entvars_t *pevAttacker, float flDamage )
{
	if ( !g_pGameRules || !g_pGameRules->IsCoOp() || !( pMonster->pev->flags & FL_MONSTER ) || !pevAttacker || !( pevAttacker->flags & FL_CLIENT ) )
		return flDamage;

	int iPlayers = 0;
	for ( int i = 1; i <= gpGlobals->maxClients; i++ )
		iPlayers += IsConnectedPlayer( UTIL_PlayerByIndex( i ) ) ? 1 : 0;
	return flDamage / ( 1 + max( 0, iPlayers - 1 ) * max( 0, coop_monster_health.value ) );
}

// The view of a dead player. An entity, because the client takes the view angles from one only if it is not a player.
class CCoopCamera : public CBaseEntity
{
public:
	void Spawn( void )
	{
		pev->movetype = MOVETYPE_NOCLIP;
		pev->solid = SOLID_NOT;
		pev->renderamt = 0;		// has a model, or it would not be sent, but is not drawn. As trigger_camera
		pev->rendermode = kRenderTransTexture;
	}
	virtual int ObjectCaps( void ) { return FCAP_DONT_SAVE; }
};
LINK_ENTITY_TO_CLASS( coop_camera, CCoopCamera );

static deadplayer_t *DeadInfo( CBasePlayer *pPlayer )
{
	int i = pPlayer->entindex() - 1;
	return ( i >= 0 && i < ARRAYSIZE( g_Dead ) ) ? &g_Dead[i] : NULL;
}

static BOOL HasRespawnsLeft( CBasePlayer *pPlayer )
{
	deadplayer_t *pDead = DeadInfo( pPlayer );
	if ( coop_respawn.value == 0 )
		return FALSE;
	return !pDead || coop_respawn_limit.value <= 0 || pDead->iRespawns < (int)coop_respawn_limit.value;
}

BOOL CCoopRules::FPlayerCanRespawn( CBasePlayer *pPlayer )
{
	deadplayer_t *pDead = DeadInfo( pPlayer );
	return HasRespawnsLeft( pPlayer ) && ( !pDead || gpGlobals->time >= pDead->flDeathTime + coop_respawn_delay.value );
}

static void StopWatching( CBasePlayer *pPlayer )
{
	deadplayer_t *pDead = DeadInfo( pPlayer );
	if ( !pDead )
		return;
	if ( pDead->hCamera != NULL )
	{
		// the engine must not keep a view entity that is gone
		SET_VIEW( pPlayer->edict(), pPlayer->edict() );
		UTIL_Remove( pDead->hCamera );
	}
	pDead->hCamera = NULL;
	pDead->hWatched = NULL;
}

static BOOL CanBeWatched( CBaseEntity *pEntity )
{
	return IsConnectedPlayer( pEntity ) && pEntity->IsAlive();
}

// Starts with, or goes on to, the next living player
static void WatchNext( CBasePlayer *pPlayer )
{
	deadplayer_t *pDead = DeadInfo( pPlayer );
	if ( !pDead )
		return;

	CBaseEntity *pOld = pDead->hWatched;
	CBaseEntity *pNext = NULL;
	int iFrom = pOld ? pOld->entindex() : pPlayer->entindex();
	for ( int i = 0; i < gpGlobals->maxClients && !pNext; i++ )
	{
		CBaseEntity *pOther = UTIL_PlayerByIndex( ( iFrom + i ) % gpGlobals->maxClients + 1 );
		if ( pOther != pPlayer && CanBeWatched( pOther ) )
			pNext = pOther;
	}
	if ( !pNext )
	{
		StopWatching( pPlayer );
		return;
	}
	if ( pNext == pOld )
		return;

	if ( pDead->hCamera == NULL )
	{
		CBaseEntity *pCamera = CBaseEntity::Create( "coop_camera", pNext->pev->origin, pNext->pev->v_angle );
		if ( !pCamera )
			return;
		SET_MODEL( pCamera->edict(), STRING( pNext->pev->model ) );
		SET_VIEW( pPlayer->edict(), pCamera->edict() );
		pDead->hCamera = pCamera;
	}
	pDead->hWatched = pNext;

	ALERT( at_console, "Co-op: player %d watches player %d\n", pPlayer->entindex(), pNext->entindex() );
	if ( !HasRespawnsLeft( pPlayer ) )
		ClientPrint( pPlayer->pev, HUD_PRINTCENTER, UTIL_VarArgs( "Watching %s\nYou return in the next level", STRING( pNext->pev->netname ) ) );
}

static void MoveCamera( deadplayer_t *pDead )
{
	CBaseEntity *pCamera = pDead->hCamera;
	CBaseEntity *pWatched = pDead->hWatched;
	if ( !pCamera || !pWatched )
		return;

	Vector vecEyes = pWatched->pev->origin + pWatched->pev->view_ofs;
	UTIL_MakeVectors( pWatched->pev->v_angle );
	TraceResult tr;
	UTIL_TraceLine( vecEyes, vecEyes - gpGlobals->v_forward * CAMERA_DISTANCE + gpGlobals->v_up * 12, ignore_monsters, pWatched->edict(), &tr );

	UTIL_SetOrigin( pCamera->pev, tr.vecEndPos + tr.vecPlaneNormal * 4 );
	pCamera->pev->angles = pWatched->pev->v_angle;
}

static void ShowRespawnCountdown( CBasePlayer *pPlayer, deadplayer_t *pDead )
{
	if ( coop_respawn_delay.value <= 0 || !HasRespawnsLeft( pPlayer ) )
		return;

	int iSeconds = max( 0, (int)ceil( pDead->flDeathTime + coop_respawn_delay.value - gpGlobals->time ) );
	if ( iSeconds == pDead->iCountdown )
		return;
	pDead->iCountdown = iSeconds;
	ClientPrint( pPlayer->pev, HUD_PRINTCENTER, iSeconds ? UTIL_VarArgs( "Respawn in %d", iSeconds ) : "Press fire to respawn" );
}

// Someone from the last map is not here yet, whose items belong in the checkpoint. The world does not wait for them on the
// train maps, and not for ever on the others.
static BOOL IsAnyoneLoading( void )
{
	if ( !g_flFirstThink )
		g_flFirstThink = gpGlobals->time;
	if ( gpGlobals->time > g_flFirstThink + CHECKPOINT_MAX_WAIT )
		return FALSE;

	for ( int i = 1; i <= gpGlobals->maxClients && i <= ARRAYSIZE( g_EntryLoadouts ); i++ )
	{
		if ( g_EntryLoadouts[i - 1].fValid && !IsConnectedPlayer( UTIL_PlayerByIndex( i ) ) )
			return TRUE;
	}
	return FALSE;
}

// Every server frame
void CCoopRules::Think( void )
{
	CHalfLifeRules::Think();

	int iPlayers = 0, iOut = 0;
	for ( int i = 1; i <= gpGlobals->maxClients; i++ )
	{
		CBasePlayer *pPlayer = (CBasePlayer *)UTIL_PlayerByIndex( i );
		if ( !IsConnectedPlayer( pPlayer ) )
			continue;

		iPlayers++;
		if ( pPlayer->IsAlive() )
			continue;
		if ( !HasRespawnsLeft( pPlayer ) )
			iOut++;

		deadplayer_t *pDead = DeadInfo( pPlayer );
		if ( !pDead )
			continue;

		ShowRespawnCountdown( pPlayer, pDead );
		if ( pDead->hCamera != NULL )
		{
			if ( !CanBeWatched( pDead->hWatched ) )
				WatchNext( pPlayer );
		}
		else if ( !FPlayerCanRespawn( pPlayer ) && gpGlobals->time >= pDead->flDeathTime + DEATH_VIEW_TIME )
		{
			WatchNext( pPlayer );
		}
		MoveCamera( pDead );
	}

	// The engine runs one frame before the players are back, and then waits for them
	if ( g_fSaveCheckpoint && iPlayers && !IsAnyoneLoading() )
	{
		g_fSaveCheckpoint = FALSE;
		WriteCheckpoint();
	}

	// Nobody left who could finish the level: as after a mission failure
	if ( !iPlayers || iOut < iPlayers )
	{
		g_flTeamRestart = 0;
	}
	else if ( !g_flTeamRestart )
	{
		g_flTeamRestart = gpGlobals->time + TEAM_RESTART_TIME;
		UTIL_ClientPrintAll( HUD_PRINTCENTER, "Everyone is dead\nThe level restarts" );
	}
	else if ( gpGlobals->time >= g_flTeamRestart )
	{
		g_flTeamRestart = gpGlobals->time + 60;	// once: the engine changes the map after this frame
		ALERT( at_console, "Co-op: everyone is dead\n" );
		CoopRestartLevel();
	}
}

// Every client command, dead or alive
void CCoopRules::PlayerThink( CBasePlayer *pPlayer )
{
	deadplayer_t *pDead = DeadInfo( pPlayer );
	if ( pDead && pDead->fStayDead )
	{
		pPlayer->pev->health = 0;
		pPlayer->Killed( pPlayer->pev, GIB_NEVER );
		pDead->fStayDead = FALSE;	// after Killed, see PlayerKilled
	}
	if ( pDead && pDead->hCamera != NULL && ( pPlayer->m_afButtonPressed & IN_ATTACK ) && !FPlayerCanRespawn( pPlayer ) )
		WatchNext( pPlayer );
}

// The team leaves for pszNextMap. A player who is still connecting keeps the previous loadout.
void CoopSaveLoadouts( const char *pszNextMap )
{
	if ( !g_pGameRules->IsCoOp() )
		return;

	strncpy( g_szLoadoutMap, pszNextMap, sizeof( g_szLoadoutMap ) - 1 );

	for ( int i = 1; i <= gpGlobals->maxClients; i++ )
	{
		CBasePlayer *pPlayer = (CBasePlayer *)UTIL_PlayerByIndex( i );
		if ( !IsConnectedPlayer( pPlayer ) )
			continue;

		loadout_t *pLoadout = LoadoutForPlayer( g_EntryLoadouts, pPlayer );
		if ( !pLoadout )
			continue;

		if ( pPlayer->IsAlive() )
		{
			StoreLoadout( pPlayer, pLoadout );
		}
		else
		{
			loadout_t *pDeath = LoadoutForPlayer( g_DeathLoadouts, pPlayer );
			if ( !pDeath->fValid )
				continue;
			*pLoadout = *pDeath;	// arrives with full health
		}
		ALERT( at_console, "Co-op: player %d leaves for %s with %d items, health %d, armor %d\n", i, pszNextMap,
			pLoadout->iItems, (int)pLoadout->flHealth, (int)pLoadout->flArmor );
	}

	for ( int j = 0; j < ARRAYSIZE( g_Absent ); j++ )
	{
		if ( g_Absent[j].fUsed && g_Absent[j].current.fValid )
			g_Absent[j].entry = g_Absent[j].current;
	}
}

// Created once per map, before any player spawns
CCoopRules::CCoopRules( void )
{
	// The host went to another map from the console: a new start. The same map again is a mission failure.
	if ( stricmp( g_szLoadoutMap, STRING( gpGlobals->mapname ) ) )
	{
		memset( g_EntryLoadouts, 0, sizeof( g_EntryLoadouts ) );
		memset( g_Absent, 0, sizeof( g_Absent ) );
		g_szLoadoutMap[0] = 0;
		g_szCheckpointMap[0] = 0;
		g_fNewCampaign = TRUE;
		g_fSaveCheckpoint = FALSE;	// not yet: trying out a map should not cost the last campaign
	}
	else
	{
		g_fSaveCheckpoint = !g_fContinued && stricmp( g_szCheckpointMap, STRING( gpGlobals->mapname ) );
	}
	if ( stricmp( g_Arrival.szMap, STRING( gpGlobals->mapname ) ) )
		g_Arrival.fValid = FALSE;
	g_fContinued = FALSE;

	for ( int j = 0; j < ARRAYSIZE( g_Absent ); j++ )
	{
		memset( &g_Absent[j].current, 0, sizeof( loadout_t ) );
		g_Absent[j].fDead = FALSE;
		g_Absent[j].iRespawns = 0;
	}
	memset( g_rgiCameraView, 0, sizeof( g_rgiCameraView ) );
	memset( g_DeathLoadouts, 0, sizeof( g_DeathLoadouts ) );
	for ( int i = 0; i < ARRAYSIZE( g_Dead ); i++ )
		g_Dead[i] = deadplayer_t();
	g_flTeamRestart = 0;
	g_flFirstThink = 0;
	g_iCamera = 0;
	LagCompReset();
}

BOOL CCoopRules::IsCoOp( void )
{
	return TRUE;
}

void CCoopRules::UpdateGameMode( CBasePlayer *pPlayer )
{
	MESSAGE_BEGIN( MSG_ONE, gmsgGameMode, NULL, pPlayer->edict() );
		WRITE_BYTE( GAMEMODE_COOP );
	MESSAGE_END();
}

static void SendScore( CBasePlayer *pPlayer, CBasePlayer *pReceiver )
{
	if ( pReceiver )
		MESSAGE_BEGIN( MSG_ONE, gmsgScoreInfo, NULL, pReceiver->edict() );
	else
		MESSAGE_BEGIN( MSG_ALL, gmsgScoreInfo );
		WRITE_BYTE( pPlayer->entindex() );
		WRITE_SHORT( pPlayer->pev->frags );
		WRITE_SHORT( pPlayer->m_iDeaths );
	MESSAGE_END();
}

void CCoopRules::InitHUD( CBasePlayer *pl )
{
	UTIL_ClientPrintAll( HUD_PRINTNOTIFY, UTIL_VarArgs( "%s has joined the game\n",
		( pl->pev->netname && STRING(pl->pev->netname)[0] != 0 ) ? STRING(pl->pev->netname) : "unconnected" ) );
	UTIL_LogPrintf( "\"%s<%i>\" has entered the game\n", STRING( pl->pev->netname ), GETPLAYERUSERID( pl->edict() ) );

	UpdateGameMode( pl );

	// see cmake/build_id.cmake
	const char *pszBuild = g_engfuncs.pfnInfoKeyValue( g_engfuncs.pfnGetInfoKeyBuffer( pl->edict() ), "gunman_build" );
	if ( strcmp( pszBuild, GUNMAN_BUILD_ID ) )
	{
		ALERT( at_console, "Co-op: player %d has build %s, the server has %s\n", pl->entindex(), pszBuild[0] ? pszBuild : "unknown", GUNMAN_BUILD_ID );
		UTIL_ClientPrintAll( HUD_PRINTTALK, UTIL_VarArgs( "%s has a different version of the game than the server.\nCopy the host's game folder, or things will go wrong.\n",
			STRING( pl->pev->netname ) ) );
	}

	SendScore( pl, NULL );
	for ( int i = 1; i <= gpGlobals->maxClients; i++ )
	{
		CBaseEntity *pOther = UTIL_PlayerByIndex( i );
		if ( IsConnectedPlayer( pOther ) && pOther != pl )
			SendScore( (CBasePlayer *)pOther, pl );
	}
}

void CCoopRules::ClientDisconnected( edict_t *pClient )
{
	CBasePlayer *pPlayer = pClient ? (CBasePlayer *)CBaseEntity::Instance( pClient ) : NULL;
	if ( !pPlayer )
		return;

	UTIL_LogPrintf( "\"%s<%i>\" disconnected\n", STRING( pPlayer->pev->netname ), GETPLAYERUSERID( pPlayer->edict() ) );

	loadout_t *pLoadout = LoadoutForPlayer( g_EntryLoadouts, pPlayer );
	if ( pLoadout && ( pPlayer->pev->flags & FL_CLIENT ) )
	{
		// for a return
		deadplayer_t *pDead = DeadInfo( pPlayer );
		absent_t *pAbsent = FreeAbsent();
		SetIdentity( pAbsent, pPlayer );
		pAbsent->entry = *pLoadout;
		pAbsent->fDead = !pPlayer->IsAlive() || pDead->fStayDead;
		pAbsent->flDeathTime = pDead->flDeathTime;
		pAbsent->iRespawns = pDead->iRespawns;
		if ( pAbsent->fDead )
			pAbsent->current = *LoadoutForPlayer( g_DeathLoadouts, pPlayer );
		else
			StoreLoadout( pPlayer, &pAbsent->current );
		ALERT( at_console, "Co-op: keeping %d items for %s\n", pAbsent->current.iItems, pAbsent->szName );
	}
	pPlayer->RemoveAllItems( FALSE );

	// the next player in this slot starts afresh
	if ( pLoadout )
	{
		g_rgiCameraView[ pPlayer->entindex() ] = 0;
		memset( pLoadout, 0, sizeof( *pLoadout ) );
		memset( LoadoutForPlayer( g_DeathLoadouts, pPlayer ), 0, sizeof( loadout_t ) );
		StopWatching( pPlayer );
		*DeadInfo( pPlayer ) = deadplayer_t();
	}

	// The entity stays behind. Without this, monsters go on fighting it.
	pPlayer->pev->health = 0;
	pPlayer->pev->deadflag = DEAD_DEAD;
	pPlayer->pev->effects |= EF_NODRAW;
	pPlayer->pev->flags &= ~FL_CLIENT;
}

// No friendly fire. Players can still hurt themselves, and map explosives hurt everyone.
BOOL CCoopRules::FPlayerCanTakeDamage( CBasePlayer *pPlayer, CBaseEntity *pAttacker )
{
	// some projectiles name themselves as the attacker
	if ( pAttacker && !pAttacker->IsPlayer() && pAttacker->pev->owner )
	{
		CBaseEntity *pOwner = CBaseEntity::Instance( pAttacker->pev->owner );
		if ( pOwner && pOwner->IsPlayer() )
			pAttacker = pOwner;
	}

	return !pAttacker || pAttacker == pPlayer || !pAttacker->IsPlayer();
}

BOOL CCoopRules::ShouldAutoAim( CBasePlayer *pPlayer, edict_t *target )
{
	return !( target->v.flags & FL_CLIENT );
}

int CCoopRules::PlayerRelationship( CBaseEntity *pPlayer, CBaseEntity *pTarget )
{
	if ( !pPlayer || !pTarget || !pTarget->IsPlayer() )
		return GR_NOTTEAMMATE;
	return GR_TEAMMATE;
}

void CCoopRules::PlayerSpawn( CBasePlayer *pPlayer )
{
	StopWatching( pPlayer );
	g_SpawnExits[ pPlayer->entindex() ].flSpawnTime = gpGlobals->time;
	g_SpawnExits[ pPlayer->entindex() ].hExit = NULL;
	g_rgiCameraView[ pPlayer->entindex() ] = 0;
	if ( pPlayer->pev->flags & FL_DUCKING )
		pPlayer->pev->view_ofs = VEC_DUCK_VIEW;	// see PlaceAtArrival

	loadout_t *pLoadout = LoadoutForPlayer( g_DeathLoadouts, pPlayer );
	loadout_t *pEntry = LoadoutForPlayer( g_EntryLoadouts, pPlayer );
	absent_t *pAbsent = ( pLoadout && !pLoadout->fValid && !pEntry->fValid ) ? FindAbsent( pPlayer ) : NULL;
	if ( pAbsent )
	{
		deadplayer_t *pDead = DeadInfo( pPlayer );
		*pEntry = pAbsent->entry;
		*pLoadout = pAbsent->current;
		pDead->iRespawns = pAbsent->iRespawns;
		pDead->flDeathTime = pAbsent->flDeathTime;
		pDead->iCountdown = -1;
		pDead->fStayDead = pAbsent->fDead;
		pAbsent->fUsed = FALSE;
		ALERT( at_console, "Co-op: player %d is back as %s%s\n", pPlayer->entindex(), pAbsent->szName, pDead->fStayDead ? ", dead" : "" );
		if ( pDead->fStayDead )
		{
			pPlayer->pev->weapons |= (1<<WEAPON_SUIT);
			return;
		}
		if ( !pLoadout->fValid )
			pLoadout = pEntry;
	}
	else if ( pLoadout && pLoadout->fValid )
		DeadInfo( pPlayer )->iRespawns++;
	else if ( pLoadout )
		pLoadout = LoadoutForPlayer( g_EntryLoadouts, pPlayer );

	if ( pLoadout && pLoadout->fValid )
	{
		// As in single player, game_player_equip does nothing for a player who comes from another map
		pPlayer->pev->weapons |= (1<<WEAPON_SUIT);
		GiveLoadout( pPlayer, pLoadout );
		ALERT( at_console, "Co-op: player %d spawns with %d items, health %d, armor %d\n", pPlayer->entindex(),
			pLoadout->iItems, (int)pPlayer->pev->health, (int)pPlayer->pev->armorvalue );
		return;
	}

	CHalfLifeRules::PlayerSpawn( pPlayer );

	// The campaign expects weapons from earlier maps, which a new player does not have.
	if ( !UTIL_FindEntityByClassname( NULL, "game_player_equip" ) )
		GiveStartWeapons( pPlayer );
}

void CCoopRules::PlayerKilled( CBasePlayer *pVictim, entvars_t *pKiller, entvars_t *pInflictor )
{
	if ( DeadInfo( pVictim ) && DeadInfo( pVictim )->fStayDead )
		return;	// has died before

	// killed during a cutscene: a frozen player could not ask for the respawn
	if ( g_rgiCameraView[ pVictim->entindex() ] )
	{
		g_rgiCameraView[ pVictim->entindex() ] = 0;
		SET_VIEW( pVictim->edict(), pVictim->edict() );
		pVictim->EnableControl( TRUE );
	}

	pVictim->m_iDeaths += 1;
	SendScore( pVictim, NULL );

	// "kill" gets here for a dead player too, whose weapons are gone already
	loadout_t *pLoadout = LoadoutForPlayer( g_DeathLoadouts, pVictim );
	if ( pLoadout && pVictim->pev->deadflag == DEAD_NO )
	{
		StoreLoadout( pVictim, pLoadout );
		pLoadout->fArriving = FALSE;	// full health next time
		if ( coop_drop_weapon.value )
			DropWeapon( pVictim, pLoadout );

		deadplayer_t *pDead = DeadInfo( pVictim );
		pDead->flDeathTime = gpGlobals->time;
		pDead->iCountdown = -1;
		if ( !HasRespawnsLeft( pVictim ) )
			ClientPrint( pVictim->pev, HUD_PRINTCENTER, "You return in the next level" );
		else if ( coop_respawn_limit.value > 0 )
			ClientPrint( pVictim->pev, HUD_PRINTNOTIFY, UTIL_VarArgs( "Respawns left: %d\n", (int)coop_respawn_limit.value - pDead->iRespawns ) );
	}
}
