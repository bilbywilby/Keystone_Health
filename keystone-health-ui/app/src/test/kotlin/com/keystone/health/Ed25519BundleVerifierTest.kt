package com.keystone.health

import android.os.Build
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.security.MessageDigest

class Ed25519BundleVerifierTest {
    // RFC 8032 Section 7.1 TEST 1 vector
    private val rfc8032PubHex = "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a"
    private val rfc8032SigHex =
        "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155" +
            "5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"

    @Test
    fun verifiesRfc8032VectorOnSdk33Plus() {
        val spki = Ed25519BundleVerifier.rawPublicKeyToSpki(
            Ed25519BundleVerifier.hexToBytes(rfc8032PubHex)
        )
        val sig = Ed25519BundleVerifier.hexToBytes(rfc8032SigHex)
        val verified = Ed25519BundleVerifier.verifyEd25519SpkiSignature(
            spkiPublicKeyDer = spki,
            payload = ByteArray(0),
            signature = sig,
            sdkInt = Build.VERSION_CODES.TIRAMISU
        )
        assertTrue(verified)
    }

    @Test
    fun verifiesRfc8032VectorWithLegacySdkFallback() {
        val spki = Ed25519BundleVerifier.rawPublicKeyToSpki(
            Ed25519BundleVerifier.hexToBytes(rfc8032PubHex)
        )
        val sig = Ed25519BundleVerifier.hexToBytes(rfc8032SigHex)
        val verified = Ed25519BundleVerifier.verifyEd25519SpkiSignature(
            spkiPublicKeyDer = spki,
            payload = ByteArray(0),
            signature = sig,
            sdkInt = Build.VERSION_CODES.S
        )
        assertTrue(verified)
    }

    @Test
    fun verifiesSha256IntegritySeparatelyFromSignature() {
        val payload = "keystone-bundle-payload".toByteArray(Charsets.UTF_8)
        val expectedHex = MessageDigest.getInstance("SHA-256")
            .digest(payload)
            .joinToString("") { "%02x".format(it) }

        assertTrue(Ed25519BundleVerifier.verifySha256HexIntegrity(payload, expectedHex))
        assertFalse(Ed25519BundleVerifier.verifySha256HexIntegrity(payload, "00".repeat(32)))
    }
}
