package com.keystone.health.feature.ledger

import com.keystone.health.feature.ledger.LedgerChainVerifier.LedgerEntry
import java.math.BigDecimal

private var checks = 0
private val failures = mutableListOf<String>()

private fun check(condition: Boolean, message: String) {
    checks++
    if (!condition) failures += message
}

private fun checkFails(message: String, block: () -> Unit) {
    checks++
    try {
        block()
    } catch (expected: IllegalArgumentException) {
        return
    }
    failures += message
}

fun main() {
    // Money and percentage canonicalization
    check(CanonicalJson.canonicalMoney("150") == "150.00", "150 -> 150.00")
    check(CanonicalJson.canonicalMoney(" 1.5 ") == "1.50", "1.5 -> 1.50")
    check(CanonicalJson.canonicalMoney("1.005") == "1.01", "1.005 HALF_UP -> 1.01")
    check(CanonicalJson.canonicalPercentage("0.2") == "0.2000", "0.2 -> 0.2000")
    check(CanonicalJson.canonicalPercentage("20", scale = 2) == "20.00", "20 -> 20.00")

    for (bad in listOf("", "  ", "1e2", "1E2")) {
        checkFails("reject exponent/blank money '$bad'") { CanonicalJson.canonicalMoney(bad) }
    }
    for (bad in listOf("NaN", "Infinity", "-Infinity", "1,000.00", "12.34.56")) {
        checkFails("reject money '$bad'") { CanonicalJson.canonicalMoney(bad) }
    }

    // Deterministic map ordering and compact separators
    val left = linkedMapOf<String, Any?>("b" to 2, "a" to 1)
    val right = linkedMapOf<String, Any?>("a" to 1, "b" to 2)
    check(CanonicalJson.encodeValue(left) == CanonicalJson.encodeValue(right), "map key order is canonical")
    check(CanonicalJson.encodeValue(left) == """{"a":1,"b":2}""", "compact separators, sorted keys")

    // String escaping
    val escaped = CanonicalJson.encodeValue("A\u0001B\nC")
    check(escaped == "\"A\\u0001B\\nC\"", "control chars and newlines escaped: $escaped")

    // GAP: equal sets with different iteration order encode differently
    val setOne = linkedSetOf("b", "a")
    val setTwo = linkedSetOf("a", "b")
    check(setOne == setTwo, "sets are equal")
    check(
        CanonicalJson.encodeValue(setOne) == CanonicalJson.encodeValue(setTwo),
        "equal sets encode identically",
    )

    checkFails("Double values are rejected") { CanonicalJson.encodeValue(150.0) }
    checkFails("NaN is rejected") { CanonicalJson.encodeValue(Double.NaN) }

    // Hash chain
    val payloads = listOf(
        linkedMapOf<String, Any?>("claimId" to "CLM-1", "amount" to "120.00"),
        linkedMapOf<String, Any?>("claimId" to "CLM-2", "amount" to "245.00"),
        linkedMapOf<String, Any?>("claimId" to "CLM-3", "amount" to "0.00"),
    )
    val chain = mutableListOf<LedgerEntry>()
    var previous = LedgerChainVerifier.GENESIS_HASH
    payloads.forEachIndexed { index, payload ->
        val sequence = index + 1L
        val hash = LedgerChainVerifier.computeEntryHash(sequence, previous, payload)
        chain += LedgerEntry(sequence, previous, payload, hash)
        previous = hash
    }
    check(LedgerChainVerifier.verifyChain(chain), "valid chain verifies")
    check(LedgerChainVerifier.verifyChain(emptyList()), "NOTE: empty chain is vacuously true")
    check(
        LedgerChainVerifier.computeEntryHash(1, LedgerChainVerifier.GENESIS_HASH, linkedMapOf("b" to 2, "a" to 1)) ==
            LedgerChainVerifier.computeEntryHash(1, LedgerChainVerifier.GENESIS_HASH, linkedMapOf("a" to 1, "b" to 2)),
        "payload key order does not change the hash",
    )

    val tampered = chain.toMutableList()
    tampered[1] = tampered[1].copy(
        payloadFields = linkedMapOf("claimId" to "CLM-2", "amount" to "999.00"),
    )
    check(!LedgerChainVerifier.verifyChain(tampered), "payload tamper detected")

    val badPrev = chain.toMutableList()
    badPrev[2] = badPrev[2].copy(prevHash = LedgerChainVerifier.GENESIS_HASH)
    check(!LedgerChainVerifier.verifyChain(badPrev), "prevHash tamper detected")

    val badSequence = chain.toMutableList()
    badSequence[0] = badSequence[0].copy(sequence = 2L)
    check(!LedgerChainVerifier.verifyChain(badSequence), "sequence gap detected")

    check(!LedgerChainVerifier.verifyChain(chain, maxLineBytes = 10), "line-size cap enforced")

    val plainRows: List<Map<String, Any?>> = listOf(
        mapOf("seq" to 1L, "prevHash" to null, "payload" to mapOf("line" to "SAF-1"), "entryHash" to ""),
    )
    val plainEntries = LedgerChainVerifier.fromJsonObjects(plainRows)
    check(
        LedgerChainVerifier.verifyOptional(plainEntries, verifyChain = false),
        "plain JSONL rows pass when the chain check is off",
    )
    check(
        !LedgerChainVerifier.verifyOptional(plainEntries, verifyChain = true),
        "plain JSONL rows fail when the chain check is on",
    )
    checkFails("row with a non-numeric seq is rejected") {
        LedgerChainVerifier.fromJsonObjects(listOf(mapOf("seq" to "one")))
    }
    checkFails("row without a payload map is rejected") {
        LedgerChainVerifier.fromJsonObjects(listOf(mapOf("seq" to 1L)))
    }

    checkFails("sealed empty chain is rejected") {
        LedgerChainVerifier.verifySealedChain(emptyList())
    }
    check(LedgerChainVerifier.verifySealedChain(chain), "sealed non-empty chain verifies")

    val single = chain.take(1)
    val singleLine = CanonicalJson.encodeValue(
        linkedMapOf(
            "sequence" to single[0].sequence,
            "prevHash" to single[0].prevHash,
            "payload" to single[0].payloadFields,
            "entryHash" to single[0].entryHash,
        ),
    )
    val singleBytes = singleLine.toByteArray(java.nio.charset.StandardCharsets.UTF_8).size
    check(
        LedgerChainVerifier.verifyChain(single, maxLineBytes = singleBytes),
        "line exactly at the byte cap passes",
    )
    check(
        !LedgerChainVerifier.verifyChain(single, maxLineBytes = singleBytes - 1),
        "line one byte over the cap fails",
    )

    // CanonicalJson scale, escaping and mixed-type ordering
    check(
        CanonicalJson.encodeValue(BigDecimal("10.0")) == CanonicalJson.encodeValue(BigDecimal("10.00")),
        "BigDecimal scale is normalized by value",
    )
    check(CanonicalJson.encodeValue(BigDecimal("10.0")) == "10", "trailing zeros are stripped")
    check(
        CanonicalJson.encodeValue(BigDecimal("-0.00")) == CanonicalJson.encodeValue(BigDecimal("0.00")),
        "negative zero normalizes to zero",
    )
    check(CanonicalJson.encodeValue(BigDecimal("1E+2")) == "100", "exponent is expanded")

    val controlRaw = "a\u0000b\u001fc\nd\te\"f\\g"
    val controlEncoded = CanonicalJson.encodeValue(controlRaw)
    check(controlEncoded.none { it.code < 0x20 }, "no raw control characters in canonical output")
    check(controlEncoded.contains("\\u0000") && controlEncoded.contains("\\u001f"), "control chars use lowercase \\u00xx")
    check(controlEncoded.contains("\\n") && controlEncoded.contains("\\t"), "short escapes are used")

    val mixedA: Set<Any> = linkedSetOf("beta", 1, BigDecimal("2.0"), true)
    val mixedB: Set<Any> = linkedSetOf(true, BigDecimal("2.0"), 1, "beta")
    check(
        CanonicalJson.encodeValue(mixedA) == CanonicalJson.encodeValue(mixedB),
        "mixed-type sets order canonically without ClassCastException",
    )

    check(
        !LedgerChainVerifier.verifyOptional(chain, verifyChain = false, maxLines = 2),
        "maxLines applies even when the chain gate is off",
    )
    check(
        LedgerChainVerifier.verifyOptional(chain, verifyChain = false, maxLines = 3),
        "maxLines boundary is inclusive",
    )
    check(
        LedgerChainVerifier.verifyChain(chain) &&
            !LedgerChainVerifier.verifyOptional(chain, verifyChain = true, maxLines = 2),
        "cap short-circuits before chain verification",
    )
    checkFails("non-positive maxLines is rejected") {
        LedgerChainVerifier.verifyOptional(emptyList(), maxLines = 0)
    }

    if (failures.isNotEmpty()) {
        failures.forEach { println("FAIL: $it") }
        kotlin.system.exitProcess(1)
    }
    println("OK: $checks canonical-ledger checks passed")
}
