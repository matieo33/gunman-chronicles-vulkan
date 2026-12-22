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

extern int gmsgGameMode;
extern int gmsgScoreInfo;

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
// The engine starts every map afresh when there is more than one slot, so the DLL, which stays loaded, keeps them.
// The entry loadout is taken when the team leaves a map. It is given back on arrival, and again, with full health, when
// the new map restarts after a mission failure: its items are back then too.
// The death loadout is taken when a player dies. The player respawns with it, or takes it to the next map.
//=========================================================
#define MAX_LOADOUT_SETTINGS	6

typedef struct
{
	char	szName[32];
	int		iClip;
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
// new user id. ClientDisconnected runs only for players who really leave.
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
// Dropping a weapon on death (coop_drop_weapon)
//=========================================================
#define SF_COOP_DROPPED		( 1 << 29 )

typedef struct
{
	int		iId;
	const char	*pszAmmo;
	const char	*rgpszCustomization[4];
} droppable_t;

// Not the fists and the Gauss pistol: everyone always has those.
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
	pNew->pev->spawnflags |= SF_NORESPAWN | SF_COOP_DROPPED;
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
	if ( ( pWeapon->pev->spawnflags & SF_COOP_DROPPED ) && pPlayer->HasPlayerItem( pWeapon ) )
		return FALSE;
	return CHalfLifeRules::CanHavePlayerItem( pPlayer, pWeapon );
}

void CCoopRules::PlayerGotWeapon( CBasePlayer *pPlayer, CBasePlayerItem *pWeapon )
{
	CHalfLifeRules::PlayerGotWeapon( pPlayer, pWeapon );
	if ( !( pWeapon->pev->spawnflags & SF_COOP_DROPPED ) )
		return;

	pWeapon->pev->spawnflags &= ~SF_COOP_DROPPED;
	ALERT( at_console, "Co-op: player %d picks up a dropped %s\n", pPlayer->entindex(), STRING( pWeapon->pev->classname ) );

	// the coolers are an item of their own, which the minigun does not bring along
	if ( pWeapon->m_iId == WEAPON_MINIGUN && pWeapon->pev->body && !pPlayer->HasNamedPlayerItem( "cust_2MinigunCooled" ) )
		pPlayer->GiveNamedItem( "cust_2MinigunCooled" );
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
	int		iCountdown;		// the number on the screen
	EHANDLE	hCamera;		// set while watching
	EHANDLE	hWatched;
} deadplayer_t;

static deadplayer_t g_Dead[32];		// by player slot, only for the current map
static float g_flTeamRestart;		// 0: somebody is alive or will be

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
		ALERT( at_console, "Co-op: everyone is dead, restarting %s\n", STRING( gpGlobals->mapname ) );
		CHANGE_LEVEL( (char *)STRING( gpGlobals->mapname ), NULL );
	}
}

// Every client command, dead or alive
void CCoopRules::PlayerThink( CBasePlayer *pPlayer )
{
	deadplayer_t *pDead = DeadInfo( pPlayer );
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
}

// Created once per map, before any player spawns
CCoopRules::CCoopRules( void )
{
	// The host went to another map from the console: a new start. The same map again is a mission failure.
	if ( stricmp( g_szLoadoutMap, STRING( gpGlobals->mapname ) ) )
	{
		memset( g_EntryLoadouts, 0, sizeof( g_EntryLoadouts ) );
		g_szLoadoutMap[0] = 0;
	}
	memset( g_DeathLoadouts, 0, sizeof( g_DeathLoadouts ) );
	for ( int i = 0; i < ARRAYSIZE( g_Dead ); i++ )
		g_Dead[i] = deadplayer_t();
	g_flTeamRestart = 0;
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
	pPlayer->RemoveAllItems( FALSE );

	// the next player in this slot starts afresh
	loadout_t *pLoadout = LoadoutForPlayer( g_EntryLoadouts, pPlayer );
	if ( pLoadout )
	{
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

	loadout_t *pLoadout = LoadoutForPlayer( g_DeathLoadouts, pPlayer );
	if ( pLoadout && pLoadout->fValid )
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
	{
		pPlayer->GiveNamedItem( "weapon_fists" );
		pPlayer->GiveNamedItem( "weapon_gausspistol" );
		pPlayer->SelectItem( "weapon_gausspistol" );
	}
}

void CCoopRules::PlayerKilled( CBasePlayer *pVictim, entvars_t *pKiller, entvars_t *pInflictor )
{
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
