package com.antigem.disputes

import java.nio.charset.StandardCharsets
import java.util.regex.Pattern

object PdfExportAuditTestSuite {

    private data class XrefEntry(
        val objectNumber: Int,
        val byteOffset: Long,
        val generation: Int,
        val status: Char
    )

    private fun extractPdfBytes(exportResult: Any): ByteArray {
        // ExportArtifact exposes toBytes(); keep this aligned with that type.
        val bytesMethod = exportResult.javaClass.methods.firstOrNull {
            it.name == "toBytes" && it.parameterCount == 0
        }
        if (bytesMethod != null) {
            val raw = bytesMethod.invoke(exportResult)
            if (raw is ByteArray) return raw
        }
        throw IllegalStateException("Unable to extract ByteArray from export result of type ${exportResult.javaClass.name}")
    }

    private fun indexOfBytes(haystack: ByteArray, needle: ByteArray, startIndex: Int = 0): Int {
        if (needle.isEmpty()) return startIndex
        var i = maxOf(0, startIndex)
        while (i <= haystack.size - needle.size) {
            var matched = true
            for (j in needle.indices) {
                if (haystack[i + j] != needle[j]) {
                    matched = false
                    break
                }
            }
            if (matched) return i
            i++
        }
        return -1
    }

    private fun parseXrefEntries(latin1Text: String): List<XrefEntry> {
        val xrefIndex = latin1Text.indexOf("\nxref")
            .takeIf { it >= 0 } ?: latin1Text.indexOf("xref")
        assertTrue(xrefIndex >= 0, "Missing xref table in PDF")

        val trailerIndex = latin1Text.indexOf("trailer", xrefIndex)
        assertTrue(trailerIndex > xrefIndex, "Missing trailer after xref table")

        val xrefSection = latin1Text.substring(xrefIndex, trailerIndex)
        val lines = xrefSection.lines().map { it.trimEnd('\r') }.filter { it.isNotBlank() }

        val entries = mutableListOf<XrefEntry>()
        var currentStartObj = -1
        var remainingInSubsection = 0

        for (line in lines) {
            if (line == "xref") continue

            val headerParts = line.trim().split(Regex("\\s+"))
            if (remainingInSubsection == 0 && headerParts.size == 2 &&
                headerParts[0].all { it.isDigit() } && headerParts[1].all { it.isDigit() }
            ) {
                currentStartObj = headerParts[0].toInt()
                remainingInSubsection = headerParts[1].toInt()
                continue
            }

            if (remainingInSubsection > 0) {
                val entryMatch = Regex("^(\\d{10})\\s+(\\d{5})\\s+([nf])\\s*$").matchEntire(line.trim())
                assertTrue(entryMatch != null, "Malformed xref entry line: '$line'")
                val m = entryMatch!!
                entries.add(
                    XrefEntry(
                        objectNumber = currentStartObj,
                        byteOffset = m.groupValues[1].toLong(),
                        generation = m.groupValues[2].toInt(),
                        status = m.groupValues[3][0]
                    )
                )
                currentStartObj++
                remainingInSubsection--
            }
        }

        assertTrue(entries.isNotEmpty(), "Expected at least one xref entry")
        return entries
    }

    fun testPdfHeaderXrefAndEofOffsets(pdfBytes: ByteArray) {
        val latin1 = String(pdfBytes, StandardCharsets.ISO_8859_1)
        assertTrue(latin1.startsWith("%PDF-1.4"), "Expected PDF 1.4 header, got: ${latin1.take(16)}")
        assertTrue(latin1.trimEnd().endsWith("%%EOF"), "Expected %%EOF at end of PDF")

        val startXrefIdx = latin1.lastIndexOf("startxref")
        assertTrue(startXrefIdx >= 0, "Missing startxref keyword")

        val afterStartXref = latin1.substring(startXrefIdx + "startxref".length).trim()
        val xrefOffsetStr = afterStartXref.takeWhile { it.isDigit() }
        assertTrue(xrefOffsetStr.isNotEmpty(), "Missing numeric offset after startxref")
        val declaredXrefOffset = xrefOffsetStr.toLong()

        // Fix: "xref" also occurs inside "startxref", so the last plain occurrence
        // is never the table. Search for the table marker preceded by a newline.
        val tableMarker = "\nxref".toByteArray(StandardCharsets.ISO_8859_1)
        val tableIdx = indexOfBytes(pdfBytes, tableMarker)
        assertTrue(tableIdx >= 0, "Missing xref table marker")
        val actualXrefOffset = (tableIdx + 1).toLong()
        assertEquals(actualXrefOffset, declaredXrefOffset, "startxref offset must match actual xref byte offset")

        val entries = parseXrefEntries(latin1)
        for (entry in entries) {
            if (entry.status == 'n' && entry.objectNumber > 0) {
                val offset = entry.byteOffset.toInt()
                assertTrue(
                    offset >= 0 && offset < pdfBytes.size,
                    "Object ${entry.objectNumber} offset $offset out of bounds (size=${pdfBytes.size})"
                )
                val sliceEnd = minOf(pdfBytes.size, offset + 32)
                val atOffset = String(pdfBytes, offset, sliceEnd - offset, StandardCharsets.ISO_8859_1)
                val expectedPrefix = "${entry.objectNumber} ${entry.generation} obj"
                assertTrue(
                    atOffset.startsWith(expectedPrefix),
                    "At offset $offset expected '$expectedPrefix', found '${atOffset.lines().firstOrNull()}'"
                )
            }
        }
    }

    fun testStreamLengthsMatchByteCounts(pdfBytes: ByteArray) {
        val streamMarker = "stream".toByteArray(StandardCharsets.ISO_8859_1)
        val endStreamMarker = "endstream".toByteArray(StandardCharsets.ISO_8859_1)
        val latin1 = String(pdfBytes, StandardCharsets.ISO_8859_1)

        var searchPos = 0
        var streamCount = 0

        while (true) {
            val streamKwPos = indexOfBytes(pdfBytes, streamMarker, searchPos)
            if (streamKwPos < 0) break

            // Ensure token boundary before 'stream' (skip "endstream").
            val prevByte = if (streamKwPos > 0) pdfBytes[streamKwPos - 1].toInt() and 0xFF else -1
            val isTokenStart = streamKwPos == 0 || prevByte == '\n'.code || prevByte == '\r'.code || prevByte == ' '.code
            if (!isTokenStart) {
                searchPos = streamKwPos + streamMarker.size
                continue
            }

            // Advance past 'stream' and a single EOL (\r\n, \n or \r).
            var dataStart = streamKwPos + streamMarker.size
            if (dataStart < pdfBytes.size && pdfBytes[dataStart] == '\r'.code.toByte()) {
                dataStart++
                if (dataStart < pdfBytes.size && pdfBytes[dataStart] == '\n'.code.toByte()) dataStart++
            } else if (dataStart < pdfBytes.size && pdfBytes[dataStart] == '\n'.code.toByte()) {
                dataStart++
            }

            val endStreamPos = indexOfBytes(pdfBytes, endStreamMarker, dataStart)
            assertTrue(endStreamPos >= dataStart, "Stream starting at $dataStart missing endstream")

            // Trim the trailing EOL right before endstream.
            var dataEnd = endStreamPos
            if (dataEnd > dataStart && pdfBytes[dataEnd - 1] == '\n'.code.toByte()) {
                dataEnd--
                if (dataEnd > dataStart && pdfBytes[dataEnd - 1] == '\r'.code.toByte()) dataEnd--
            } else if (dataEnd > dataStart && pdfBytes[dataEnd - 1] == '\r'.code.toByte()) {
                dataEnd--
            }

            val actualStreamBytes = dataEnd - dataStart

            // Nearest '/Length <number>' preceding this stream.
            val precedingSlice = latin1.substring(maxOf(0, streamKwPos - 256), streamKwPos)
            val lengthMatcher = Pattern.compile("/Length\\s+(\\d+)").matcher(precedingSlice)
            var declaredLength: Int? = null
            while (lengthMatcher.find()) {
                declaredLength = lengthMatcher.group(1).toInt()
            }
            assertTrue(declaredLength != null, "Missing /Length before stream at $streamKwPos")
            assertEquals(
                declaredLength!!,
                actualStreamBytes,
                "Stream /Length mismatch: declared=$declaredLength, actualBytes=$actualStreamBytes"
            )

            streamCount++
            searchPos = endStreamPos + endStreamMarker.size
        }

        assertTrue(streamCount > 0, "Expected at least one PDF stream object")
    }

    fun testLiteralEscapingAndSpanishCharacters(pdfBytes: ByteArray) {
        val latin1 = String(pdfBytes, StandardCharsets.ISO_8859_1)

        val hasEscapedOpenParen = latin1.contains("\\(")
        val hasEscapedCloseParen = latin1.contains("\\)")
        val hasEscapedBackslash = latin1.contains("\\\\")
        assertTrue(hasEscapedOpenParen, "Expected escaped '(' as '\\(' in PDF content stream")
        assertTrue(hasEscapedCloseParen, "Expected escaped ')' as '\\)' in PDF content stream")
        assertTrue(hasEscapedBackslash, "Expected escaped '\\' as '\\\\' in PDF content stream")

        val literalParenRegex = Regex("\\((?:\\\\.|[^\\\\()])*\\)")
        val tokens = literalParenRegex.findAll(latin1).map { it.value }.toList()
        assertTrue(tokens.isNotEmpty(), "Expected PDF literal string tokens '(...)'")

        // No raw UTF-8 lead byte for non-ASCII: WinAnsi/ISO-8859-1 is single-byte.
        val rawUtf8C3Present = indexOfBytes(pdfBytes, byteArrayOf(0xC3.toByte())) >= 0
        assertTrue(
            !rawUtf8C3Present,
            "Found raw UTF-8 0xC3 byte in single-byte PDF stream; Spanish characters should use WinAnsi/ISO-8859-1 or escape sequences"
        )

        val spanishSamples = listOf("á", "é", "í", "ó", "ú", "ñ", "¿", "¡")
        val matchedCount = spanishSamples.count { latin1.contains(it) }
        assertTrue(
            matchedCount >= 4,
            "Expected Spanish accented characters in rendered PDF text, matched only $matchedCount of ${spanishSamples.size}"
        )
    }

    fun runAll() {
        val spanishFieldOverrides = mapOf(
            "PATIENT_FULL_NAME" to "José María Núñez-Peña (Afiliado #90210 \\ Test)",
            "PROVIDER_NAME" to "Clínica Médica del Valle (CPT 99214)",
            "CLAIM_OR_ACCOUNT_ID" to "CLM-2026-ES-0042",
            "CARC_RARC_NOTES" to "¿Por qué se aplicó coseguro a atención preventiva? ¡Revisar!",
        )

        val rawExport = DisputeExporter.export(
            templateId = "TPL-02",
            values = sampleTpl02Values() + spanishFieldOverrides,
            locale = TemplateLocale.ES,
            format = ExportFormat.PDF,
        )

        val pdfBytes = extractPdfBytes(rawExport)
        testPdfHeaderXrefAndEofOffsets(pdfBytes)
        testStreamLengthsMatchByteCounts(pdfBytes)
        testLiteralEscapingAndSpanishCharacters(pdfBytes)

        println("OK: PdfExportAuditTestSuite passed.")
    }
}

fun main() {
    PdfExportAuditTestSuite.runAll()
}
