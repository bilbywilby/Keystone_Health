package com.keystone.health.ui.denial

/** Controls duplicate behavior for deterministic denial-code filtering. */
enum class DenialDedupeMode {
    BY_CANONICAL_CODE,
    PRESERVE_INPUT_INSTANCES,
}

/** Normalizes RARC/CARC identifiers at ingestion time. */
fun normalizeDenialIdentifier(value: String): String = value.trim().uppercase()

fun normalizeRarcCodes(values: Iterable<String>): List<String> =
    values.map(::normalizeDenialIdentifier).filter { it.isNotBlank() }.distinct()

/** One normalized search request for Denial Decoder list filtering. */
data class DenialFilterQuery(
    val raw: String,
    val dedupeMode: DenialDedupeMode = DenialDedupeMode.BY_CANONICAL_CODE,
)

/**
 * Pure, deterministic Denial Record filter.
 *
 * Ranking:
 * 1. exact normalized primary code
 * 2. exact normalized RARC in rarcCodes
 * 3. bounded title / shortTitle / plainMeaning substring search
 *
 * Text search is intentionally not used after exact code or RARC matches exist.
 */
fun List<DenialCodeRecord>.filterDenialRecords(query: DenialFilterQuery): List<DenialCodeRecord> {
    val normalized = query.raw.trim().uppercase()
    if (normalized.isEmpty()) {
        return when (query.dedupeMode) {
            DenialDedupeMode.BY_CANONICAL_CODE -> distinctBy { it.code.trim().uppercase() }
            DenialDedupeMode.PRESERVE_INPUT_INSTANCES -> toList()
        }
    }

    val exactCodeAndRarc = filter { record ->
        normalizeDenialIdentifier(record.code) == normalized ||
            normalizeRarcCodes(record.rarcCodes).any { it == normalized }
    }

    val matches = if (exactCodeAndRarc.isNotEmpty()) {
        exactCodeAndRarc
    } else {
        filter { record ->
            listOf(record.title, record.shortTitle, record.plainMeaning)
                .any { it.contains(normalized, ignoreCase = true) }
        }
    }

    return when (query.dedupeMode) {
        DenialDedupeMode.BY_CANONICAL_CODE -> matches.distinctBy { it.code.trim().uppercase() }
        DenialDedupeMode.PRESERVE_INPUT_INSTANCES -> matches
    }
}

/** Compatibility extension for existing fixture/UI call sites. */
fun List<DenialCodeRecord>.filterDenialRecords(raw: String): List<DenialCodeRecord> =
    filterDenialRecords(DenialFilterQuery(raw))
