package com.keystone.health.ui.v13

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test

class AuditReportExportModelsTest {

    @Test
    fun exportFormat_labels() {
        assertEquals("text/plain", ExportFormat.TEXT.mimeType)
        assertEquals("txt", ExportFormat.TEXT.fileExtension)
        assertEquals("text/markdown", ExportFormat.MARKDOWN.mimeType)
        assertEquals("md", ExportFormat.MARKDOWN.fileExtension)
        assertEquals("application/json", ExportFormat.JSON.mimeType)
        assertEquals("json", ExportFormat.JSON.fileExtension)
    }

    @Test
    fun buildExportArtifact_text_deterministic() {
        val bundle = AuditReportBundle(
            caseId = "CASE-001",
            findings = listOf(
                AuditFindingRef(
                    findingId = "finding-1",
                    code = "EOB-001",
                    severity = "high",
                    citation = "42 U.S.C. § 1395x",
                    summaryEn = "Sample EOB finding",
                    summaryEs = "Hallazgo de EOB de muestra",
                    amountCents = 12345L
                )
            ),
            vaultLinks = emptyList(),
            manifestEntries = emptyList(),
            readinessSnapshot = null
        )

        val artifact = buildExportArtifact(bundle, ExportFormat.TEXT)
        val expectedText = """
|Audit Report Export
|===================
|Case: CASE-001
|
|Findings:
|  [EOB-001] Sample EOB finding (severity: high)
|    Amount: 12345 cents
|
|Vault Links:
|  (none)
|
|Manifest Entries:
|  (none)
|
|Summary:
|  Findings: 1
|  Progress: N/A
|Engine: Keystone Health v13
""".trimMargin()
        assertEquals(expectedText, String(artifact.serializedBytes))
        assertEquals(64, artifact.sha256Hex.length)
        assertEquals(artifact.serializedBytes.size.toLong(), artifact.byteLength)
    }

    @Test
    fun buildExportArtifact_json_deterministic() {
        val bundle = AuditReportBundle(
            caseId = "CASE-002",
            findings = listOf(
                AuditFindingRef(
                    findingId = "finding-1",
                    code = "EOB-001",
                    severity = "high",
                    citation = "42 U.S.C. § 1395x",
                    summaryEn = "Sample EOB finding",
                    summaryEs = "Hallazgo de EOB de muestra",
                    amountCents = 12345L
                )
            ),
            vaultLinks = emptyList(),
            manifestEntries = emptyList(),
            readinessSnapshot = null
        )

        val artifact = buildExportArtifact(bundle, ExportFormat.JSON)
        assertNotNull(artifact.serializedBytes)
        assertTrue(artifact.sha256Hex.length == 64)
        assertTrue(artifact.byteLength > 0)
    }

    @Test
    fun buildExportArtifact_differentFormats_differentDigests() {
        val bundle = AuditReportBundle(
            caseId = "CASE-003",
            findings = emptyList(),
            vaultLinks = emptyList(),
            manifestEntries = emptyList(),
            readinessSnapshot = null
        )

        val textArtifact = buildExportArtifact(bundle, ExportFormat.TEXT)
        val jsonArtifact = buildExportArtifact(bundle, ExportFormat.JSON)

        assertNotEquals(textArtifact.sha256Hex, jsonArtifact.sha256Hex)
        assertNotEquals(textArtifact.byteLength, jsonArtifact.byteLength)
    }

    @Test
    fun buildExportArtifact_singleBitChange_changesDigest() {
        val bundle = AuditReportBundle(
            caseId = "CASE-004",
            findings = listOf(
                AuditFindingRef(
                    findingId = "finding-1",
                    code = "EOB-001",
                    severity = "high",
                    citation = "42 U.S.C. § 1395x",
                    summaryEn = "Sample EOB finding",
                    summaryEs = "Hallazgo de EOB de muestra",
                    amountCents = 12345L
                )
            ),
            vaultLinks = emptyList(),
            manifestEntries = emptyList(),
            readinessSnapshot = null
        )

        val artifact1 = buildExportArtifact(bundle, ExportFormat.TEXT)
        // Modify a single bit in the findings
        val modifiedFinding = AuditFindingRef(
            findingId = "finding-1",
            code = "EOB-001",
            severity = "medium",  // changed
            citation = "42 U.S.C. § 1395x",
            summaryEn = "Sample EOB finding",
            summaryEs = "Hallazgo de EOB de muestra",
            amountCents = 12345L
        )
        val bundleModified = bundle.copy(findings = listOf(modifiedFinding))
        val artifact2 = buildExportArtifact(bundleModified, ExportFormat.TEXT)

        assertNotEquals(artifact1.sha256Hex, artifact2.sha256Hex)
    }
}