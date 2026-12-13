package com.keystone.health

import org.junit.Assert.assertEquals
import org.junit.Test

class LocalDigestTest {

    @Test
    fun sha256MatchesKnownVector() {
        // FIPS 180-2 test vector: SHA-256("abc")
        assertEquals(
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
            LocalDigest.sha256Hex("abc"),
        )
    }

    @Test
    fun sha256IsDeterministic() {
        assertEquals(
            LocalDigest.sha256Hex("keystone-self-check"),
            LocalDigest.sha256Hex("keystone-self-check"),
        )
    }

    @Test
    fun emptyInputHasKnownDigest() {
        assertEquals(
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            LocalDigest.sha256Hex(""),
        )
    }
}
