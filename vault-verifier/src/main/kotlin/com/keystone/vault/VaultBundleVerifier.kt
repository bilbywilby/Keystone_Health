package com.keystone.vault

import java.security.GeneralSecurityException
import java.security.KeyFactory
import java.security.NoSuchAlgorithmException
import java.security.Signature
import java.security.spec.X509EncodedKeySpec

/**
 * Ed25519 verification boundary called from Python via Chaquopy:
 *   jclass("com.keystone.vault.VaultBundleVerifier").verifyEd25519Spki(spki, msg, sig)
 *
 * Contract with src/crypto_boundary.py:
 *  - Malformed or hostile input (wrong lengths, wrong key type, tampered data)
 *    returns false. It never throws.
 *  - Throws IllegalStateException only when the platform has no Ed25519
 *    provider at all. That is the one case where Python may fall back.
 *    Python must never override a false returned from here.
 */
object VaultBundleVerifier {
    private const val ALGORITHM = "Ed25519"
    private const val SIGNATURE_LENGTH = 64
    private const val SPKI_LENGTH = 44

    // DER header of an Ed25519 SubjectPublicKeyInfo (OID 1.3.101.112) up to the 32-byte key.
    private val SPKI_PREFIX = byteArrayOf(
        0x30, 0x2a, 0x30, 0x05, 0x06, 0x03, 0x2b, 0x65, 0x70, 0x03, 0x21, 0x00,
    )

    @JvmStatic
    fun verifyEd25519Spki(spki: ByteArray, message: ByteArray, signature: ByteArray): Boolean {
        if (signature.size != SIGNATURE_LENGTH) return false
        if (spki.size != SPKI_LENGTH) return false
        if (!spki.copyOfRange(0, SPKI_PREFIX.size).contentEquals(SPKI_PREFIX)) return false

        val keyFactory = providerOrThrow { KeyFactory.getInstance(ALGORITHM) }
        val verifier = providerOrThrow { Signature.getInstance(ALGORITHM) }

        return try {
            verifier.initVerify(keyFactory.generatePublic(X509EncodedKeySpec(spki)))
            verifier.update(message)
            verifier.verify(signature)
        } catch (e: GeneralSecurityException) {
            false
        } catch (e: IllegalArgumentException) {
            false
        }
    }

    private inline fun <T> providerOrThrow(block: () -> T): T =
        try {
            block()
        } catch (e: NoSuchAlgorithmException) {
            throw IllegalStateException("Ed25519 provider unavailable on this platform", e)
        }
}
