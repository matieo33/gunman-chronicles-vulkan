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

#ifndef __AMMO_H__
#define __AMMO_H__

#define MAX_WEAPON_NAME 128


#define WEAPON_FLAGS_SELECTONEMPTY	1

#define WEAPON_IS_ONTARGET 0x40

struct WEAPON
{
	char	szName[MAX_WEAPON_NAME];
	int		iAmmoType;
	int		iAmmo2Type;
	int		iMax1;
	int		iMax2;
	int		iSlot;
	int		iSlotPos;
	int		iFlags;
	int		iId;
	int		iClip;

	int		iCount;		// # of itesm in plist

	// Gunman: customization items, the weapons' settings that slot 10 shows
	int		iIsCustomization;
	char	szCustomizes[MAX_WEAPON_NAME];	// the weapon this item customizes
	int		iCustomSettings;	// how many settings it has
	int		iCustomSetting;		// the current one, from 1

	HSPRITE_GC hActive;
	wrect_t rcActive;
	HSPRITE_GC hInactive;
	wrect_t rcInactive;
	HSPRITE_GC	hAmmo;
	wrect_t rcAmmo;
	HSPRITE_GC hAmmo2;
	wrect_t rcAmmo2;
	HSPRITE_GC hCrosshair;
	wrect_t rcCrosshair;
	HSPRITE_GC hAutoaim;
	wrect_t rcAutoaim;
	HSPRITE_GC hZoomedCrosshair;
	wrect_t rcZoomedCrosshair;
	HSPRITE_GC hZoomedAutoaim;
	wrect_t rcZoomedAutoaim;
};

typedef int AMMO;


#endif