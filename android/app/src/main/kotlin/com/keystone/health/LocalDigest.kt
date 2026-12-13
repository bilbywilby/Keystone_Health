package com.keystone.health

import java.security.MessageDigest

/**
 * Deterministic local digest helpers.
 *
 * Pure JVM code with no Android or network dependency, so it is unit-testable
 * on the host.
 */
object LocalDigest {

    /** Lowercase hex SHA-256 of the UTF-8 bytes of [input]. */
    fun sha256Hex(input: String): String =
        MessageDigest.getInstance("SHA-256")
            .digest(input.toByteArray(Charsets.UTF_8))
            .joinToString("") { byte -> "%02x".format(byte) }
}
