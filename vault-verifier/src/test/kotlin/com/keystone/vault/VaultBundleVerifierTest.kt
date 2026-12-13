package com.keystone.vault

import java.security.KeyPairGenerator
import java.security.Signature
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class VaultBundleVerifierTest {

    private class Fixture(val spki: ByteArray, val message: ByteArray, val signature: ByteArray)

    private fun hex(s: String): ByteArray =
        ByteArray(s.length / 2) { s.substring(2 * it, 2 * it + 2).toInt(16).toByte() }

    private val spkiPrefix = hex("302a300506032b6570032100")

    private fun fixture(message: ByteArray = "vault-bundle-v1".toByteArray()): Fixture {
        val pair = KeyPairGenerator.getInstance("Ed25519").generateKeyPair()
        val signature = Signature.getInstance("Ed25519").run {
            initSign(pair.private)
            update(message)
            sign()
        }
        return Fixture(pair.public.encoded, message, signature)
    }

    private fun flipBit(bytes: ByteArray, index: Int): ByteArray =
        bytes.copyOf().also { it[index] = (it[index].toInt() xor 1).toByte() }

    private fun verify(f: Fixture) = VaultBundleVerifier.verifyEd25519Spki(f.spki, f.message, f.signature)

    @Test
    fun jdkSpkiHasExpectedShape() {
        val f = fixture()
        assertEquals(44, f.spki.size)
        assertTrue(f.spki.copyOfRange(0, 12).contentEquals(spkiPrefix))
    }

    @Test
    fun validSignatureVerifies() {
        assertTrue(verify(fixture()))
    }

    @Test
    fun emptyMessageVerifies() {
        assertTrue(verify(fixture(message = ByteArray(0))))
    }

    // RFC 8032 section 7.1, TEST 1. Known answer independent of the JDK signer.
    @Test
    fun rfc8032Test1Verifies() {
        val spki = spkiPrefix + hex("d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a")
        val signature = hex(
            "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155" +
                "5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b",
        )
        assertTrue(VaultBundleVerifier.verifyEd25519Spki(spki, ByteArray(0), signature))
        assertFalse(VaultBundleVerifier.verifyEd25519Spki(spki, byteArrayOf(0), signature))
    }

    @Test
    fun tamperedMessageFails() {
        val f = fixture()
        assertFalse(VaultBundleVerifier.verifyEd25519Spki(f.spki, flipBit(f.message, 0), f.signature))
    }

    @Test
    fun tamperedSignatureFails() {
        val f = fixture()
        for (i in listOf(0, 31, 32, 63)) {
            assertFalse(VaultBundleVerifier.verifyEd25519Spki(f.spki, f.message, flipBit(f.signature, i)))
        }
    }

    @Test
    fun wrongKeyFails() {
        val a = fixture()
        val b = fixture()
        assertFalse(VaultBundleVerifier.verifyEd25519Spki(b.spki, a.message, a.signature))
    }

    @Test
    fun wrongSignatureLengthFails() {
        val f = fixture()
        for (n in listOf(0, 1, 63, 65, 128)) {
            assertFalse(VaultBundleVerifier.verifyEd25519Spki(f.spki, f.message, ByteArray(n)))
        }
    }

    @Test
    fun wrongSpkiLengthFails() {
        val f = fixture()
        assertFalse(VaultBundleVerifier.verifyEd25519Spki(ByteArray(0), f.message, f.signature))
        assertFalse(VaultBundleVerifier.verifyEd25519Spki(f.spki.copyOf(43), f.message, f.signature))
        assertFalse(VaultBundleVerifier.verifyEd25519Spki(f.spki + byteArrayOf(0), f.message, f.signature))
    }

    @Test
    fun nonEd25519KeyTypesFail() {
        val f = fixture()
        // X25519 OID (1.3.101.110) in an otherwise valid-looking SPKI.
        val x25519 = f.spki.copyOf().also { it[8] = 0x6e }
        assertFalse(VaultBundleVerifier.verifyEd25519Spki(x25519, f.message, f.signature))
        // EC SPKI has a different length and prefix.
        val ec = KeyPairGenerator.getInstance("EC").generateKeyPair().public.encoded
        assertFalse(VaultBundleVerifier.verifyEd25519Spki(ec, f.message, f.signature))
    }

    @Test
    fun garbageKeyBytesReturnFalseWithoutThrowing() {
        val f = fixture()
        val garbage = spkiPrefix + ByteArray(32) { 0xff.toByte() }
        assertFalse(VaultBundleVerifier.verifyEd25519Spki(garbage, f.message, f.signature))
    }
}
