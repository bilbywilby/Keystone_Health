package com.antigem.disputes

object ExportFormatsTestSuite {
    private fun export(format: ExportFormat, values: Map<String, String> = sampleTpl02Values()): ExportArtifact =
        DisputeExporter.export("TPL-02", values, TemplateLocale.EN, format)

    fun testEveryFormatIsProducedWithItsMetadata() {
        for (format in ExportFormat.entries) {
            val artifact = export(format)
            assertTrue(artifact.fileName.startsWith("tpl-02-en."), "${format.name}: file name prefix")
            assertTrue(artifact.fileName.endsWith(".${format.extension}"), "${format.name}: extension")
            assertEquals(format.mimeType, artifact.mimeType, "${format.name}: mime type")
            assertTrue(artifact.content.isNotBlank(), "${format.name}: non-empty content")
            assertTrue(artifact.toBytes().isNotEmpty(), "${format.name}: non-empty bytes")
        }
        assertEquals(5, ExportFormat.entries.size, "five export formats")
    }

    fun testPdfIsStructurallyValid() {
        val pdf = export(ExportFormat.PDF).content
        assertTrue(pdf.startsWith("%PDF-1.4"), "PDF header")
        assertTrue(pdf.trimEnd().endsWith("%%EOF"), "PDF ends with %%EOF")
        assertTrue("xref" in pdf, "PDF has an xref table")
        assertTrue("trailer" in pdf, "PDF has a trailer")
        assertTrue("/Type /Catalog" in pdf, "PDF has a catalog")
        assertTrue("CLM-2026-99104" in pdf, "PDF draws the claim id")
        // xref offsets must point at real object headers
        val lines = pdf.lines()
        val xrefIndex = lines.indexOfFirst { it == "xref" }
        assertTrue(xrefIndex > 0, "xref found")
        val entries = lines.subList(xrefIndex + 3, lines.indexOf("trailer"))
        assertTrue(entries.isNotEmpty(), "xref has entries")
        for (entry in entries) {
            val offset = entry.substring(0, 10).trim().toInt()
            val rest = pdf.substring(offset)
            assertTrue(
                Regex("""^\d+ 0 obj""").containsMatchIn(rest),
                "xref offset $offset points at an object header (found: ${rest.take(12).replace("\n", "\\n")})"
            )
        }
    }

    fun testCsvHeaderAndRfc4180Quoting() {
        val values = sampleTpl02Values().apply {
            this["CARC_RARC_NOTES"] = "PR-1 deductible applied, review required"
        }
        val csv = export(ExportFormat.CSV, values).content
        assertTrue(csv.startsWith("placeholder,value\r\n"), "CSV header with CRLF")
        assertTrue("\"PR-1 deductible applied, review required\"" in csv, "CSV quotes values with commas")
        assertTrue("CLAIM_OR_ACCOUNT_ID,CLM-2026-99104" in csv, "CSV row for claim id")
    }

    fun testPdfUsesWinAnsiForSpanishDiacritics() {
        val values = sampleTpl02Values().apply {
            this["PATIENT_FULL_NAME"] = "José Núñez"
            this["CARC_RARC_NOTES"] = "“Deducible” aplicado – revisión ¿pendiente?"
        }
        val pdf = DisputeExporter.export("TPL-02", values, TemplateLocale.ES, ExportFormat.PDF).content
        assertTrue("/Encoding /WinAnsiEncoding" in pdf, "font declares WinAnsiEncoding")
        assertTrue("\u00F1" in pdf, "ñ is a single WinAnsi byte (U+00F1)")
        assertTrue("\u00E9" in pdf, "é is a single WinAnsi byte (U+00E9)")
        assertTrue("\u00BF" in pdf, "¿ is a single WinAnsi byte (U+00BF)")
        assertTrue("\u00C3\u00B1" !in pdf, "no raw UTF-8 mojibake (Ã±)")
        assertTrue("\"Deducible\"" in pdf, "curly quotes normalized to straight quotes")
        assertTrue("aplicado - revisi" in pdf, "en dash normalized to hyphen")
    }

    fun testPdfLengthAndXrefRecordsAreByteAccurate() {
        val pdf = export(ExportFormat.PDF).content
        val bytes = pdf.toByteArray(Charsets.ISO_8859_1)
        assertEquals(pdf.length, bytes.size, "ISO-8859-1 content is one byte per char")

        val streamRegex = Regex("""/Length (\d+) >>\nstream\n(.*?)\nendstream""", RegexOption.DOT_MATCHES_ALL)
        val matches = streamRegex.findAll(pdf).toList()
        assertTrue(matches.isNotEmpty(), "streams found")
        for (m in matches) {
            val declared = m.groupValues[1].toInt()
            val actual = m.groupValues[2].toByteArray(Charsets.ISO_8859_1).size
            assertEquals(actual, declared, "/Length matches exact stream byte count")
        }

        val xrefIndex = pdf.indexOf("xref\n")
        assertTrue(xrefIndex > 0, "xref present")
        val startxrefValue = Regex("""startxref\n(\d+)""").find(pdf)!!.groupValues[1].toInt()
        assertEquals(xrefIndex, startxrefValue, "startxref points at the xref keyword")

        val xrefBlock = pdf.substring(xrefIndex).lines()
        val trailerIndex = xrefBlock.indexOf("trailer")
        val entries = xrefBlock.subList(2, trailerIndex)
        assertEquals("0000000000 65535 f ", entries.first(), "free entry")
        for (entry in entries.drop(1)) {
            assertEquals(20, entry.length + 1, "xref entry is a 20-byte record")
            val offset = entry.substring(0, 10).trim().toInt()
            assertTrue(
                Regex("""^\d+ 0 obj""").containsMatchIn(pdf.substring(offset)),
                "xref offset $offset points at an object header",
            )
        }
    }

    fun testCsvGuardsFormulaInjectionAndUsesCrlf() {
        val values = sampleTpl02Values().apply {
            this["CARC_RARC_NOTES"] = "=SUM(A1:A2)"
            this["PLAN_NAME"] = "@malicious"
        }
        val csv = export(ExportFormat.CSV, values).content
        assertTrue("'=SUM(A1:A2)" in csv, "formula cell neutralized with a leading quote")
        assertTrue("'@malicious" in csv, "at-sign cell neutralized")
        assertTrue(csv.endsWith("\r\n"), "file ends with CRLF")
        assertTrue(!Regex("(?<!\r)\n").containsMatchIn(csv), "no bare LF line endings")
    }

    fun testJsonEscapesSurrogatesControlCharsAndIsDeterministic() {
        val values = sampleTpl02Values().apply {
            this["PLAN_NAME"] = "Plan 😀 \u0001 end"
        }
        val json = export(ExportFormat.JSON, values).content
        assertTrue("\\uD83D\\uDE00" in json, "non-BMP emoji escaped as a surrogate pair")
        assertTrue("\\u0001" in json, "control character escaped")
        val again = export(ExportFormat.JSON, values).content
        assertEquals(json, again, "JSON output is deterministic")
        val keyOrder = Regex("\"([A-Z0-9_]+)\":\"").findAll(json).map { it.groupValues[1] }.toList()
        assertEquals(keyOrder.sorted(), keyOrder, "field keys are emitted in sorted order")
    }

    fun testIncompleteExportIsBlockedUnlessExplicitlyAllowed() {
        val incomplete = sampleTpl02Values().apply { remove("CLAIM_OR_ACCOUNT_ID") }
        assertThrowsIllegalState("export blocks incomplete letter") {
            DisputeExporter.export("TPL-02", incomplete, TemplateLocale.EN, ExportFormat.PDF)
        }
        assertThrowsIllegalState("exportAll blocks incomplete letter") {
            DisputeExporter.exportAll("TPL-02", incomplete, TemplateLocale.EN)
        }
        val allowed = DisputeExporter.export(
            "TPL-02", incomplete, TemplateLocale.EN, ExportFormat.TXT, allowIncomplete = true,
        )
        assertTrue(!allowed.ready, "artifact is explicitly marked not ready")
        assertTrue("{{CLAIM_OR_ACCOUNT_ID}}" in allowed.content, "unresolved token stays visible")
    }

    fun testJsonIsWellFormedAndEscaped() {
        val values = sampleTpl02Values().apply {
            this["RECIPIENT_NAME"] = "Keystone \"Commercial\" Health"
        }
        val json = export(ExportFormat.JSON, values).content
        assertTrue(json.startsWith("{") && json.endsWith("}"), "JSON object braces")
        assertTrue("\"templateId\":\"TPL-02\"" in json, "JSON template id")
        assertTrue("\"locale\":\"en\"" in json, "JSON locale")
        assertTrue("Keystone \\\"Commercial\\\" Health" in json, "JSON escapes quotes")
        assertTrue("\"renderedText\":\"" in json, "JSON rendered text field")
        var depth = 0
        var inString = false
        var escaped = false
        for (c in json) {
            when {
                escaped -> escaped = false
                inString && c == '\\' -> escaped = true
                c == '"' -> inString = !inString
                !inString && c == '{' -> depth++
                !inString && c == '}' -> depth--
            }
        }
        assertEquals(0, depth, "balanced JSON braces")
        assertTrue(!inString, "JSON strings are closed")
    }

    fun testTxtAndMarkdownCarryTheRenderedLetter() {
        val txt = export(ExportFormat.TXT).content
        val md = export(ExportFormat.MD).content
        for ((label, content) in listOf("txt" to txt, "md" to md)) {
            assertTrue("CLM-2026-99104" in content, "$label contains claim id")
            assertTrue("Jordan Rivera" in content, "$label contains patient name")
            assertTrue("{{" !in content, "$label has no remaining tokens")
        }
        assertTrue("# Improper Cost-Sharing" in md, "markdown heading")
        assertTrue("`TPL-02`" in md, "markdown template id")
    }

    fun runAll(): Int {
        val tests = listOf(
            ::testEveryFormatIsProducedWithItsMetadata,
            ::testPdfIsStructurallyValid,
            ::testCsvHeaderAndRfc4180Quoting,
            ::testPdfUsesWinAnsiForSpanishDiacritics,
            ::testPdfLengthAndXrefRecordsAreByteAccurate,
            ::testCsvGuardsFormulaInjectionAndUsesCrlf,
            ::testJsonEscapesSurrogatesControlCharsAndIsDeterministic,
            ::testIncompleteExportIsBlockedUnlessExplicitlyAllowed,
            ::testJsonIsWellFormedAndEscaped,
            ::testTxtAndMarkdownCarryTheRenderedLetter,
        )
        tests.forEach { it.invoke() }
        return tests.size
    }
}

fun main() {
    val count = ExportFormatsTestSuite.runAll()
    println("OK: $count export format test groups passed.")
}
