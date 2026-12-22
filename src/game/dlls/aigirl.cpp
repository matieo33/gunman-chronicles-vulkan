/***
*
*	Copyright (c) 1999, Valve LLC. All rights reserved.
*
*	This product contains software technology licensed from Id
*	Software, Inc. ("Id Technology").  Id Technology (c) 1996 Id Software, Inc.
*	All Rights Reserved.
*
*   Use, distribution, and modification of this source code and/or resulting
*   object code is restricted to non-commercial enhancements to products from
*   Valve LLC.  All other use, distribution, or modification is prohibited
*   without written permission from Valve LLC.
*
****/
//=========================================================
// monster_aigirl: the AI's hologram. Written from the
// G-Man: she stands, turns her head to whoever she talks
// to, and only glows when she is hurt.
//=========================================================

#include "extdll.h"
#include "util.h"
#include "cbase.h"
#include	"gamerules.h"
#include "monsters.h"
#include "schedule.h"
#include "weapons.h"

class CAIGirl : public CBaseMonster
{
public:
	void Spawn( void );
	void Precache( void );
	void SetYawSpeed( void );
	int  Classify ( void );
	void HandleAnimEvent( MonsterEvent_t *pEvent );
	int ISoundMask ( void );

	int	Save( CSave &save );
	int Restore( CRestore &restore );
	static TYPEDESCRIPTION m_SaveData[];

	void StartTask( Task_t *pTask );
	void RunTask( Task_t *pTask );
	void RunAI( void );
	int  TakeDamage( entvars_t* pevInflictor, entvars_t* pevAttacker, float flDamage, int bitsDamageType );
	void TraceAttack( entvars_t *pevAttacker, float flDamage, Vector vecDir, TraceResult *ptr, int bitsDamageType);

	void PlayScriptedSentence( const char *pszSentence, float duration, float volume, float attenuation, BOOL bConcurrent, CBaseEntity *pListener );

	int IgnoreConditions( void );
	Schedule_t *GetSchedule( void );

	EHANDLE m_hPlayer;
	EHANDLE m_hTalkTarget;
	float m_flTalkTime;
	int m_iShellTime;	// frames left of the glow shell a hit gives her
};
LINK_ENTITY_TO_CLASS( monster_aigirl, CAIGirl );


TYPEDESCRIPTION	CAIGirl::m_SaveData[] = 
{
	DEFINE_FIELD( CAIGirl, m_hTalkTarget, FIELD_EHANDLE ),
	DEFINE_FIELD( CAIGirl, m_flTalkTime, FIELD_TIME ),
	DEFINE_FIELD( CAIGirl, m_iShellTime, FIELD_INTEGER ),
};
IMPLEMENT_SAVERESTORE( CAIGirl, CBaseMonster );


//=========================================================
// Classify - indicates this monster's place in the 
// relationship table.
//=========================================================
int	CAIGirl :: Classify ( void )
{
	return	CLASS_NONE;
}

//=========================================================
// SetYawSpeed - allows each sequence to have a different
// turn rate associated with it.
//=========================================================
void CAIGirl :: SetYawSpeed ( void )
{
	int ys;

	switch ( m_Activity )
	{
	case ACT_IDLE:
	default:
		ys = 90;
	}

	pev->yaw_speed = ys;
}

//=========================================================
// HandleAnimEvent - catches the monster-specific messages
// that occur when tagged animation frames are played.
//=========================================================
void CAIGirl :: HandleAnimEvent( MonsterEvent_t *pEvent )
{
	switch( pEvent->event )
	{
	case 0:
	default:
		CBaseMonster::HandleAnimEvent( pEvent );
		break;
	}
}

//=========================================================
// ISoundMask - generic monster can't hear.
//=========================================================
int CAIGirl :: ISoundMask ( void )
{
	return	NULL;
}

//=========================================================
// Spawn
//=========================================================
void CAIGirl :: Spawn()
{
	Precache();

	SET_MODEL( ENT(pev), "models/aigirl.mdl" );
	UTIL_SetSize(pev, VEC_HUMAN_HULL_MIN, VEC_HUMAN_HULL_MAX);

	pev->solid			= SOLID_SLIDEBOX;
	pev->movetype		= MOVETYPE_STEP;
	m_bloodColor		= DONT_BLEED;
	pev->health			= 100;
	m_MonsterState		= MONSTERSTATE_NONE;
	m_iShellTime		= 0;
	m_flFieldOfView		= 0.5;// indicates the width of this monster's forward view cone ( as a dotproduct result )

	MonsterInit();
}

//=========================================================
// Precache - precaches all resources this monster needs
//=========================================================
void CAIGirl :: Precache()
{
	PRECACHE_MODEL( "models/aigirl.mdl" );
}	


//=========================================================
// AI Schedules Specific to this monster
//=========================================================


void CAIGirl :: StartTask( Task_t *pTask )
{
	switch( pTask->iTask )
	{
	case TASK_WAIT:
		if (m_hPlayer == NULL)
		{
			m_hPlayer = UTIL_NearestPlayer( pev->origin );
		}
		break;
	}
	CBaseMonster::StartTask( pTask );
}

void CAIGirl :: RunTask( Task_t *pTask )
{
	switch( pTask->iTask )
	{
	case TASK_WAIT:
		// look at who I'm talking to
		if (m_flTalkTime > gpGlobals->time && m_hTalkTarget != NULL)
		{
			float yaw = VecToYaw(m_hTalkTarget->pev->origin - pev->origin) - pev->angles.y;

			if (yaw > 180) yaw -= 360;
			if (yaw < -180) yaw += 360;

			// turn towards vector
			SetBoneController( 0, yaw );
		}
		// look at player, but only if playing a "safe" idle animation
		else if (m_hPlayer != NULL && pev->sequence == 0)
		{
			float yaw = VecToYaw(m_hPlayer->pev->origin - pev->origin) - pev->angles.y;

			if (yaw > 180) yaw -= 360;
			if (yaw < -180) yaw += 360;

			// turn towards vector
			SetBoneController( 0, yaw );
		}
		else 
		{
			SetBoneController( 0, 0 );
		}
		CBaseMonster::RunTask( pTask );
		break;
	default:
		SetBoneController( 0, 0 );
		CBaseMonster::RunTask( pTask );
		break;
	}
}


//=========================================================
// RunAI - fade the glow shell out
//=========================================================
void CAIGirl :: RunAI( void )
{
	CBaseMonster::RunAI();

	if ( m_iShellTime == 0 )
	{
		pev->renderfx = kRenderFxNone;
		m_iShellTime = 0;
	}
	else
	{
		m_iShellTime--;
		pev->renderfx = kRenderFxGlowShell;
		pev->renderamt = (float)m_iShellTime * (float)m_iShellTime * 0.075;
		pev->rendercolor.x = 150;
		pev->rendercolor.y = 0;
		pev->rendercolor.z = 255;
	}
}


//=========================================================
// Override all damage: a hit only lights the glow shell
//=========================================================
int CAIGirl :: TakeDamage( entvars_t* pevInflictor, entvars_t* pevAttacker, float flDamage, int bitsDamageType )
{
	pev->renderfx = kRenderFxGlowShell;
	pev->renderamt = 16;
	pev->rendercolor.x = 150;
	pev->rendercolor.y = 0;
	pev->rendercolor.z = 255;
	m_iShellTime = 20;
	return TRUE;
}


void CAIGirl::TraceAttack( entvars_t *pevAttacker, float flDamage, Vector vecDir, TraceResult *ptr, int bitsDamageType)
{
	AddMultiDamage( pevAttacker, this, flDamage, bitsDamageType );
}


void CAIGirl::PlayScriptedSentence( const char *pszSentence, float duration, float volume, float attenuation, BOOL bConcurrent, CBaseEntity *pListener )
{
	CBaseMonster::PlayScriptedSentence( pszSentence, duration, volume, attenuation, bConcurrent, pListener );

	m_flTalkTime = gpGlobals->time + duration;
	m_hTalkTarget = pListener;
}


int CAIGirl :: IgnoreConditions( void )
{
	return bits_COND_SEE_ENEMY | bits_COND_LIGHT_DAMAGE | bits_COND_HEAVY_DAMAGE | bits_COND_NEW_ENEMY | bits_COND_HEAR_SOUND;
}


Schedule_t *CAIGirl :: GetSchedule( void )
{
	return GetScheduleOfType( SCHED_IDLE_STAND );
}
