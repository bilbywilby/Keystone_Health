package com.antigem.disputes

import java.nio.charset.StandardCharsets

object CsvJsonExportTestSuite {

    private fun extractArtifactText(exportResult: Any): String {
        val bytesMethod = exportResult.javaClass.methods.firstOrNull {
            it.name == "toBytes" && it.parameterCount == 0
        }
        if (bytesMethod != null) {
            val raw = bytesMethod.invoke(exportResult)
            if (raw is ByteArray) {
                return String(raw, StandardCharsets.UTF_8)
            }
        }
        throw IllegalStateException("Unable to extract UTF-8 text from export result of type ${exportResult.javaClass.name}")
    }

    /**
     * Parses CSV text respecting RFC 4180 double-quoted fields, escaped quotes (""),
     * and embedded newlines inside quoted fields.
     */
    private fun parseRfc4180Csv(csv: String): List<List<String>> {
        val rows = mutableListOf<List<String>>()
        var currentRow = mutableListOf<String>()
        val field = StringBuilder()
        var inQuotes = false
        var i = 0

        while (i < csv.length) {
            val ch = csv[i]
            if (inQuotes) {
                if (ch == '"') {
                    if (i + 1 < csv.length && csv[i + 1] == '"') {
                        field.append('"')
                        i += 2
                    } else {
                        inQuotes = false
                        i++
                    }
                } else {
                    field.append(ch)
                    i++
                }
            } else {
                when (ch) {
                    '"' -> {
                        inQuotes = true
                        i++
                    }
                    ',' -> {
                        currentRow.add(field.toString())
                        field.setLength(0)
                        i++
                    }
                    '\r' -> {
                        currentRow.add(field.toString())
                        field.setLength(0)
                        rows.add(currentRow)
                        currentRow = mutableListOf()
                        i += if (i + 1 < csv.length && csv[i + 1] == '\n') 2 else 1
                    }
                    '\n' -> {
                        currentRow.add(field.toString())
                        field.setLength(0)
                        rows.add(currentRow)
                        currentRow = mutableListOf()
                        i++
                    }
                    else -> {
                        field.append(ch)
                        i++
                    }
                }
            }
        }

        assertTrue(!inQuotes, "Unterminated quoted field in CSV output")
        if (field.isNotEmpty() || currentRow.isNotEmpty()) {
            currentRow.add(field.toString())
            rows.add(currentRow)
        }
        return rows
    }

    fun testCsvRfc4180AndFormulaNeutralization() {
        // TPL-02 placeholder keys are reused so each tricky value reaches the CSV.
        val trickyFields = mapOf(
            "PATIENT_FULL_NAME" to "Smith, Jane, MD",
            "PROVIDER_NAME" to "Quoted \"Provider\" LLC",
            "CARC_RARC_NOTES" to "Line 1\nLine 2\r\nLine 3",
            "PLAN_NAME" to "=SUM(A1:A10)",
            "MEMBER_ID" to "+cmd|'/C calc'!A0",
            "BILLED_COST_SHARE_USD" to "-123.45",
            "RECIPIENT_CONTACT_OR_TEAM" to "@SUM(1+1)",
        )

        val csvExport = DisputeExporter.export(
            "TPL-02", sampleTpl02Values() + trickyFields, TemplateLocale.EN, ExportFormat.CSV,
        )
        val csvText = extractArtifactText(csvExport)
        assertTrue(csvText.isNotBlank(), "CSV output must not be blank")

        assertTrue(
            csvText.contains("\"Smith, Jane, MD\""),
            "Expected comma-containing value to be quoted in CSV",
        )
        assertTrue(
            csvText.contains("\"Quoted \"\"Provider\"\" LLC\""),
            "Expected quotes to be doubled inside quoted CSV field",
        )

        val parsedRows = parseRfc4180Csv(csvText)
        assertTrue(parsedRows.size >= 2, "Expected header row plus data rows in CSV")
        assertEquals(listOf("placeholder", "value"), parsedRows.first(), "Expected 'placeholder,value' header")

        val rowMap = parsedRows.drop(1)
            .filter { it.size >= 2 }
            .associate { it[0] to it[1] }

        assertEquals("Smith, Jane, MD", rowMap["PATIENT_FULL_NAME"], "Comma value should round-trip cleanly")
        assertEquals("Quoted \"Provider\" LLC", rowMap["PROVIDER_NAME"], "Quoted value should round-trip cleanly")
        assertTrue(
            rowMap["CARC_RARC_NOTES"]?.contains("Line 2") == true &&
                rowMap["CARC_RARC_NOTES"]?.contains("Line 3") == true,
            "Multiline CSV field should preserve embedded lines",
        )

        val formulaTriggers = setOf('=', '+', '-', '@', '\t', '\r')
        for ((key, rawValue) in trickyFields) {
            val cell = rowMap[key]
            assertTrue(cell != null && cell.isNotEmpty(), "Missing CSV row for $key")
            val firstChar = cell!!.first()
            assertTrue(
                firstChar !in formulaTriggers,
                "Spreadsheet formula trigger '$firstChar' was not neutralized in $key: '$cell' (input was '$rawValue')",
            )
        }
    }

    fun testJsonControlCharsAndUnicodeEscaping() {
        val controlAndUnicodeFields = mapOf(
            "RECIPIENT_NAME" to "A\u0007B\tC\nD\rE",
            "PLAN_NAME" to "X\u0000Y\u000BZ\u000CW",
            "PROVIDER_NAME" to "C:\\path\\to\\\"file\"",
            "PATIENT_FULL_NAME" to "José María Núñez — ¿Atención preventiva?",
        )

        val jsonExport = DisputeExporter.export(
            "TPL-02", sampleTpl02Values() + controlAndUnicodeFields, TemplateLocale.ES, ExportFormat.JSON,
        )
        val jsonText = extractArtifactText(jsonExport).trim()
        assertTrue(jsonText.startsWith("{"), "JSON output should start with '{'")
        assertTrue(jsonText.endsWith("}"), "JSON output should end with '}'")

        var braceDepth = 0
        var inString = false
        var escaped = false
        for (ch in jsonText) {
            if (escaped) {
                escaped = false
                continue
            }
            if (ch == '\\' && inString) {
                escaped = true
                continue
            }
            if (ch == '"') {
                inString = !inString
                continue
            }
            if (!inString) {
                if (ch == '{') braceDepth++
                if (ch == '}') braceDepth--
                assertTrue(braceDepth >= 0, "Unmatched '}' in JSON output")
            }
        }
        assertEquals(0, braceDepth, "Unbalanced '{}' braces in JSON output")

        val hasRawControlChar = jsonText.any { it.code in 0x00..0x1F }
        assertTrue(!hasRawControlChar, "JSON output contains raw unescaped ASCII control characters (0x00-0x1F)")

        assertTrue(jsonText.contains("\\\\"), "Expected escaped backslash '\\\\' in JSON output")
        assertTrue(jsonText.contains("\\\""), "Expected escaped quote '\\\"' in JSON output")

        val hasSpanishLiteralOrUnicodeEscape =
            jsonText.contains("José") ||
                jsonText.contains("Núñez") ||
                Regex("\\\\u[0-9a-fA-F]{4}").containsMatchIn(jsonText)
        assertTrue(
            hasSpanishLiteralOrUnicodeEscape,
            "Expected Spanish characters or \\uXXXX Unicode escapes in JSON output",
        )
    }

    fun runAll() {
        testCsvRfc4180AndFormulaNeutralization()
        testJsonControlCharsAndUnicodeEscaping()
        println("OK: CsvJsonExportTestSuite passed.")
    }
}

fun main() {
    CsvJsonExportTestSuite.runAll()
}
