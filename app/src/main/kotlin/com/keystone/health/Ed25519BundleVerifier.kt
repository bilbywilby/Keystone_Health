package com.keystone.health

import android.os.Build
import org.bouncycastle.jce.provider.BouncyCastleProvider
import java.security.KeyFactory
import java.security.MessageDigest
import java.security.Security
import java.security.Signature
import java.security.spec.X509EncodedKeySpec
import java.util.Locale

object Ed25519BundleVerifier {
    // ASN.1 SubjectPublicKeyInfo prefix for Ed25519 (RFC 8410): 1.3.101.112
    private val ED25519_SPKI_PREFIX = byteArrayOf(
        0x30, 0x2a, 0x30, 0x05, 0x06, 0x03, 0x2b, 0x65, 0x70, 0x03, 0x21, 0x00
    )

    @Volatile
    private var bcRegisteredForLegacySdk = false

    fun ensureProviderForSdk(sdkInt: Int = Build.VERSION.SDK_INT) {
        if (sdkInt >= Build.VERSION_CODES.TIRAMISU) {
            return
        }
        if (!bcRegisteredForLegacySdk) {
            synchronized(this) {
                if (!bcRegisteredForLegacySdk) {
                    if (Security.getProvider(BouncyCastleProvider.PROVIDER_NAME) == null) {
                        Security.addProvider(BouncyCastleProvider())
                    }
                    bcRegisteredForLegacySdk = true
                }
            }
        }
    }

    fun rawPublicKeyToSpki(rawPublicKey32: ByteArray): ByteArray {
        require(rawPublicKey32.size == 32) { "Ed25519 raw public key must be 32 bytes" }
        return ED25519_SPKI_PREFIX + rawPublicKey32
    }

    fun verifyEd25519SpkiSignature(
        spkiPublicKeyDer: ByteArray,
        payload: ByteArray,
        signature: ByteArray,
        sdkInt: Int = Build.VERSION.SDK_INT
    ): Boolean {
        return try {
            ensureProviderForSdk(sdkInt)
            val keySpec = X509EncodedKeySpec(spkiPublicKeyDer)
            val keyFactory = if (sdkInt >= Build.VERSION_CODES.TIRAMISU) {
                KeyFactory.getInstance("Ed25519")
            } else {
                KeyFactory.getInstance("Ed25519", BouncyCastleProvider.PROVIDER_NAME)
            }
            val publicKey = keyFactory.generatePublic(keySpec)
            val verifier = if (sdkInt >= Build.VERSION_CODES.TIRAMISU) {
                Signature.getInstance("Ed25519")
            } else {
                Signature.getInstance("Ed25519", BouncyCastleProvider.PROVIDER_NAME)
            }
            verifier.initVerify(publicKey)
            verifier.update(payload)
            verifier.verify(signature)
        } catch (_: Exception) {
            false
        }
    }

    // Separate hash-only integrity check (does not verify signature authenticity).
    fun verifySha256HexIntegrity(payload: ByteArray, expectedLowerHex: String): Boolean {
        val normalizedExpected = expectedLowerHex.trim().lowercase(Locale.US)
        if (normalizedExpected.length != 64 || !normalizedExpected.all { it in '0'..'9' || it in 'a'..'f' }) {
            return false
        }
        val actualDigest = MessageDigest.getInstance("SHA-256").digest(payload)
        val expectedDigest = hexToBytes(normalizedExpected)
        return MessageDigest.isEqual(actualDigest, expectedDigest)
    }

    fun hexToBytes(hex: String): ByteArray {
        require(hex.length % 2 == 0) { "Hex string must have even length" }
        val out = ByteArray(hex.length / 2)
        var i = 0
        while (i < hex.length) {
            out[i / 2] = ((Character.digit(hex[i], 16) shl 4) + Character.digit(hex[i + 1], 16)).toByte()
            i += 2
        }
        return out
    }
}
