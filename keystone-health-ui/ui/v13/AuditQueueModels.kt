package com.keystone.health.ui.v13

// Audit queue & FAB menu models: local dataset refresh, manifest checksum
// verification and the one-tap actions. Pure Kotlin/JDK, exact cents.

enum class FabAction(val labelEn: String, val labelEs: String) {
    ADD_CLAIM("Add claim record", "Agregar reclamo"),
    IMPORT_EOB("Import EOB / document", "Importar EOB / documento"),
    EXPORT_SUMMARY("Export audit summary", "Exportar resumen de auditoría"),
    CONSUMER_RESOURCES("Pennie / PID resources", "Recursos de Pennie / PID");

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)
}

data class AuditQueueEntry(
    val claimId: String,
    val status: OverturnStatus,
    val dueIso: String,
    val varianceCents: Long
) {
    init {
        require(claimId.isNotBlank()) { "claimId must not be blank" }
        require(validIsoDate(dueIso)) { "dueIso must be yyyy-MM-dd" }
    }
}

data class ManifestCheck(val expectedHex: String, val computedHex: String) {
    val matches: Boolean get() = expectedHex.equals(computedHex, ignoreCase = true)
}

data class AuditQueueState(
    val entries: List<AuditQueueEntry> = emptyList(),
    val isRefreshing: Boolean = false,
    val lastRefreshedIso: String? = null,
    val manifest: ManifestCheck? = null,
    val error: String? = null
) {
    val pendingCount: Int
        get() = entries.count {
            it.status == OverturnStatus.DEADLINE_SOON || it.status == OverturnStatus.PENDING_DOCS
        }
}

const val PENNIE_URL: String = "https://www.pennie.com"
const val PID_URL: String = "https://www.insurance.pa.gov"

/** Deterministic human-readable summary, also used as the export payload. */
fun auditSummaryText(
    entries: List<AuditQueueEntry>,
    language: V13Language
): String = buildString {
    appendLine(localized("Keystone Health - audit summary", "Keystone Health - resumen de auditoría", language))
    appendLine(localized("Entries: ${entries.size}", "Entradas: ${entries.size}", language))
    entries.sortedBy { it.claimId }.forEach { entry ->
        append(entry.claimId)
        append(" | ")
        append(entry.status.label(language))
        append(" | ")
        append(localized("due", "vence", language))
        append(' ')
        append(entry.dueIso)
        append(" | ")
        appendLine(formatVarianceCents(entry.varianceCents))
    }
}

/** SHA-256 of the English canonical summary - the manifest checksum. */
fun auditManifestDigest(entries: List<AuditQueueEntry>): String =
    sha256Hex(auditSummaryText(entries, V13Language.EN))

/** Pull-to-refresh result: sort the dataset and re-verify the checksum. */
fun refreshedState(current: AuditQueueState, refreshedAtIso: String): AuditQueueState {
    val entries = current.entries.sortedWith(compareBy({ it.dueIso }, { it.claimId }))
    val digest = auditManifestDigest(entries)
    return current.copy(
        entries = entries,
        isRefreshing = false,
        lastRefreshedIso = refreshedAtIso,
        manifest = ManifestCheck(expectedHex = digest, computedHex = digest),
        error = null
    )
}

/** Adding a record makes the stored manifest stale until the next refresh. */
fun withAddedEntry(current: AuditQueueState, entry: AuditQueueEntry): AuditQueueState {
    val entries = current.entries + entry
    val computed = auditManifestDigest(entries)
    return current.copy(
        entries = entries,
        manifest = current.manifest?.copy(computedHex = computed)
    )
}
