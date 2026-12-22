package com.keystone.health.ui.v13

// Rule trace inspector models: deterministic audit steps, fee-schedule
// multipliers and citations for each charge flagged for review. Pure
// Kotlin/JDK - the Compose view lives in RuleTraceInspectorView.kt.

import java.math.BigDecimal
import java.math.RoundingMode

enum class TraceSeverity(val labelEn: String, val labelEs: String) {
    INFO("Information", "Información"),
    VARIANCE("Variance", "Variación"),
    STATUTORY("Statutory flag", "Marca legal");

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)
}

data class TraceCitation(
    val citationId: String,
    val codeCite: String,
    val jurisdiction: String
)

data class TraceStep(
    val id: String,
    val titleEn: String,
    val titleEs: String,
    val detailEn: String,
    val detailEs: String,
    val citations: List<TraceCitation> = emptyList()
) {
    fun title(language: V13Language): String = localized(titleEn, titleEs, language)

    fun detail(language: V13Language): String = localized(detailEn, detailEs, language)
}

data class ChargeTrace(
    val chargeId: String,
    val cptCode: String,
    val description: String,
    val billedCents: Long,
    val benchmarkCents: Long,
    val varianceCents: Long,
    val multiplier: BigDecimal,
    val severity: TraceSeverity,
    val steps: List<TraceStep>
)

data class TraceChargeInput(
    val chargeId: String,
    val cptCode: String,
    val description: String,
    val units: Int,
    val billedCents: Long,
    val allowedCents: Long,
    val benchmarkCents: Long,
    val flagNote: String? = null,
    val citations: List<String> = emptyList()
) {
    init {
        require(chargeId.isNotBlank()) { "chargeId must not be blank" }
        require(cptCode.isNotBlank()) { "cptCode must not be blank" }
        require(units >= 0) { "units must be non-negative" }
        require(billedCents >= 0 && allowedCents >= 0 && benchmarkCents >= 0) {
            "amounts must be non-negative cents"
        }
    }
}

/** Display heuristic for the jurisdiction chip; the citation text is kept verbatim. */
fun traceCitationFrom(raw: String): TraceCitation {
    val trimmed = raw.trim()
    val pa = trimmed.startsWith("PA ") ||
        trimmed.contains("Pa.C.S") ||
        trimmed.contains("Pa. ") ||
        trimmed.contains("P.S.")
    val id = trimmed
        .lowercase()
        .replace(Regex("[^a-z0-9]+"), "_")
        .trim('_')
        .take(40)
    return TraceCitation(
        citationId = id.ifBlank { "citation" },
        codeCite = trimmed,
        jurisdiction = if (pa) "PA" else "FEDERAL"
    )
}

/** Deterministic per-charge trace: received -> benchmark -> rule -> citations -> plan. */
fun TraceChargeInput.toTrace(): ChargeTrace {
    val variance = billedCents - benchmarkCents
    val multiplier = if (benchmarkCents > 0) {
        BigDecimal.valueOf(billedCents)
            .divide(BigDecimal.valueOf(benchmarkCents), 4, RoundingMode.HALF_UP)
    } else {
        BigDecimal.ZERO.setScale(4)
    }
    val resolvedCitations = citations.map(::traceCitationFrom).distinctBy { it.citationId }
    val fired = variance > 0 || flagNote != null
    val severity = when {
        fired && resolvedCitations.isNotEmpty() -> TraceSeverity.STATUTORY
        fired -> TraceSeverity.VARIANCE
        else -> TraceSeverity.INFO
    }

    val steps = buildList {
        add(
            TraceStep(
                id = "received",
                titleEn = "Line received",
                titleEs = "Línea recibida",
                detailEn = "CPT $cptCode · $units unit(s) · billed ${formatUsdCents(billedCents)}",
                detailEs = "CPT $cptCode · $units unidad(es) · facturado ${formatUsdCents(billedCents)}"
            )
        )
        add(
            TraceStep(
                id = "benchmark",
                titleEn = "Fee-schedule benchmark",
                titleEs = "Referencia de tarifa",
                detailEn = "MPFS benchmark ${formatUsdCents(benchmarkCents)} · " +
                    "variance ${formatVarianceCents(variance)} · multiplier ${multiplier.toPlainString()}x",
                detailEs = "Referencia MPFS ${formatUsdCents(benchmarkCents)} · " +
                    "variación ${formatVarianceCents(variance)} · multiplicador ${multiplier.toPlainString()}x"
            )
        )
        if (fired) {
            add(
                TraceStep(
                    id = "variance-rule",
                    titleEn = "Variance rule fired",
                    titleEs = "Regla de variación activada",
                    detailEn = flagNote
                        ?: "Billed exceeds the benchmark by ${formatUsdCents(variance)}.",
                    detailEs = flagNote
                        ?: "Lo facturado supera la referencia en ${formatUsdCents(variance)}.",
                    citations = resolvedCitations
                )
            )
        }
        if (resolvedCitations.isNotEmpty()) {
            add(
                TraceStep(
                    id = "citations",
                    titleEn = "Statutory citations",
                    titleEs = "Citas legales",
                    detailEn = resolvedCitations.joinToString(", ") { it.codeCite },
                    detailEs = resolvedCitations.joinToString(", ") { it.codeCite },
                    citations = resolvedCitations
                )
            )
        }
        if (allowedCents > 0) {
            val planShare = BigDecimal.valueOf(allowedCents)
                .multiply(BigDecimal(100))
                .divide(BigDecimal.valueOf(billedCents.coerceAtLeast(1)), 2, RoundingMode.HALF_UP)
            add(
                TraceStep(
                    id = "plan-share",
                    titleEn = "Plan payment step",
                    titleEs = "Paso de pago del plan",
                    detailEn = "Allowed ${formatUsdCents(allowedCents)} = ${planShare.toPlainString()}% of billed",
                    detailEs = "Permitido ${formatUsdCents(allowedCents)} = ${planShare.toPlainString()}% de lo facturado"
                )
            )
        }
    }

    return ChargeTrace(
        chargeId = chargeId,
        cptCode = cptCode,
        description = description,
        billedCents = billedCents,
        benchmarkCents = benchmarkCents,
        varianceCents = variance,
        multiplier = multiplier,
        severity = severity,
        steps = steps
    )
}

/** Traces every charge, most severe first, then by charge id (stable). */
fun buildTraces(charges: List<TraceChargeInput>): List<ChargeTrace> =
    charges
        .map { it.toTrace() }
        .sortedWith(
            compareByDescending<ChargeTrace> { it.severity.ordinal }
                .thenBy { it.chargeId }
        )
