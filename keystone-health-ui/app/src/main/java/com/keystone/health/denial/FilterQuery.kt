package com.keystone.health.denial

/** Controls duplicate behavior for deterministic denial-code filtering. */
enum class DedupeMode {
    BY_CANONICAL_CODE,
    PRESERVE_INPUT_INSTANCES,
}

/** Immutable filter request for denial-code and RARC/meaning search. */
data class FilterQuery(
    val raw: String,
    val dedupeMode: DedupeMode = DedupeMode.BY_CANONICAL_CODE,
)

/** Production denial record used by the pure-JVM filter contract. */
data class DenialRecord(
    val code: String,
    val shortTitle: String = "",
    val title: String = shortTitle,
    val plainMeaning: String = "",
    val rarcCodes: List<String> = emptyList(),
    val appealWindowDays: Int? = null,
)

fun normalizeDenialIdentifier(value: String): String = value.trim().uppercase()

fun normalizeRarcCodes(values: Iterable<String>): List<String> =
    values.map(::normalizeDenialIdentifier).filter { it.isNotBlank() }.distinct()

/**
 * Deterministic filter contract:
 * 1. exact normalized primary code
 * 2. exact normalized RARC in rarcCodes
 * 3. bounded text fallback across title, shortTitle, and plainMeaning
 */
fun List<DenialRecord>.filterRecords(query: FilterQuery): List<DenialRecord> {
    val normalized = normalizeDenialIdentifier(query.raw)
    if (normalized.isEmpty()) {
        return when (query.dedupeMode) {
            DedupeMode.BY_CANONICAL_CODE -> distinctBy { normalizeDenialIdentifier(it.code) }
            DedupeMode.PRESERVE_INPUT_INSTANCES -> toList()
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
        DedupeMode.BY_CANONICAL_CODE -> matches.distinctBy { normalizeDenialIdentifier(it.code) }
        DedupeMode.PRESERVE_INPUT_INSTANCES -> matches
    }
}

/** Convenience overload for existing call sites. */
fun List<DenialRecord>.filterRecords(raw: String): List<DenialRecord> =
    filterRecords(FilterQuery(raw))
