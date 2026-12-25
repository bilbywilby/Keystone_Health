package com.keystone.health.ui.v13

// Pure models for add-on #6 (precision cost & variance estimator) and add-on
// #10 (release & data-pack integrity verifier). No Compose/Android imports:
// exact cents, exact percentages, JVM-testable.

import java.math.BigDecimal
import java.math.RoundingMode

// --------------------------------------------------------------------------
// #6 Precision cost & variance estimator
// --------------------------------------------------------------------------

data class EstimatorInput(
    val cptCode: String,
    val billedCents: Long,
    val allowedCents: Long,
    val coinsurancePct: Int,
    val deductibleRemainingCents: Long,
    val units: Int = 1
) {
    init {
        require(cptCode.isNotBlank()) { "cptCode must not be blank" }
        require(billedCents >= 0 && allowedCents >= 0 && deductibleRemainingCents >= 0) {
            "amounts must be non-negative cents"
        }
        require(coinsurancePct in 0..100) { "coinsurancePct must be 0..100" }
        require(units >= 1) { "units must be at least 1" }
    }
}

data class EstimatorResult(
    val allowedForUnitsCents: Long,
    val billedForUnitsCents: Long,
    val deductibleAppliedCents: Long,
    val postDeductibleCents: Long,
    val coinsuranceCents: Long,
    val estimatedPatientShareCents: Long,
    val fmvDeltaCents: Long,
    val flags: List<String>
)

/**
 * Waterfall for one line: the deductible is applied to the allowed amount
 * first, coinsurance is taken on the remainder (exact HALF_UP cents), and the
 * patient share is deductible + coinsurance.
 */
fun estimateCost(input: EstimatorInput): EstimatorResult {
    val allowedForUnits = input.allowedCents * input.units
    val billedForUnits = input.billedCents * input.units
    val deductibleApplied = minOf(input.deductibleRemainingCents, allowedForUnits)
    val postDeductible = allowedForUnits - deductibleApplied
    val coinsurance = BigDecimal(postDeductible)
        .multiply(BigDecimal(input.coinsurancePct))
        .divide(BigDecimal(100), 0, RoundingMode.HALF_UP)
        .toLong()
    val patientShare = deductibleApplied + coinsurance

    val flags = buildList {
        if (input.billedCents < input.allowedCents) {
            add("Allowed exceeds billed for ${input.cptCode}.")
        }
        if (patientShare > billedForUnits) {
            add("Estimated patient share exceeds the billed amount.")
        }
        if (input.deductibleRemainingCents > allowedForUnits) {
            add("Deductible remaining exceeds the allowed amount; only the allowed amount is applied.")
        }
        if (input.coinsurancePct == 100 && postDeductible > 0) {
            add("100% coinsurance: the plan pays nothing after the deductible.")
        }
    }

    return EstimatorResult(
        allowedForUnitsCents = allowedForUnits,
        billedForUnitsCents = billedForUnits,
        deductibleAppliedCents = deductibleApplied,
        postDeductibleCents = postDeductible,
        coinsuranceCents = coinsurance,
        estimatedPatientShareCents = patientShare,
        fmvDeltaCents = billedForUnits - allowedForUnits,
        flags = flags
    )
}

// --------------------------------------------------------------------------
// #10 GitHub release & data-pack integrity verifier
// --------------------------------------------------------------------------

enum class SignatureState(val labelEn: String, val labelEs: String) {
    VERIFIED("Signature verified", "Firma verificada"),
    UNSIGNED("Unsigned package", "Paquete sin firma"),
    UNKNOWN("Signature not checked", "Firma no verificada");

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)
}

data class ReleasePackInfo(
    val rulePackVersion: String,
    val releaseTag: String,
    val commitSha: String,
    val manifestDigestHex: String,
    val signatureState: SignatureState,
    val sourceLabel: String
) {
    init {
        require(rulePackVersion.isNotBlank()) { "rulePackVersion must not be blank" }
        require(releaseTag.isNotBlank()) { "releaseTag must not be blank" }
        require(commitSha.matches(Regex("^[0-9a-f]{7,40}$"))) { "commitSha must be lowercase hex (7..40)" }
        require(manifestDigestHex.matches(Regex("^[0-9a-f]{64}$"))) { "manifestDigestHex must be SHA-256 hex" }
        require(sourceLabel.isNotBlank()) { "sourceLabel must not be blank" }
    }
}

data class DigestCheck(
    val expectedHex: String,
    val actualHex: String,
    val validFormat: Boolean
) {
    val matches: Boolean get() = validFormat && expectedHex == actualHex
}

/** Normalizes and compares a pasted SHA-256 digest against the recorded one. */
fun verifyManifestDigest(expectedRaw: String, actualHex: String): DigestCheck {
    val expected = expectedRaw.trim().lowercase()
    val actual = actualHex.trim().lowercase()
    val hex = Regex("^[0-9a-f]{64}$")
    return DigestCheck(
        expectedHex = expected,
        actualHex = actual,
        validFormat = hex.matches(expected) && hex.matches(actual)
    )
}

/** Parses a dollar text field ("$1,200.5", "1200", "1200.50") into exact cents. */
fun parseDollarTextToCents(raw: String): Long? {
    val cleaned = raw.trim().removePrefix("$").replace(",", "").trim()
    if (!cleaned.matches(Regex("^\\d+(\\.\\d{1,2})?$"))) return null
    val parts = cleaned.split(".")
    val whole = parts[0].toLongOrNull() ?: return null
    val fraction = parts.getOrNull(1)?.padEnd(2, '0')?.take(2) ?: "00"
    val cents = fraction.toLongOrNull() ?: return null
    return try {
        Math.addExact(Math.multiplyExact(whole, 100L), cents)
    } catch (e: ArithmeticException) {
        null
    }
}

/** Lowercase SHA-256 hex of the raw bytes. */
fun sha256Hex(bytes: ByteArray): String =
    java.security.MessageDigest.getInstance("SHA-256")
        .digest(bytes)
        .joinToString("") { "%02x".format(it) }

/** Lowercase SHA-256 hex of the UTF-8 text (fingerprints exported packets). */
fun sha256Hex(text: String): String = sha256Hex(text.toByteArray(Charsets.UTF_8))
