package com.keystone.health.ui.v13

import java.security.MessageDigest
import java.time.Instant

enum class ExportFormat(val mimeType: String, val fileExtension: String) {
    TEXT("text/plain", "txt"),
    MARKDOWN("text/markdown", "md"),
    JSON("application/json", "json");
    fun label(language: V13Language): String = when (this) {
        TEXT -> if (language == V13Language.ES) "Texto" else "Text"
        MARKDOWN -> "Markdown"
        JSON -> "JSON"
    }
}

data class AuditFindingRef(val findingId: String, val code: String, val severity: String, val citation: String, val summaryEn: String, val summaryEs: String, val amountCents: Long? = null)
data class ManifestDigestEntry(val relativePath: String, val sha256Hex: String)
data class AppealReadinessSnapshot(val readyCount: Int, val requiredCount: Int, val progressFraction: Float)
fun AppealReadinessResult.toSnapshot(): AppealReadinessSnapshot = AppealReadinessSnapshot(completedCount, totalCount, if (totalCount > 0) completedCount.toFloat() / totalCount.toFloat() else 0f)
data class AuditReportBundle(val caseId: String, val generatedAtEpochSec: Long = Instant.now().epochSecond, val engineVersion: String = "Keystone Health v13", val findings: List<AuditFindingRef> = emptyList(), val vaultLinks: List<VaultChecklistLink> = emptyList(), val manifestEntries: List<ManifestDigestEntry> = emptyList(), val readinessSnapshot: AppealReadinessSnapshot? = null)
data class PreparedExportArtifact(val format: ExportFormat, val suggestedFileName: String, val mimeType: String, val byteLength: Long, val sha256Hex: String, val previewLines: List<String>, val serializedBytes: ByteArray)

fun buildExportArtifact(bundle: AuditReportBundle, format: ExportFormat, includeVaultLinks: Boolean = true, includeManifest: Boolean = true, includeReadiness: Boolean = true): PreparedExportArtifact {
    val sortedFindings = bundle.findings.sortedBy { it.findingId }
    val sortedVaultLinks = if (includeVaultLinks) bundle.vaultLinks.sortedBy { it.linkId } else emptyList()
    val sortedManifestEntries = if (includeManifest) bundle.manifestEntries.sortedBy { it.relativePath } else emptyList()
    val readinessSnapshot = if (includeReadiness) bundle.readinessSnapshot else null
    val (bytes, preview) = when (format) {
        ExportFormat.TEXT -> serializeText(sortedFindings, sortedVaultLinks, sortedManifestEntries, readinessSnapshot, bundle)
        ExportFormat.MARKDOWN -> serializeMarkdown(sortedFindings, sortedVaultLinks, sortedManifestEntries, readinessSnapshot, bundle)
        ExportFormat.JSON -> serializeJson(sortedFindings, sortedVaultLinks, sortedManifestEntries, readinessSnapshot, bundle)
    }
    val hex = MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it) }
    return PreparedExportArtifact(format, "${bundle.caseId}_audit_report.${format.fileExtension}", format.mimeType, bytes.size.toLong(), hex, preview, bytes)
}
private fun esc(s: String): String = buildString { for (c in s) when (c) { '\\' -> append("\\\\"); '"' -> append("\\\""); '\n' -> append("\\n"); '\r' -> append("\\r"); '\t' -> append("\\t"); else -> append(c) } }
private fun serializeText(findings: List<AuditFindingRef>, vaultLinks: List<VaultChecklistLink>, manifestEntries: List<ManifestDigestEntry>, readinessSnapshot: AppealReadinessSnapshot?, bundle: AuditReportBundle): Pair<ByteArray, List<String>> {
    val lines = mutableListOf("Audit Report Export","===================","Case: ${bundle.caseId}","","Findings:")
    if (findings.isEmpty()) lines += "  (none)" else findings.forEach { f -> lines += "  [${f.code}] ${f.summaryEn} (severity: ${f.severity})"; if (f.amountCents != null) lines += "    Amount: ${f.amountCents} cents" }
    lines += ""; lines += "Vault Links:"; if (vaultLinks.isEmpty()) lines += "  (none)" else vaultLinks.forEach { l -> lines += "  [${l.docId}] ${l.itemId} (primary=${l.isPrimary})" }
    lines += ""; lines += "Manifest Entries:"; if (manifestEntries.isEmpty()) lines += "  (none)" else manifestEntries.forEach { e -> lines += "  ${e.relativePath} -> ${e.sha256Hex.take(16)}..." }
    lines += ""; lines += "Summary:"; lines += "  Findings: ${findings.size}"
    if (readinessSnapshot != null) { lines += "  Ready: ${readinessSnapshot.readyCount} / ${readinessSnapshot.requiredCount}"; lines += "  Progress: ${(readinessSnapshot.progressFraction * 100f).toInt()}%" } else lines += "  Progress: N/A"
    lines += "Engine: ${bundle.engineVersion}"; return lines.joinToString("\n").toByteArray(Charsets.UTF_8) to lines
}
private fun serializeMarkdown(findings: List<AuditFindingRef>, vaultLinks: List<VaultChecklistLink>, manifestEntries: List<ManifestDigestEntry>, readinessSnapshot: AppealReadinessSnapshot?, bundle: AuditReportBundle): Pair<ByteArray, List<String>> {
    val lines = mutableListOf("# Audit Report Export","","- Case: `${bundle.caseId}`","","## Findings")
    if (findings.isEmpty()) lines += "_None_" else findings.forEach { f -> lines += "### [${f.code}] ${f.summaryEn} (severity: ${f.severity})"; if (f.amountCents != null) lines += "- Amount: ${f.amountCents} cents"; if (f.citation.isNotBlank()) lines += "- Citation: ${f.citation}" }
    lines += ""; lines += "## Vault Links"; if (vaultLinks.isEmpty()) lines += "_None_" else vaultLinks.forEach { l -> lines += "- `${l.docId}` / `${l.itemId}` (primary=${l.isPrimary})" }
    lines += ""; lines += "## Manifest"; if (manifestEntries.isEmpty()) lines += "_None_" else manifestEntries.forEach { e -> lines += "- `${e.relativePath}` -> `${e.sha256Hex.take(16)}...`" }
    lines += ""; lines += "## Summary"; lines += "- Findings: ${findings.size}"
    if (readinessSnapshot != null) { lines += "- Ready: ${readinessSnapshot.readyCount} / ${readinessSnapshot.requiredCount}"; lines += "- Progress: ${(readinessSnapshot.progressFraction * 100f).toInt()}%" } else lines += "- Progress: N/A"
    lines += "- Engine: ${bundle.engineVersion}"; return lines.joinToString("\n").toByteArray(Charsets.UTF_8) to lines
}
private fun serializeJson(findings: List<AuditFindingRef>, vaultLinks: List<VaultChecklistLink>, manifestEntries: List<ManifestDigestEntry>, readinessSnapshot: AppealReadinessSnapshot?, bundle: AuditReportBundle): Pair<ByteArray, List<String>> {
    val sb = StringBuilder(); sb.append("{\"caseId\":\"").append(esc(bundle.caseId)).append("\",\"engineVersion\":\"").append(esc(bundle.engineVersion)).append("\",\"generatedAtEpochSec\":").append(bundle.generatedAtEpochSec).append(",\"findings\":[")
    findings.forEachIndexed { i, f -> if (i > 0) sb.append(','); sb.append("{\"findingId\":\"").append(esc(f.findingId)).append("\",\"code\":\"").append(esc(f.code)).append("\",\"severity\":\"").append(esc(f.severity)).append("\",\"citation\":\"").append(esc(f.citation)).append("\",\"summaryEn\":\"").append(esc(f.summaryEn)).append("\",\"summaryEs\":\"").append(esc(f.summaryEs)).append("\",\"amountCents\":").append(f.amountCents?.toString() ?: "null").append('}') }
    sb.append("],\"vaultLinks\":["); vaultLinks.forEachIndexed { i, l -> if (i > 0) sb.append(','); sb.append("{\"docId\":\"").append(esc(l.docId)).append("\",\"itemId\":\"").append(esc(l.itemId)).append("\",\"isPrimary\":").append(l.isPrimary).append('}') }
    sb.append("],\"manifestEntries\":["); manifestEntries.forEachIndexed { i, e -> if (i > 0) sb.append(','); sb.append("{\"relativePath\":\"").append(esc(e.relativePath)).append("\",\"sha256Hex\":\"").append(esc(e.sha256Hex)).append("\"}") }
    sb.append("],\"readiness\":"); if (readinessSnapshot == null) sb.append("null") else sb.append("{\"readyCount\":").append(readinessSnapshot.readyCount).append(",\"requiredCount\":").append(readinessSnapshot.requiredCount).append(",\"progressFraction\":").append(readinessSnapshot.progressFraction).append('}')
    sb.append('}'); val text = sb.toString(); return text.toByteArray(Charsets.UTF_8) to text.lines()
}
