package com.keystone.health.feature.parity

import java.nio.charset.StandardCharsets
import java.nio.file.Files
import java.nio.file.Path

data class FieldMismatch(
    val field: String,
    val expected: String,
    val actual: String
)

data class CaseReport(
    val caseName: String,
    val normalizedInputs: NormalizedInputs,
    val actualProjection: Map<String, String>,
    val mismatches: List<FieldMismatch>
) {
    val passed: Boolean get() = mismatches.isEmpty()
}

data class ParitySuiteReport(
    val totalCases: Int,
    val passedCases: Int,
    val caseReports: List<CaseReport>
) {
    val failedCases: Int get() = totalCases - passedCases
    val allPassed: Boolean get() = failedCases == 0

    fun formatReport(): String {
        val out = StringBuilder()
        out.append("Parity suite: $passedCases/$totalCases passed, $failedCases failed\n")
        for (report in caseReports) {
            if (report.passed) {
                out.append("  [PASS] ${report.caseName}\n")
            } else {
                out.append("  [FAIL] ${report.caseName}\n")
                for (m in report.mismatches) {
                    out.append(
                        "    - ${m.field}: expected=\"${m.expected}\" actual=\"${m.actual}\"\n"
                    )
                }
            }
        }
        return out.toString().trimEnd()
    }
}

fun interface RouterEvaluator {
    fun evaluate(
        caseName: String,
        rawFields: Map<String, String>,
        normalizedInputs: NormalizedInputs
    ): NormalizedOutcome
}

object ParityProjectionNormalizer {
    private val allowedStatus = setOf("Eligible", "NotEligible", "Indeterminate")
    private val allowedExhaustion = setOf("DeemedExhausted", "Exhausted", "NotExhausted", "Indeterminate")
    private val allowedWaived = setOf("Applicable", "NotApplicable", "Indeterminate")
    private val allowedExpedited = setOf("Requested", "NotRequested", "Indeterminate")

    fun projectOutcome(raw: NormalizedOutcome): Map<String, String> {
        val status = canonicalOrIndeterminate(raw.status.trim(), allowedStatus)
        val exhaustion = canonicalOrIndeterminate(raw.exhaustion.trim(), allowedExhaustion)
        val waived = canonicalOrIndeterminate(raw.waived.trim(), allowedWaived)
        val expedited = canonicalOrIndeterminate(raw.expedited.trim(), allowedExpedited)
        val reasonCode = raw.reasonCode.trim().ifEmpty { "UNRESOLVED_FLAG" }

        return mapOf(
            "status" to status,
            "exhaustion" to exhaustion,
            "waived" to waived,
            "expedited" to expedited,
            "reasonCode" to reasonCode
        )
    }

    private fun canonicalOrIndeterminate(value: String, allowed: Set<String>): String =
        if (value in allowed) value else "Indeterminate"
}

class ParityTestRunner(
    private val evaluator: RouterEvaluator
) {
    fun runFromLines(lines: Sequence<String>): ParitySuiteReport {
        val cases = ParityVectorLoader.parseLines(lines)
        val reports = cases.map { testCase ->
            val inputs = ParityVectorLoader.normalizeInputs(testCase.rawFields)
            val routerOut = evaluator.evaluate(testCase.name, testCase.rawFields, inputs)
            val actualMap = ParityProjectionNormalizer.projectOutcome(routerOut)

            val mismatches = mutableListOf<FieldMismatch>()
            for ((field, expectedVal) in testCase.expected) {
                val actualVal = actualMap[field] ?: "<missing>"
                if (actualVal != expectedVal) {
                    mismatches += FieldMismatch(
                        field = field,
                        expected = expectedVal,
                        actual = actualVal
                    )
                }
            }

            CaseReport(
                caseName = testCase.name,
                normalizedInputs = inputs,
                actualProjection = actualMap,
                mismatches = mismatches
            )
        }

        val passed = reports.count { it.passed }
        return ParitySuiteReport(
            totalCases = reports.size,
            passedCases = passed,
            caseReports = reports
        )
    }

    fun runFromPath(vectorFile: Path): ParitySuiteReport {
        val content = Files.readString(vectorFile, StandardCharsets.UTF_8)
        return runFromLines(content.lineSequence())
    }
}
