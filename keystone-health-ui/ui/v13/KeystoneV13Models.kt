package com.keystone.health.ui.v13

// Pure Kotlin/JDK models and rules for the v1.3 views. No Compose, Android or
// Chaquopy imports: every function here is unit-testable on a plain JVM, and the
// composables only read these immutable values (they never see SQLite handles).
//
// Money is integer cents; formatting goes through BigDecimal, never Double.

import java.io.ByteArrayOutputStream
import java.io.InputStream
import java.math.BigDecimal
import java.text.NumberFormat
import java.time.LocalDate
import java.time.format.DateTimeParseException
import java.time.temporal.ChronoUnit
import java.util.Locale

const val V13_RULES_VERSION: String = "PA-PY2027-v2.1"
const val MAX_INTAKE_BYTES: Int = 20 * 1024 * 1024

// --------------------------------------------------------------------------
// Bilingual display
// --------------------------------------------------------------------------

enum class V13Language(val code: String, val label: String) {
    EN("en", "English"),
    ES("es", "Español")
}

/** Picks the active language, falling back to English when no translation exists. */
fun localized(english: String, spanish: String, language: V13Language): String =
    when (language) {
        V13Language.EN -> english
        V13Language.ES -> spanish.ifBlank { english }
    }

/**
 * In-app text-size control for people who cannot comfortably change the system
 * font setting. Applied through LocalDensity's fontScale.
 */
enum class ComfortTextScale(
    val labelEn: String,
    val labelEs: String,
    val fontScale: Float
) {
    NORMAL("Normal", "Normal", 1.0f),
    LARGE("Large", "Grande", 1.35f),
    EXTRA_LARGE("Extra large", "Muy grande", 1.7f);

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)

    fun next(): ComfortTextScale = entries[(ordinal + 1) % entries.size]
}

// --------------------------------------------------------------------------
// Shared formatting helpers
// --------------------------------------------------------------------------

fun formatUsdCents(cents: Long): String {
    val amount = BigDecimal.valueOf(cents).movePointLeft(2)
    return NumberFormat.getCurrencyInstance(Locale.US).format(amount)
}

/** Signed variant for variance chips: "+$412.00", "-$18.50", "$0.00". */
fun formatVarianceCents(cents: Long): String = when {
    cents > 0 -> "+" + formatUsdCents(cents)
    cents < 0 -> "-" + formatUsdCents(-cents)
    else -> formatUsdCents(0)
}

fun parseIsoDate(value: String): LocalDate = LocalDate.parse(value)

fun validIsoDate(value: String): Boolean =
    value.length == 10 && try {
        LocalDate.parse(value)
        true
    } catch (e: DateTimeParseException) {
        false
    }

// --------------------------------------------------------------------------
// 1. Case & Overturn Triage Hub
// --------------------------------------------------------------------------

enum class OverturnStatus(val labelEn: String, val labelEs: String) {
    OVERTURN_ELIGIBLE("Overturn eligible", "Elegible para revocación"),
    DEADLINE_SOON("Deadline soon", "Plazo próximo"),
    PENDING_DOCS("Waiting for documents", "Esperando documentos"),
    UNDER_REVIEW("Under review", "En revisión"),
    UPHELD("Decision upheld", "Decisión mantenida");

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)

    /** One plain-language sentence explaining what the status means. */
    fun plainMeaning(language: V13Language): String = when (this) {
        OVERTURN_ELIGIBLE -> localized(
            "You may be able to get this charge reversed. Open the case to see the deadline.",
            "Es posible que puedas revertir este cobro. Abre el caso para ver la fecha límite.",
            language
        )
        DEADLINE_SOON -> localized(
            "The deadline is close. Gather your documents now.",
            "La fecha límite está cerca. Reúne tus documentos ahora.",
            language
        )
        PENDING_DOCS -> localized(
            "The reviewer is waiting for documents from you.",
            "El revisor está esperando documentos tuyos.",
            language
        )
        UNDER_REVIEW -> localized(
            "Someone is reviewing this case. Nothing is needed from you right now.",
            "Alguien está revisando este caso. No se necesita nada de ti ahora.",
            language
        )
        UPHELD -> localized(
            "The decision was kept. You can still ask for a review if the date has not passed.",
            "La decisión se mantuvo. Aún puedes pedir una revisión si la fecha no pasó.",
            language
        )
    }
}

enum class TriageFilter(val labelEn: String, val labelEs: String) {
    ALL("All", "Todos"),
    OVERTURN_ELIGIBLE("Overturn eligible", "Elegible"),
    DEADLINE_SOON("Deadline soon", "Plazo próximo"),
    PENDING_DOCS("Pending docs", "Docs pendientes");

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)

    fun matches(entry: OverturnTriageEntry): Boolean = when (this) {
        ALL -> true
        OVERTURN_ELIGIBLE -> entry.status == OverturnStatus.OVERTURN_ELIGIBLE
        DEADLINE_SOON -> entry.status == OverturnStatus.DEADLINE_SOON
        PENDING_DOCS -> entry.status == OverturnStatus.PENDING_DOCS
    }
}

data class OverturnTriageEntry(
    val claimId: String,
    val displayName: String,
    val carrierName: String,
    val billedCents: Long,
    val benchmarkCents: Long,
    val status: OverturnStatus,
    val appealDeadlineIso: String,
    val documentsPending: Int = 0,
    val rulesVersion: String = V13_RULES_VERSION,
    val ruleId: String? = null
) {
    init {
        require(claimId.isNotBlank()) { "claimId must not be blank" }
        require(displayName.isNotBlank()) { "displayName must not be blank" }
        require(billedCents >= 0 && benchmarkCents >= 0) { "amounts must be non-negative cents" }
        require(documentsPending >= 0) { "documentsPending must be non-negative" }
        require(validIsoDate(appealDeadlineIso)) { "appealDeadlineIso must be yyyy-MM-dd" }
    }

    /** Billed minus the MPFS fair-market-value benchmark. */
    val varianceCents: Long get() = billedCents - benchmarkCents
}

enum class Urgency(val labelEn: String, val labelEs: String) {
    OVERDUE("Overdue", "Vencido"),
    DUE_SOON("Due within 7 days", "Vence en 7 días"),
    UPCOMING("Due this month", "Vence este mes"),
    LATER("Later", "Más adelante");

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)
}

fun urgencyFor(dueIso: String, todayIso: String): Urgency {
    require(validIsoDate(dueIso)) { "dueIso must be yyyy-MM-dd" }
    require(validIsoDate(todayIso)) { "todayIso must be yyyy-MM-dd" }
    val days = ChronoUnit.DAYS.between(parseIsoDate(todayIso), parseIsoDate(dueIso))
    return when {
        days < 0 -> Urgency.OVERDUE
        days <= 7 -> Urgency.DUE_SOON
        days <= 30 -> Urgency.UPCOMING
        else -> Urgency.LATER
    }
}

private fun urgencyRank(urgency: Urgency): Int = when (urgency) {
    Urgency.OVERDUE -> 0
    Urgency.DUE_SOON -> 1
    Urgency.UPCOMING -> 2
    Urgency.LATER -> 3
}

/**
 * Filters by status chip and a plain-language query (claim id, display name or
 * carrier), then orders by urgency and deadline so the most pressing case is
 * first without hiding anything.
 */
fun filterTriageEntries(
    entries: List<OverturnTriageEntry>,
    filter: TriageFilter,
    query: String = "",
    todayIso: String = LocalDate.now().toString()
): List<OverturnTriageEntry> {
    val needle = query.trim()
    return entries
        .filter { filter.matches(it) }
        .filter {
            needle.isEmpty() ||
                it.claimId.contains(needle, ignoreCase = true) ||
                it.displayName.contains(needle, ignoreCase = true) ||
                it.carrierName.contains(needle, ignoreCase = true)
        }
        .sortedWith(
            compareBy(
                { urgencyRank(urgencyFor(it.appealDeadlineIso, todayIso)) },
                { it.appealDeadlineIso },
                { it.claimId }
            )
        )
}

// --------------------------------------------------------------------------
// 2. Guided Bill & EOB Audit Intake
// --------------------------------------------------------------------------

enum class IntakeStep(val titleEn: String, val titleEs: String) {
    SELECT_FILE("Choose file", "Elegir archivo"),
    REVIEW_REDACTION("Review redaction", "Revisar datos ocultos"),
    CONFIRM("Confirm", "Confirmar");

    val index: Int get() = ordinal + 1
}

const val INTAKE_STEP_COUNT: Int = 3

data class IntakeDraft(
    val fileName: String? = null,
    val sha256: String? = null,
    val redactedFieldCount: Int = 0,
    val practiceMode: Boolean = true,
    val caseLabel: String = "",
    val notes: String = ""
) {
    val hasFile: Boolean get() = !fileName.isNullOrBlank() && isSha256Hex(sha256)
}

fun isSha256Hex(value: String?): Boolean =
    value != null && value.matches(Regex("^[0-9a-f]{64}$"))

fun canAdvance(step: IntakeStep, draft: IntakeDraft): Boolean = when (step) {
    IntakeStep.SELECT_FILE -> draft.hasFile
    IntakeStep.REVIEW_REDACTION -> draft.hasFile
    IntakeStep.CONFIRM -> draft.hasFile
}

data class RedactionResult(val text: String, val maskedCount: Int)

private val REDACTION_RULES: List<Pair<Regex, String>> = listOf(
    Regex("""\b\d{3}-\d{2}-\d{4}\b""") to "[REDACTED:SSN]",
    Regex("""\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b""") to "[REDACTED:EMAIL]",
    Regex("""\b(?:\+1[-. ]?)?\(?\d{3}\)?[-. ]\d{3}[-. ]\d{4}\b""") to "[REDACTED:PHONE]",
    Regex(
        """\b(?:MRN|MEM|ACCT|POLICY|POL|GROUP|GRP)[-: ]?[A-Z0-9]{4,}\b""",
        RegexOption.IGNORE_CASE
    ) to "[REDACTED:ID]"
)

/** Masks SSN, email, phone and member/account-style identifiers before preview. */
fun redactSensitiveFields(text: String): RedactionResult {
    var masked = 0
    var out = text
    for ((regex, replacement) in REDACTION_RULES) {
        out = regex.replace(out) {
            masked += 1
            replacement
        }
    }
    return RedactionResult(out, masked)
}

/** Reads at most [maxBytes]; refuses larger files instead of buffering them whole. */
fun readCapped(input: InputStream, maxBytes: Int = MAX_INTAKE_BYTES): ByteArray {
    val out = ByteArrayOutputStream()
    val buffer = ByteArray(8192)
    while (true) {
        val read = input.read(buffer)
        if (read < 0) break
        out.write(buffer, 0, read)
        if (out.size() > maxBytes) {
            throw IllegalArgumentException("File exceeds the ${maxBytes / (1024 * 1024)} MB intake limit.")
        }
    }
    return out.toByteArray()
}

/** Heuristic: text previews are only shown when the bytes are mostly printable. */
fun looksLikeText(bytes: ByteArray): Boolean {
    if (bytes.isEmpty()) return false
    val printable = bytes.count { it.toInt().toChar().let { c -> c.isLetterOrDigit() || c.isWhitespace() || c in ".,;:!?@#$%^&*()[]{}<>/\\|-_+=~`'\"'" } }
    return printable.toLong() * 10 >= bytes.size.toLong() * 8
}

// --------------------------------------------------------------------------
// 3. Statutory Rule & Dispute Breakdown
// --------------------------------------------------------------------------

data class RuleExplanation(
    val ruleId: String,
    val shortName: String,
    val whatHappened: String,
    val whichRuleApplies: String,
    val citation: String,
    val disputeWording: String,
    val savingsCents: Long,
    val filingDeadlineIso: String,
    val codeDefinitions: Map<String, String> = emptyMap(),
    val whatHappenedEs: String = "",
    val whichRuleAppliesEs: String = "",
    val disputeWordingEs: String = ""
) {
    init {
        require(ruleId.isNotBlank()) { "ruleId must not be blank" }
        require(shortName.isNotBlank()) { "shortName must not be blank" }
        require(savingsCents >= 0) { "savingsCents must be non-negative" }
        require(validIsoDate(filingDeadlineIso)) { "filingDeadlineIso must be yyyy-MM-dd" }
    }

    fun whatHappenedText(language: V13Language): String =
        localized(whatHappened, whatHappenedEs, language)

    fun ruleAppliesText(language: V13Language): String =
        localized(whichRuleApplies, whichRuleAppliesEs, language)

    fun disputeWordingText(language: V13Language): String =
        localized(disputeWording, disputeWordingEs, language)
}

/** Total estimated savings across rules, exact cents. */
fun totalSavingsCents(rules: List<RuleExplanation>): Long =
    rules.fold(0L) { acc, rule -> acc + rule.savingsCents }

/** Earliest filing deadline, or null when no rule has one. */
fun earliestDeadline(rules: List<RuleExplanation>): String? =
    rules.map { it.filingDeadlineIso }.minOrNull()

// --------------------------------------------------------------------------
// 4. Deadline & Appeal Timeline Tracker
// --------------------------------------------------------------------------

enum class DeadlineKind(val labelEn: String, val labelEs: String) {
    APPEAL_WINDOW("Appeal window", "Ventana de apelación"),
    STATUTE_OF_LIMITATIONS("Statute of limitations", "Plazo legal"),
    DOCUMENT_REQUEST("Document request", "Solicitud de documentos"),
    PAYER_RESPONSE("Payer response", "Respuesta del pagador");

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)
}

data class DeadlineItem(
    val id: String,
    val title: String,
    val dueIso: String,
    val kind: DeadlineKind,
    val detail: String = ""
) {
    init {
        require(id.isNotBlank()) { "id must not be blank" }
        require(title.isNotBlank()) { "title must not be blank" }
        require(validIsoDate(dueIso)) { "dueIso must be yyyy-MM-dd" }
    }
}

data class TimelineRow(val item: DeadlineItem, val urgency: Urgency)

/** Sorts deadlines by due date (then id) and pairs each with its urgency. */
fun timelineFor(items: List<DeadlineItem>, todayIso: String): List<TimelineRow> =
    items
        .map { TimelineRow(it, urgencyFor(it.dueIso, todayIso)) }
        .sortedWith(compareBy({ it.item.dueIso }, { it.item.id }))

fun overdueCount(rows: List<TimelineRow>): Int =
    rows.count { it.urgency == Urgency.OVERDUE }

/** Plain-text checklist exported through SAF; generated fully offline. */
fun disputeChecklistText(
    rows: List<TimelineRow>,
    language: V13Language = V13Language.EN
): String = buildString {
    if (language == V13Language.ES) {
        appendLine("Keystone Health - lista de verificación del paquete de disputa")
        appendLine("Esto no es asesoría legal.")
    } else {
        appendLine("Keystone Health - dispute packet checklist")
        appendLine("This is not legal advice.")
    }
    appendLine()
    for (row in rows) {
        appendLine("[${row.urgency.label(language)}] ${row.item.dueIso}  ${row.item.title}")
        appendLine("    ${row.item.kind.label(language)}")
        if (row.item.detail.isNotBlank()) appendLine("    ${row.item.detail}")
    }
    appendLine()
    appendLine(
        if (language == V13Language.ES) {
            "Preparado sin conexión en tu dispositivo. No se usó acceso a la red."
        } else {
            "Prepared offline on your device. No network access was used."
        }
    )
}
