//=========================================================
// admin_key.cpp - proves to a server that this player has admin rights there
//
// The other half is dlls/server_admin.cpp. "admin grant" asks this game to make a key pair, and only the public half leaves
// this computer. admin_keys.txt has one line for each server, "<address> <secret>". The secret is encrypted for the Windows
// account (signature.h), so a copy of the file is of no use to anybody else. Every server gets a pair of its own.
//=========================================================
#include "signature.h"
#include "hud.h"
#include "cl_util.h"
#include "parsemsg.h"
#include "net_api.h"
#include "demo_api.h"

#include <stdio.h>
#include <string.h>

#define KEYS_FILE	"admin_keys.txt"
#define MAX_KEYS	128

enum { AUTH_CHALLENGE = 1, AUTH_MAKE_KEY = 2 };

typedef struct
{
	char szAddress[64];
	char szSecret[SIG_SECRET_MAX];
} adminkey_t;

static adminkey_t g_Keys[MAX_KEYS];

static void KeysPath( char *pszOut, int iSize )
{
	_snprintf( pszOut, iSize - 1, "%s/" KEYS_FILE, gEngfuncs.pfnGetGameDirectory() );
	pszOut[iSize - 1] = 0;
}

static int LoadKeys( void )
{
	char szPath[512];
	static char szLine[SIG_SECRET_MAX + 128];
	int iCount = 0;
	KeysPath( szPath, sizeof( szPath ) );
	FILE *pFile = fopen( szPath, "r" );
	while ( pFile && iCount < MAX_KEYS && fgets( szLine, sizeof( szLine ), pFile ) )
	{
		// 2047: SIG_SECRET_MAX - 1
		if ( sscanf( szLine, "%63s %2047s", g_Keys[iCount].szAddress, g_Keys[iCount].szSecret ) == 2 )
			iCount++;
	}
	if ( pFile )
		fclose( pFile );
	return iCount;
}

static bool SaveKeys( int iCount )
{
	char szPath[512];
	KeysPath( szPath, sizeof( szPath ) );
	FILE *pFile = fopen( szPath, "w" );
	if ( !pFile )
		return false;
	for ( int i = 0; i < iCount; i++ )
		fprintf( pFile, "%s %s\n", g_Keys[i].szAddress, g_Keys[i].szSecret );
	return fclose( pFile ) == 0;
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
	const char *pszChallenge = READ_STRING();

	char szAddress[64], szSignature[SIG_HEX + 1], szCommand[SIG_HEX * 2 + 32];
	if ( gEngfuncs.pDemoAPI->IsPlayingback() || !SigIsHex( pszChallenge, 32 ) || !ServerAddress( szAddress, sizeof( szAddress ) ) )
		return 1;

	int i, iCount = LoadKeys();
	for ( i = 0; i < iCount && strcmp( g_Keys[i].szAddress, szAddress ); i++ )
		;

	if ( iType == AUTH_CHALLENGE && i < iCount )
	{
		if ( !SigSign( g_Keys[i].szSecret, pszChallenge, szSignature ) )
		{
			ConsolePrint( "The admin key for this server is from another Windows account or damaged. It has to be granted again.\n" );
			return 1;
		}
		sprintf( szCommand, "_admin_auth %s", szSignature );
		ServerCmd( szCommand );
	}
	else if ( iType == AUTH_MAKE_KEY )
	{
		if ( i == MAX_KEYS )
			i = 0;
		if ( i == iCount )
			iCount++;

		char szPublic[SIG_HEX + 1];
		strcpy( g_Keys[i].szAddress, szAddress );
		if ( !SigCreate( szPublic, g_Keys[i].szSecret ) || !SigSign( g_Keys[i].szSecret, pszChallenge, szSignature ) || !SaveKeys( iCount ) )
		{
			ConsolePrint( "Cannot make or save the key in " KEYS_FILE ": the admin rights end with the next map.\n" );
			return 1;
		}
		sprintf( szCommand, "_admin_key %s %s", szPublic, szSignature );
		ServerCmd( szCommand );
	}
	return 1;
}
