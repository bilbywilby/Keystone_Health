package com.keystone.health.ui.v13

import java.time.Instant
import java.time.format.DateTimeFormatter
import kotlin.random.Random

/** Export format for audit reports. */
enum class ExportFormat(val mimeType: String, val fileExtension: String) {
    TEXT("text/plain", "txt"),
    MARKDOWN("text/markdown", "md"),
    JSON("application/json", "json");

    fun label(language: V13Language): String = when (this) {
        ExportFormat.TEXT -> if (language == V13Language.ES) "Texto" else "Text"
        ExportFormat.MARKDOWN -> if (language == V13Language.ES) "Markdown" else "Markdown"
        ExportFormat.JSON -> if (language == V13Language.ES) "JSON" else "JSON"
    }
}

/** A reference to an audit finding. */
data class AuditFindingRef(
    val findingId: String,
    val code: String,
    val severity: String,
    val citation: String,
    val summaryEn: String,
    val summaryEs: String,
    val amountCents: Long?
)

/** A digest entry for manifest integrity. */
data class ManifestDigestEntry(
    val relativePath: String,
    val sha256Hex: String
)

/** The complete audit report bundle. */
data class AuditReportBundle(
    val caseId: String,
    val generatedAtEpochSec: Long = Instant.now().toEpochMilli() / 1000,
    val engineVersion: String = "Keystone Health v13",
    val findings: List<AuditFindingRef> = emptyList(),
    val vaultLinks: List<VaultChecklistLink> = emptyList(),
    val manifestEntries: List<ManifestDigestEntry> = emptyList(),
    val readinessSnapshot: AppealReadinessSnapshot? = null
)

/** The artifact ready for export, with pre-export digest. */
data class PreparedExportArtifact(
    val format: ExportFormat,
    val suggestedFileName: String,
    val mimeType: String,
    val byteLength: Long,
    val sha256Hex: String,
    val previewLines: List<String>,
    val serializedBytes: ByteArray
)

/** Receipt recorded after successful SAF export. */
data class ExportReceipt(
    val uri: String,
    val sha256Hex: String,
    val byteLength: Long,
    val exportedAtEpochSec: Long = Instant.now().toEpochMilli() / 1000
)

// ---------------------------------------------------------------------------
// Deterministic serialization + digest builder
// ---------------------------------------------------------------------------

/** Sort key for findings by findingId. */
fun findingRefOrdering(a: AuditFindingRef, b: AuditFindingRef): Boolean =
    a.findingId < b.findingId

/** Sort key for manifest entries by relativePath. */
fun manifestDigestEntryOrdering(a: ManifestDigestEntry, b: ManifestDigestEntry): Boolean =
    a.relativePath < b.relativePath

/** Sort key for vault links by linkId. */
fun vaultChecklistLinkOrdering(a: VaultChecklistLink, b: VaultChecklistLink): Boolean =
    a.linkId < b.linkId

/** Build a PreparedExportArtifact from an AuditReportBundle with deterministic
  * ordering and a byte-accurate SHA-256 digest. */
fun buildExportArtifact(
    bundle: AuditReportBundle,
    format: ExportFormat,
    includeVaultLinks: Boolean = true,
    includeManifest: Boolean = true,
    includeReadiness: Boolean = true
): PreparedExportArtifact {
    // Sort findings by findingId for deterministic output
    val sortedFindings = bundle.findings.sortedBy { it.findingId }

    // Sort vault links by linkId if requested
    val sortedVaultLinks = if (includeVaultLinks) bundle.vaultLinks.sortedBy { it.linkId } else emptyList()

    // Sort manifest entries by relativePath if requested
    val sortedManifestEntries = if (includeManifest) bundle.manifestEntries.sortedBy { it.relativePath } else emptyList()

    // Sort readiness snapshot if requested
    val readinessSnapshot = if (includeReadiness) bundle.readinessSnapshot else null

    // Serialize to the chosen format
    val (serializedBytes, previewLines) = when (format) {
        ExportFormat.TEXT -> serializeText(sortedFindings, sortedVaultLinks, sortedManifestEntries, readinessSnapshot)
        ExportFormat.MARKDOWN -> serializeMarkdown(sortedFindings, sortedVaultLinks, sortedManifestEntries, readinessSnapshot)
        ExportFormat.JSON -> serializeJson(sortedFindings, sortedVaultLinks, sortedManifestEntries, readinessSnapshot)
    }

    // Compute SHA-256 over the exact bytes that will be written
    val digest = java.security.MessageDigest.getInstance("SHA-256")
    digest.update(serializedBytes)
    val hex = digest.digest().joinToString("") { "%02x".format(it) }

    // Suggested file name
    val suggestedFileName = "${bundle.caseId}_audit_report.${format.fileExtension}"

    PreparedExportArtifact(
        format = format,
        suggestedFileName = suggestedFileName,
        mimeType = format.mimeType,
        byteLength = serializedBytes.size,
        sha256Hex = hex,
        previewLines = previewLines,
        serializedBytes = serializedBytes
    )
}

/** Serialize findings + metadata as plain TEXT. */
fun serializeText(
    findings: List<AuditFindingRef>,
    vaultLinks: List<VaultChecklistLink>,
    manifestEntries: List<ManifestDigestEntry>,
    readinessSnapshot: AppealReadinessSnapshot?
): Pair<ByteArray, List<String>> {
    val lines = mutableListOf<String>()
    lines.add("Audit Report Export")
    lines.add("===================")
    lines.add("")
    lines.add("Findings:")
    if (findings.isEmpty()) {
        lines.add("  (none)")
    } else {
        findings.forEach { finding ->
            lines.add("  [${finding.code}] ${finding.summaryEn}")
            if (finding.amountCents != null) {
                lines.add("    Amount: ${finding.amountCents} cents")
            }
        }
    }
    lines.add("")
    lines.add("Vault Links:")
    if (vaultLinks.isEmpty()) {
        lines.add("  (none)")
    } else {
        vaultLinks.forEach { link ->
            lines.add("  [${link.docId}] ${link.itemId} (primary=${link.isPrimary})")
        }
    }
    lines.add("")
    lines.add("Manifest Entries:")
    if (manifestEntries.isEmpty()) {
        lines.add("  (none)")
    } else {
        manifestEntries.forEach { entry ->
            lines.add("  ${entry.relativePath} → ${entry.sha256Hex.take(16)}…")
        }
    }
    lines.add("")
    lines.add("Summary:")
    lines.add("  Findings: ${findings.size}")
    if (readinessSnapshot != null) {
        lines.add("  Ready: ${readinessSnapshot.readyCount} / ${readinessSnapshot.requiredCount}")
        lines.add("  Progress: ${(readinessSnapshot.progressFraction * 100f).toInt()}%")
    } else {
        lines.add("  Progress: N/A")
    }
    lines.add("")
    lines.add("Engine: Keystone Health v13")

    val text = lines.joinToString("\n")
    val bytes = text.toByteArray(Charsets.UTF_8)
    return Pair(bytes, lines)
}

/** Serialize findings + metadata as MARKDOWN. */
fun serializeMarkdown(
    findings: List<AuditFindingRef>,
    vaultLinks: List<VaultChecklistLink>,
    manifestEntries: List<ManifestDigestEntry>,
    readinessSnapshot: AppealReadinessSnapshot?
): Pair<ByteArray, List<String>> {
    val lines = mutableListOf<String>()
    lines.add("# Audit Report Export")
    lines.add("")
    lines.add("## Findings")
    if (findings.isEmpty()) {
        lines.add("_None_")
    } else {
        findings.forEach { finding ->
            lines.add("### [${finding.code}] ${finding.summaryEn}")
            if (finding.amountCents != null) {
                lines.add("- **Amount:** ${finding.amountCents} cents")
            }
        }
    }
    lines.add("")
    lines.add("## Vault Links")
    if (vaultLinks.isEmpty()) {
        lines.add("_None_")
    } else {
        vaultLinks.forEach { link ->
            lines.add("- [${link.docId}] ${link.itemId} (primary=${link.isPrimary})")
        }
    }
    lines.add("")
    lines.add("## Manifest")
    if (manifestEntries.isEmpty()) {
        lines.add("_None_")
    } else {
        manifestEntries.forEach { entry ->
            lines.add("- `${entry.relativePath}` → `${entry.sha256Hex.take(16)}…`")
        }
    }
    lines.add("")
    lines.add("## Summary")
    lines.add("- Findings: ${findings.size}")
    if (readinessSnapshot != null) {
        lines.add("- Ready: ${readinessSnapshot.readyCount} / ${readinessSnapshot.requiredCount}")
        lines.add("- Progress: ${(readinessSnapshot.progressFraction * 100f).toInt()}%")
    } else {
        lines.add("- Progress: N/A")
    }
    lines.add("")
    lines.add("- Engine: Keystone Health v13")

    val text = lines.joinToString("\n")
    val bytes = text.toByteArray(Charsets.UTF_8)
    return Pair(bytes, lines)
}

/** Serialize findings + metadata as JSON. */
fun serializeJson(
    findings: List<AuditFindingRef>,
    vaultLinks: List<VaultChecklistLink>,
    manifestEntries: List<ManifestDigestEntry>,
    readinessSnapshot: AppealReadinessSnapshot?
): Pair<ByteArray, List<String>> {
    val lines = mutableListOf<String>()
    lines.add("""{"auditReportExport": """)
    lines.add("  """findings"""": """)
    lines.add("""[ """)
    findings.forEach { finding ->
        val findingJson = """"""".findingId to finding.code to finding.severity to finding.citation to finding.summaryEn to finding.summaryEs to find"{amountCents}" to find"amountCents": ${finding.amountCents?.let { it } ?: "null"}
"""
        lines.add(findingJson)
    }
    lines.add("""] """)
    lines.add("""]")
    val text = lines.joinToString("\n")
    val bytes = text.toByteArray(Charsets.UTF_8)
    val preview = listOf(text.take(40), text.takeLast(40))
    return Pair(bytes, preview)
}