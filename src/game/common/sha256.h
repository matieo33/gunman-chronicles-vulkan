//=========================================================
// sha256.h - SHA-256 and HMAC-SHA-256 for the admin keys, see dlls/server_admin.cpp
//
// Used by both DLLs: the server asks, the client answers. FIPS 180-4, RFC 2104.
//=========================================================
#ifndef SHA256_H
#define SHA256_H

#include <string.h>

static unsigned int Sha256Rotate( unsigned int x, int n )
{
	return ( x >> n ) | ( x << ( 32 - n ) );
}

static void Sha256Block( unsigned int *h, const unsigned char *p )
{
	static const unsigned int k[64] =
	{
		0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
		0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
		0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
		0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
		0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
		0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
		0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
		0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2
	};
	unsigned int w[64], v[8];
	int i;

	for ( i = 0; i < 16; i++ )
		w[i] = ( (unsigned int)p[i*4] << 24 ) | ( p[i*4+1] << 16 ) | ( p[i*4+2] << 8 ) | p[i*4+3];
	for ( ; i < 64; i++ )
	{
		unsigned int s0 = Sha256Rotate( w[i-15], 7 ) ^ Sha256Rotate( w[i-15], 18 ) ^ ( w[i-15] >> 3 );
		unsigned int s1 = Sha256Rotate( w[i-2], 17 ) ^ Sha256Rotate( w[i-2], 19 ) ^ ( w[i-2] >> 10 );
		w[i] = w[i-16] + s0 + w[i-7] + s1;
	}

	memcpy( v, h, sizeof( v ) );
	for ( i = 0; i < 64; i++ )
	{
		unsigned int s1 = Sha256Rotate( v[4], 6 ) ^ Sha256Rotate( v[4], 11 ) ^ Sha256Rotate( v[4], 25 );
		unsigned int t1 = v[7] + s1 + ( ( v[4] & v[5] ) ^ ( ~v[4] & v[6] ) ) + k[i] + w[i];
		unsigned int s0 = Sha256Rotate( v[0], 2 ) ^ Sha256Rotate( v[0], 13 ) ^ Sha256Rotate( v[0], 22 );
		unsigned int t2 = s0 + ( ( v[0] & v[1] ) ^ ( v[0] & v[2] ) ^ ( v[1] & v[2] ) );
		memmove( v + 1, v, 7 * sizeof( v[0] ) );
		v[4] += t1;
		v[0] = t1 + t2;
	}
	for ( i = 0; i < 8; i++ )
		h[i] += v[i];
}

// Short messages only: up to 183 bytes
static void Sha256( const unsigned char *pData, int iSize, unsigned char *pDigest )
{
	unsigned int h[8] = { 0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19 };
	unsigned char buf[192];
	int i, iTotal = ( iSize + 9 + 63 ) / 64 * 64;

	memset( buf, 0, sizeof( buf ) );
	memset( pDigest, 0, 32 );
	if ( iTotal > (int)sizeof( buf ) )
		return;
	memcpy( buf, pData, iSize );
	buf[iSize] = 0x80;
	buf[iTotal-2] = (unsigned char)( ( iSize * 8 ) >> 8 );
	buf[iTotal-1] = (unsigned char)( iSize * 8 );
	for ( i = 0; i < iTotal; i += 64 )
		Sha256Block( h, buf + i );
	for ( i = 0; i < 32; i++ )
		pDigest[i] = (unsigned char)( h[i/4] >> ( 24 - i % 4 * 8 ) );
}

// Key and message are strings of at most 64 characters. pszHex takes 65 bytes.
static void HmacSha256Hex( const char *pszKey, const char *pszMessage, char *pszHex )
{
	unsigned char inner[128], outer[96], digest[32];
	int i, iKey = (int)strlen( pszKey ), iMessage = (int)strlen( pszMessage );

	if ( iKey > 64 )
		iKey = 64;
	if ( iMessage > 64 )
		iMessage = 64;
	for ( i = 0; i < 64; i++ )
	{
		unsigned char c = i < iKey ? (unsigned char)pszKey[i] : 0;
		inner[i] = c ^ 0x36;
		outer[i] = c ^ 0x5c;
	}
	memcpy( inner + 64, pszMessage, iMessage );
	Sha256( inner, 64 + iMessage, digest );
	memcpy( outer + 64, digest, 32 );
	Sha256( outer, 96, digest );
	for ( i = 0; i < 32; i++ )
	{
		pszHex[i*2] = "0123456789abcdef"[digest[i] >> 4];
		pszHex[i*2+1] = "0123456789abcdef"[digest[i] & 15];
	}
	pszHex[64] = 0;
}

#endif	// SHA256_H
