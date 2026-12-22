//=========================================================
// coop_lagcomp.cpp - lag compensation for monsters
//
// A player sees monsters where they were: one round trip and the client's interpolation time ago. While a player's
// weapon code runs, monsters are put back to that moment, so that a shot hits what was under the crosshair.
// The engine has the same for players only. Rockets and the like fly in the present, as everything else does.
//=========================================================

#include	"extdll.h"
#include	"util.h"
#include	"cbase.h"
#include	"player.h"
#include	"weapons.h"
#include	"gamerules.h"
#include	"game.h"

#define LAGCOMP_SAMPLES		48
#define LAGCOMP_INTERVAL	0.015	// between samples: 0.7 seconds in all
#define LAGCOMP_MAX_TIME	0.5
#define LAGCOMP_TELEPORT	64		// further than this between two samples: not a movement
#define LAGCOMP_MONSTERS	256

typedef struct
{
	float	flTime;
	Vector	vecOrigin;
	Vector	vecAngles;
	int		iSequence;
	float	flFrame;
} sample_t;

typedef struct
{
	EHANDLE		hMonster;
	int			iCount;			// samples ever taken; the last is at ( iCount - 1 ) % LAGCOMP_SAMPLES
	sample_t	rgSamples[LAGCOMP_SAMPLES];
	BOOL		fMoved;			// put back for a shot
	sample_t	now, then;
} track_t;

static track_t g_Tracks[LAGCOMP_MONSTERS];
static float g_flLastRecord;
static float g_flLerp[33];

void LagCompReset( void )
{
	for ( int i = 0; i < LAGCOMP_MONSTERS; i++ )
	{
		g_Tracks[i].hMonster = NULL;
		g_Tracks[i].iCount = 0;
		g_Tracks[i].fMoved = FALSE;
	}
	g_flLastRecord = 0;
}

static BOOL IsLagCompOn( void )
{
	return g_pGameRules && g_pGameRules->IsCoOp() && coop_unlag.value != 0;
}

static BOOL IsTarget( CBaseEntity *pEntity )
{
	return pEntity && ( pEntity->pev->flags & FL_MONSTER ) && !pEntity->IsPlayer() && pEntity->pev->takedamage != DAMAGE_NO
		&& pEntity->pev->deadflag == DEAD_NO;
}

static void TakeSample( CBaseEntity *pEntity, sample_t *pSample )
{
	pSample->flTime = gpGlobals->time;
	pSample->vecOrigin = pEntity->pev->origin;
	pSample->vecAngles = pEntity->pev->angles;
	pSample->iSequence = pEntity->pev->sequence;
	pSample->flFrame = pEntity->pev->frame;
}

// Every server frame
void LagCompRecord( void )
{
	if ( !IsLagCompOn() || gpGlobals->time < g_flLastRecord + LAGCOMP_INTERVAL )
		return;
	g_flLastRecord = gpGlobals->time;

	static short rgiTrack[4096];	// entity index to track + 1
	int i, iFree = 0;
	memset( rgiTrack, 0, sizeof( rgiTrack ) );
	for ( i = 0; i < LAGCOMP_MONSTERS; i++ )
	{
		CBaseEntity *pMonster = g_Tracks[i].hMonster;
		if ( IsTarget( pMonster ) && pMonster->entindex() < ARRAYSIZE( rgiTrack ) )
			rgiTrack[ pMonster->entindex() ] = i + 1;
		else
			g_Tracks[i].hMonster = NULL;
	}

	edict_t *pEdict = INDEXENT( gpGlobals->maxClients + 1 );
	for ( i = gpGlobals->maxClients + 1; pEdict && i < gpGlobals->maxEntities && i < ARRAYSIZE( rgiTrack ); i++, pEdict++ )
	{
		if ( pEdict->free || !( pEdict->v.flags & FL_MONSTER ) )
			continue;
		CBaseEntity *pMonster = CBaseEntity::Instance( pEdict );
		if ( !IsTarget( pMonster ) )
			continue;

		if ( !rgiTrack[i] )
		{
			while ( iFree < LAGCOMP_MONSTERS && g_Tracks[iFree].hMonster != NULL )
				iFree++;
			if ( iFree == LAGCOMP_MONSTERS )
				continue;
			g_Tracks[iFree].hMonster = pMonster;
			g_Tracks[iFree].iCount = 0;
			g_Tracks[iFree].fMoved = FALSE;
			rgiTrack[i] = iFree + 1;
		}

		track_t *pTrack = &g_Tracks[ rgiTrack[i] - 1 ];
		TakeSample( pMonster, &pTrack->rgSamples[ pTrack->iCount++ % LAGCOMP_SAMPLES ] );
	}
}

void LagCompSetLerp( CBasePlayer *pPlayer, int iMsec )
{
	int i = pPlayer->entindex();
	if ( i > 0 && i < ARRAYSIZE( g_flLerp ) )
		g_flLerp[i] = min( max( iMsec, 0 ), 100 ) * 0.001;
}

// Where the monster was at flTime. FALSE if that is not known.
static BOOL FindSample( track_t *pTrack, float flTime, sample_t *pResult )
{
	sample_t *pLater = NULL;
	for ( int i = pTrack->iCount - 1; i >= 0 && i > pTrack->iCount - LAGCOMP_SAMPLES; i-- )
	{
		sample_t *pSample = &pTrack->rgSamples[ i % LAGCOMP_SAMPLES ];
		if ( pLater && ( pLater->vecOrigin - pSample->vecOrigin ).Length() > LAGCOMP_TELEPORT )
			return FALSE;

		if ( pSample->flTime <= flTime )
		{
			*pResult = *pSample;
			if ( pLater )
			{
				float fl = ( flTime - pSample->flTime ) / ( pLater->flTime - pSample->flTime );
				pResult->vecOrigin = pSample->vecOrigin + ( pLater->vecOrigin - pSample->vecOrigin ) * fl;
			}
			return TRUE;
		}
		pLater = pSample;
	}
	return FALSE;
}

void LagCompBegin( CBasePlayer *pPlayer )
{
	if ( !IsLagCompOn() || !( ( pPlayer->pev->button | pPlayer->m_afButtonReleased ) & ( IN_ATTACK | IN_ATTACK2 ) ) )
		return;

	int iPing = 0, iLoss = 0;
	PLAYER_CNX_STATS( pPlayer->edict(), &iPing, &iLoss );
	float flBack = min( iPing * 0.001 + g_flLerp[ pPlayer->entindex() ], LAGCOMP_MAX_TIME );
	if ( flBack < LAGCOMP_INTERVAL )
		return;

	for ( int i = 0; i < LAGCOMP_MONSTERS; i++ )
	{
		track_t *pTrack = &g_Tracks[i];
		CBaseEntity *pMonster = pTrack->hMonster;
		if ( !IsTarget( pMonster ) || !FindSample( pTrack, gpGlobals->time - flBack, &pTrack->then ) )
			continue;

		TakeSample( pMonster, &pTrack->now );
		pMonster->pev->angles = pTrack->then.vecAngles;
		pMonster->pev->sequence = pTrack->then.iSequence;
		pMonster->pev->frame = pTrack->then.flFrame;
		UTIL_SetOrigin( pMonster->pev, pTrack->then.vecOrigin );
		pTrack->fMoved = TRUE;
	}
}

void LagCompEnd( void )
{
	for ( int i = 0; i < LAGCOMP_MONSTERS; i++ )
	{
		track_t *pTrack = &g_Tracks[i];
		if ( !pTrack->fMoved )
			continue;
		pTrack->fMoved = FALSE;

		CBaseEntity *pMonster = pTrack->hMonster;
		if ( !pMonster || ( pMonster->pev->flags & FL_KILLME ) )
			continue;

		// The shot may have changed any of these: keep what it did
		if ( pMonster->pev->angles == pTrack->then.vecAngles )
			pMonster->pev->angles = pTrack->now.vecAngles;
		if ( pMonster->pev->sequence == pTrack->then.iSequence && pMonster->pev->frame == pTrack->then.flFrame )
		{
			pMonster->pev->sequence = pTrack->now.iSequence;
			pMonster->pev->frame = pTrack->now.flFrame;
		}
		UTIL_SetOrigin( pMonster->pev, pMonster->pev->origin + ( pTrack->now.vecOrigin - pTrack->then.vecOrigin ) );
	}
}
