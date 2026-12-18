package com.antigem.disputes

data class ExportReadinessResult(
    val ready: Boolean,
    val missingOrBlankPlaceholders: List<String>,
    val remainingTokens: List<String>,
    val missingEnclosures: List<String>,
    val renderedText: String?,
)

private val REMAINING_TOKEN = Regex("""\{\{[A-Z0-9_]+\}\}""")

/**
 * Decides whether a dispute letter may be exported.
 *
 * Ready means: no required placeholder is missing or blank, no `{{TOKEN}}`
 * marker is left in the rendered text, and every enclosure token is both
 * confirmed by the user and filled with a non-blank description.
 */
fun evaluateExportReadiness(
    templateId: String,
    values: Map<String, String>,
    locale: TemplateLocale = TemplateLocale.EN,
    confirmedEnclosureKeys: Set<String> = emptySet(),
): ExportReadinessResult {
    val template = DisputeTemplateRegistry.get(templateId, locale)
    val missing = template.missingPlaceholders(values)
    // Blank values count as unprovided: keep their {{TOKEN}} visible so the
    // readiness check can report them instead of silently erasing them.
    val effectiveValues = values.filterValues { !it.isNullOrBlank() }
    val rendered = template.render(effectiveValues, strict = false)
    val remaining = REMAINING_TOKEN.findAll(rendered)
        .map { it.value }
        .distinct()
        .sorted()
        .toList()

    val enclosureKeys = DisputeTemplateRegistry.extractTokenKeys(template)
        .filter { it.startsWith("ENCLOSURE_") }
        .sorted()
    val confirmed = confirmedEnclosureKeys.map { it.trim().uppercase() }.toSet()
    val missingEnclosures = enclosureKeys.filter { key ->
        key !in confirmed || values[key].isNullOrBlank()
    }

    val ready = missing.isEmpty() && remaining.isEmpty() && missingEnclosures.isEmpty()
    return ExportReadinessResult(
        ready = ready,
        missingOrBlankPlaceholders = missing,
        remainingTokens = remaining,
        missingEnclosures = missingEnclosures,
        renderedText = if (ready) rendered else null,
    )
}
