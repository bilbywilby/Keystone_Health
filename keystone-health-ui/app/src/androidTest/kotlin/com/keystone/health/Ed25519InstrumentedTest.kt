package com.keystone.health

import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class Ed25519InstrumentedTest {
    @Test
    fun verifiesRfc8032VectorOnDevice() {
        val pubHex = "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a"
        val sigHex =
            "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155" +
                "5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"

        val spki = Ed25519BundleVerifier.rawPublicKeyToSpki(Ed25519BundleVerifier.hexToBytes(pubHex))
        val sig = Ed25519BundleVerifier.hexToBytes(sigHex)

        assertTrue(
            Ed25519BundleVerifier.verifyEd25519SpkiSignature(
                spkiPublicKeyDer = spki,
                payload = ByteArray(0),
                signature = sig
            )
        )
    }
}
