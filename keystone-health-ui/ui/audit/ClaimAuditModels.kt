package com.keystone.health.ui.audit

// Requires: androidx.compose.material3 (1.5.0+), androidx.compose.material:material-icons-extended
// (Icons.Outlined.*), androidx.compose.animation. Not compilable in Termux without the
// Android/Compose toolchain; the pure money math is exact-cents by design.

import androidx.compose.material3.ColorScheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.ui.graphics.Color
import java.math.BigDecimal
import java.text.NumberFormat
import java.util.Locale

enum class AuditStatus(val label: String) {
    FLAGGED_OVERCHARGE("Overcharge Flag"),
    APPEAL_WINDOW_OPEN("Appeal Window Open"),
    VERIFIED("Verified"),
    NEEDS_EOB("Needs EOB")
}

@Immutable
data class ClaimLineItem(
    val lineId: String,
    val cptCode: String,
    val description: String,
    val units: Int,
    val billedCents: Long,
    val allowedCents: Long,
    val benchmarkCents: Long,
    val flagNote: String? = null
) {
    init {
        require(lineId.isNotBlank()) { "lineId must not be blank" }
        require(cptCode.isNotBlank()) { "cptCode must not be blank" }
        require(units >= 0) { "units must be non-negative" }
        require(billedCents >= 0 && allowedCents >= 0 && benchmarkCents >= 0) {
            "dollar amounts must be non-negative cents"
        }
    }
}

@Immutable
data class ClaimAuditRecord(
    val claimId: String,
    val providerName: String,
    val carrierName: String,
    val ratingArea: String,
    val serviceDate: String,
    val appealDeadline: String,
    val status: AuditStatus,
    val totalBilledCents: Long,
    val totalAllowedCents: Long,
    val patientResponsibilityCents: Long,
    val statuteCitations: List<String>,
    val lineItems: List<ClaimLineItem>,
    /**
     * Version of the persisted claim envelope. Mirrors SCHEMA_VERSION in the
     * Python audit engine (keystone-audit src/schema.py) so records crossing
     * the Kotlin/Python boundary stay readable on both sides.
     */
    val schemaVersion: String = SCHEMA_VERSION
) {
    init {
        require(claimId.isNotBlank()) { "claimId must not be blank" }
        require(schemaVersion.matches(Regex("^1\\.[0-9]+$"))) {
            "schemaVersion must be '1.<minor>', got '$schemaVersion'"
        }
        require(totalBilledCents >= 0 && totalAllowedCents >= 0 && patientResponsibilityCents >= 0) {
            "claim totals must be non-negative cents"
        }
        // Financial invariant from the Keystone audit guard: a plan can never
        // allow more than was billed.
        require(totalAllowedCents <= totalBilledCents) {
            "allowed ($totalAllowedCents) must not exceed billed ($totalBilledCents)"
        }
        require(ratingArea.matches(Regex("^RA[1-9]$"))) { "ratingArea must be RA1..RA9" }
    }

    companion object {
        /** Current envelope version; keep in sync with the Python SCHEMA_VERSION. */
        const val SCHEMA_VERSION: String = "1.3"
    }
}

@Immutable
data class StatusContainerColors(
    val containerColor: Color,
    val contentColor: Color,
    val borderColor: Color
)

@Composable
fun AuditStatus.containerColors(
    colorScheme: ColorScheme = MaterialTheme.colorScheme
): StatusContainerColors = when (this) {
    AuditStatus.FLAGGED_OVERCHARGE -> StatusContainerColors(
        containerColor = colorScheme.errorContainer,
        contentColor = colorScheme.onErrorContainer,
        borderColor = colorScheme.error.copy(alpha = 0.45f)
    )
    AuditStatus.APPEAL_WINDOW_OPEN -> StatusContainerColors(
        containerColor = colorScheme.tertiaryContainer,
        contentColor = colorScheme.onTertiaryContainer,
        borderColor = colorScheme.tertiary.copy(alpha = 0.45f)
    )
    AuditStatus.VERIFIED -> StatusContainerColors(
        containerColor = colorScheme.secondaryContainer,
        contentColor = colorScheme.onSecondaryContainer,
        borderColor = colorScheme.secondary.copy(alpha = 0.45f)
    )
    AuditStatus.NEEDS_EOB -> StatusContainerColors(
        containerColor = colorScheme.surfaceContainerHighest,
        contentColor = colorScheme.onSurface,
        borderColor = colorScheme.outlineVariant
    )
}

/**
 * Formats integer cents without binary floating-point error: the cents are
 * shifted with BigDecimal, never divided as a Double.
 */
fun formatUsdCents(cents: Long): String {
    val amount = BigDecimal.valueOf(cents).movePointLeft(2)
    return NumberFormat.getCurrencyInstance(Locale.US).format(amount)
}
