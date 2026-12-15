package verify

import com.keystone.health.feature.parity.ParityVectorLoader
import java.nio.file.Files
import java.nio.file.Path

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
    } catch (expected: IllegalStateException) {
        return
    }
    failures += message
}

fun main() {
    val fixture = Path.of("parity_verify/fixtures/routing_vectors.vectors")
    check(Files.isRegularFile(fixture), "fixture exists at $fixture")
    val cases = ParityVectorLoader.parseLines(Files.readAllLines(fixture).asSequence())
    check(cases.size == 2, "two cases parsed, got ${cases.size}")
    check(cases[0].name == "nested_waived_overrides_flat", "first case name")
    check(cases[1].name == "numeric_zero_one_not_coerced", "second case name")

    val first = cases[0]
    check(first.rawFields["internalAppealWaived"] == "false", "flat waived stored")
    check(first.rawFields["appeal.internal.waived"] == "  WAIVED  ", "nested waived stored raw")
    check(first.expected["status"] == "Eligible", "expected status parsed")
    check(first.expected["reasonCode"] == "NESTED_WAIVED", "expected reason parsed")

    val firstInputs = ParityVectorLoader.normalizeInputs(first.rawFields)
    check(firstInputs.internalWaivedToken == "WAIVED", "nested waived wins over flat false")
    check(firstInputs.deemedExhaustedToken == "TRUE", "deemed token normalized")
    check(firstInputs.expeditedRequestedToken == "FALSE", "expedited token normalized")

    val secondInputs = ParityVectorLoader.normalizeInputs(cases[1].rawFields)
    check(secondInputs.deemedExhaustedToken == null, "numeric 1 is not a boolean flag")
    check(secondInputs.expeditedRequestedToken == null, "numeric 0 is not a boolean flag")
    check(secondInputs.internalWaivedToken == null, "whitespace-only token resolves to null")

    val synthetic = ParityVectorLoader.parseLines(listOf("case=escapes", "value=a\\tb\\nc\\\\d\\=e").asSequence())
    check(synthetic.size == 1, "synthetic case parsed")
    check(synthetic[0].rawFields["value"] == "a\tb\nc\\d=e", "escapes unescaped")

    checkFails("malformed line is rejected") {
        ParityVectorLoader.parseLines(listOf("case=x", "no-equals-sign").asSequence())
    }

    val outcome = ParityVectorLoader.normalizeRouterOutput(
        " Eligible ", "DeemedExhausted", " Applicable ", "NotRequested", " NESTED_WAIVED ",
    )
    check(outcome.toAssertionMap()["status"] == "Eligible", "outcome status trimmed")
    check(outcome.toAssertionMap()["waived"] == "Applicable", "outcome waived trimmed")

    if (failures.isNotEmpty()) {
        failures.forEach { println("FAIL: $it") }
        kotlin.system.exitProcess(1)
    }
    println("OK: $checks parity-parser checks passed")
}
