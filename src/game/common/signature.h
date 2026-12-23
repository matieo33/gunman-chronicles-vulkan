//=========================================================
// signature.h - key pairs for admin rights: ECDSA P-256 and DPAPI, both from Windows
//
// The client keeps the secret half, encrypted for the Windows account, and signs with it. The server knows only the public half.
// Keys and signatures are text: 128 hexadecimal digits. cl_dll/admin_key.cpp and dlls/server_admin.cpp share this file.
//=========================================================
#ifndef SIGNATURE_H
#define SIGNATURE_H

#include <windows.h>
#include <bcrypt.h>
#include <wincrypt.h>
#include <string.h>

#define SIG_HEX			128		// digits of a public key or a signature
#define SIG_SECRET_MAX	2048	// digits of an encrypted secret, with the final 0

inline void SigToHex( const unsigned char *pIn, int iBytes, char *pszOut )
{
	for ( int i = 0; i < iBytes; i++ )
	{
		pszOut[i * 2] = "0123456789abcdef"[ pIn[i] >> 4 ];
		pszOut[i * 2 + 1] = "0123456789abcdef"[ pIn[i] & 15 ];
	}
	pszOut[iBytes * 2] = 0;
}

inline bool SigIsHex( const char *psz, int iDigits )
{
	return (int)strlen( psz ) == iDigits && (int)strspn( psz, "0123456789abcdef" ) == iDigits;
}

// pszIn must be lower case hexadecimal, see SigIsHex
inline void SigFromHex( const char *pszIn, int iBytes, unsigned char *pOut )
{
	for ( int i = 0; i < iBytes * 2; i++ )
	{
		int iDigit = pszIn[i] <= '9' ? pszIn[i] - '0' : pszIn[i] - 'a' + 10;
		pOut[i / 2] = ( i & 1 ) ? (unsigned char)( pOut[i / 2] | iDigit ) : (unsigned char)( iDigit << 4 );
	}
}

// What is signed is never only the text that the other side chose
inline bool SigHash( const char *pszText, unsigned char *pHash )
{
	static const char szPurpose[] = "Gunman Chronicles admin 1:";
	BCRYPT_ALG_HANDLE hAlg = NULL;
	BCRYPT_HASH_HANDLE hHash = NULL;
	bool fOk = BCryptOpenAlgorithmProvider( &hAlg, BCRYPT_SHA256_ALGORITHM, NULL, 0 ) >= 0
		&& BCryptCreateHash( hAlg, &hHash, NULL, 0, NULL, 0, 0 ) >= 0
		&& BCryptHashData( hHash, (PUCHAR)szPurpose, sizeof( szPurpose ) - 1, 0 ) >= 0
		&& BCryptHashData( hHash, (PUCHAR)pszText, (ULONG)strlen( pszText ), 0 ) >= 0
		&& BCryptFinishHash( hHash, pHash, 32, 0 ) >= 0;
	if ( hHash )
		BCryptDestroyHash( hHash );
	if ( hAlg )
		BCryptCloseAlgorithmProvider( hAlg, 0 );
	return fOk;
}

inline DATA_BLOB SigEntropy( void )
{
	static BYTE rgText[] = "Gunman Chronicles admin key";
	DATA_BLOB blob = { sizeof( rgText ), rgText };
	return blob;
}

// A new pair. pszPublic: SIG_HEX + 1, pszSecret: SIG_SECRET_MAX
inline bool SigCreate( char *pszPublic, char *pszSecret )
{
	BCRYPT_ALG_HANDLE hAlg = NULL;
	BCRYPT_KEY_HANDLE hKey = NULL;
	unsigned char rgKey[ sizeof( BCRYPT_ECCKEY_BLOB ) + 96 ];	// x, y, secret
	ULONG iSize = 0;
	bool fOk = BCryptOpenAlgorithmProvider( &hAlg, BCRYPT_ECDSA_P256_ALGORITHM, NULL, 0 ) >= 0
		&& BCryptGenerateKeyPair( hAlg, &hKey, 256, 0 ) >= 0
		&& BCryptFinalizeKeyPair( hKey, 0 ) >= 0
		&& BCryptExportKey( hKey, NULL, BCRYPT_ECCPRIVATE_BLOB, rgKey, sizeof( rgKey ), &iSize, 0 ) >= 0
		&& iSize == sizeof( rgKey );
	if ( fOk )
	{
		DATA_BLOB in = { sizeof( rgKey ), rgKey }, out = { 0, NULL }, entropy = SigEntropy();
		fOk = CryptProtectData( &in, NULL, &entropy, NULL, NULL, CRYPTPROTECT_UI_FORBIDDEN, &out ) && out.cbData * 2 < SIG_SECRET_MAX;
		if ( fOk )
		{
			SigToHex( rgKey + sizeof( BCRYPT_ECCKEY_BLOB ), 64, pszPublic );
			SigToHex( out.pbData, out.cbData, pszSecret );
		}
		if ( out.pbData )
			LocalFree( out.pbData );
	}
	SecureZeroMemory( rgKey, sizeof( rgKey ) );
	if ( hKey )
		BCryptDestroyKey( hKey );
	if ( hAlg )
		BCryptCloseAlgorithmProvider( hAlg, 0 );
	return fOk;
}

// False also when another Windows account made the secret. pszSignature: SIG_HEX + 1
inline bool SigSign( const char *pszSecret, const char *pszText, char *pszSignature )
{
	int iDigits = (int)strlen( pszSecret );
	unsigned char rgSecret[ SIG_SECRET_MAX / 2 ], rgHash[32], rgSignature[64];
	if ( !iDigits || iDigits >= SIG_SECRET_MAX || ( iDigits & 1 ) || !SigIsHex( pszSecret, iDigits ) || !SigHash( pszText, rgHash ) )
		return false;
	SigFromHex( pszSecret, iDigits / 2, rgSecret );

	DATA_BLOB in = { (DWORD)( iDigits / 2 ), rgSecret }, out = { 0, NULL }, entropy = SigEntropy();
	if ( !CryptUnprotectData( &in, NULL, &entropy, NULL, NULL, CRYPTPROTECT_UI_FORBIDDEN, &out ) )
		return false;

	BCRYPT_ALG_HANDLE hAlg = NULL;
	BCRYPT_KEY_HANDLE hKey = NULL;
	ULONG iSize = 0;
	bool fOk = BCryptOpenAlgorithmProvider( &hAlg, BCRYPT_ECDSA_P256_ALGORITHM, NULL, 0 ) >= 0
		&& BCryptImportKeyPair( hAlg, NULL, BCRYPT_ECCPRIVATE_BLOB, &hKey, out.pbData, out.cbData, 0 ) >= 0
		&& BCryptSignHash( hKey, NULL, rgHash, sizeof( rgHash ), rgSignature, sizeof( rgSignature ), &iSize, 0 ) >= 0
		&& iSize == sizeof( rgSignature );
	if ( fOk )
		SigToHex( rgSignature, sizeof( rgSignature ), pszSignature );
	SecureZeroMemory( out.pbData, out.cbData );
	LocalFree( out.pbData );
	if ( hKey )
		BCryptDestroyKey( hKey );
	if ( hAlg )
		BCryptCloseAlgorithmProvider( hAlg, 0 );
	return fOk;
}

inline bool SigVerify( const char *pszPublic, const char *pszText, const char *pszSignature )
{
	unsigned char rgKey[ sizeof( BCRYPT_ECCKEY_BLOB ) + 64 ], rgHash[32], rgSignature[64];
	if ( !SigIsHex( pszPublic, SIG_HEX ) || !SigIsHex( pszSignature, SIG_HEX ) || !SigHash( pszText, rgHash ) )
		return false;
	BCRYPT_ECCKEY_BLOB header = { BCRYPT_ECDSA_PUBLIC_P256_MAGIC, 32 };
	memcpy( rgKey, &header, sizeof( header ) );
	SigFromHex( pszPublic, 64, rgKey + sizeof( header ) );
	SigFromHex( pszSignature, 64, rgSignature );

	BCRYPT_ALG_HANDLE hAlg = NULL;
	BCRYPT_KEY_HANDLE hKey = NULL;
	bool fOk = BCryptOpenAlgorithmProvider( &hAlg, BCRYPT_ECDSA_P256_ALGORITHM, NULL, 0 ) >= 0
		&& BCryptImportKeyPair( hAlg, NULL, BCRYPT_ECCPUBLIC_BLOB, &hKey, rgKey, sizeof( rgKey ), 0 ) >= 0
		&& BCryptVerifySignature( hKey, NULL, rgHash, sizeof( rgHash ), rgSignature, sizeof( rgSignature ), 0 ) == 0;
	if ( hKey )
		BCryptDestroyKey( hKey );
	if ( hAlg )
		BCryptCloseAlgorithmProvider( hAlg, 0 );
	return fOk;
}

#endif	// SIGNATURE_H
