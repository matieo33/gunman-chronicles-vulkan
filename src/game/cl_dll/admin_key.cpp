//=========================================================
// admin_key.cpp - proves to a server that this player has admin rights there
//
// The other half is dlls/server_admin.cpp. admin_keys.txt has one line for each server, "<address> <key>". A key goes
// only to the address that it came from, and only as an answer to a challenge.
//=========================================================
#include "hud.h"
#include "cl_util.h"
#include "parsemsg.h"
#include "net_api.h"
#include "demo_api.h"
#include "sha256.h"

#include <stdio.h>
#include <string.h>

#define KEYS_FILE	"admin_keys.txt"
#define MAX_KEYS	128

enum { AUTH_CHALLENGE = 1, AUTH_KEY = 2 };

typedef struct
{
	char szAddress[64];
	char szKey[33];
} adminkey_t;

static adminkey_t g_Keys[MAX_KEYS];

static void KeysPath( char *pszOut, int iSize )
{
	_snprintf( pszOut, iSize - 1, "%s/" KEYS_FILE, gEngfuncs.pfnGetGameDirectory() );
	pszOut[iSize - 1] = 0;
}

static int LoadKeys( void )
{
	char szPath[512], szLine[256];
	int iCount = 0;
	KeysPath( szPath, sizeof( szPath ) );
	FILE *pFile = fopen( szPath, "r" );
	while ( pFile && iCount < MAX_KEYS && fgets( szLine, sizeof( szLine ), pFile ) )
	{
		if ( sscanf( szLine, "%63s %32s", g_Keys[iCount].szAddress, g_Keys[iCount].szKey ) == 2 && strlen( g_Keys[iCount].szKey ) == 32 )
			iCount++;
	}
	if ( pFile )
		fclose( pFile );
	return iCount;
}

static bool ServerAddress( char *pszOut, int iSize )
{
	net_status_t status;
	memset( &status, 0, sizeof( status ) );
	gEngfuncs.pNetAPI->Status( &status );
	if ( !status.connected )
		return false;
	strncpy( pszOut, gEngfuncs.pNetAPI->AdrToString( &status.remote_address ), iSize - 1 );
	pszOut[iSize - 1] = 0;
	return pszOut[0] != 0;
}

int __MsgFunc_AdminAuth( const char *pszName, int iSize, void *pbuf )
{
	BEGIN_READ( pbuf, iSize );
	int iType = READ_BYTE();
	const char *pszText = READ_STRING();

	char szAddress[64];
	if ( gEngfuncs.pDemoAPI->IsPlayingback() || strlen( pszText ) != 32 || strspn( pszText, "0123456789abcdef" ) != 32
		|| !ServerAddress( szAddress, sizeof( szAddress ) ) )
		return 1;

	int i, iCount = LoadKeys();
	for ( i = 0; i < iCount && strcmp( g_Keys[i].szAddress, szAddress ); i++ )
		;

	if ( iType == AUTH_CHALLENGE && i < iCount )
	{
		char szAnswer[65], szCommand[96];
		HmacSha256Hex( g_Keys[i].szKey, pszText, szAnswer );
		sprintf( szCommand, "_admin_auth %s", szAnswer );
		ServerCmd( szCommand );
	}
	else if ( iType == AUTH_KEY )
	{
		if ( i == MAX_KEYS )
			i = 0;
		strcpy( g_Keys[i].szAddress, szAddress );
		strcpy( g_Keys[i].szKey, pszText );
		if ( i == iCount )
			iCount++;

		char szPath[512];
		KeysPath( szPath, sizeof( szPath ) );
		FILE *pFile = fopen( szPath, "w" );
		if ( !pFile )
		{
			ConsolePrint( "Cannot write " KEYS_FILE ": the admin rights end with the next map.\n" );
			return 1;
		}
		for ( i = 0; i < iCount; i++ )
			fprintf( pFile, "%s %s\n", g_Keys[i].szAddress, g_Keys[i].szKey );
		fclose( pFile );
	}
	return 1;
}
