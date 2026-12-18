package com.antigem.disputes

import java.io.ByteArrayOutputStream
import java.nio.charset.StandardCharsets

enum class ExportFormat(
    val extension: String,
    val mimeType: String,
) {
    PDF("pdf", "application/pdf"),
    CSV("csv", "text/csv"),
    TXT("txt", "text/plain"),
    MD("md", "text/markdown"),
    JSON("json", "application/json"),
}

data class ExportArtifact(
    val format: ExportFormat,
    val fileName: String,
    val mimeType: String,
    val content: String,
    val ready: Boolean = true,
) {
    init {
        require(fileName.isNotBlank()) { "Export file name must not be blank" }
        require(content.isNotEmpty()) { "Export content must not be empty" }
    }

    fun toBytes(): ByteArray =
        content.toByteArray(
            if (format == ExportFormat.PDF) StandardCharsets.ISO_8859_1 else StandardCharsets.UTF_8
        )
}

object DisputeExporter {
    /**
     * Renders one export format.
     *
     * The letter is gated on [evaluateExportReadiness]: an incomplete letter
     * throws [IllegalStateException] unless [allowIncomplete] is true, in which
     * case the artifact is returned with [ExportArtifact.ready] = false so a
     * caller can never ship it silently.
     */
    fun export(
        templateId: String,
        values: Map<String, String>,
        locale: TemplateLocale = TemplateLocale.EN,
        format: ExportFormat,
        allowIncomplete: Boolean = false,
    ): ExportArtifact {
        val template = DisputeTemplateRegistry.get(templateId, locale)
        val confirmed = values.keys.filter { it.trim().uppercase().startsWith("ENCLOSURE_") }.toSet()
        val readiness = evaluateExportReadiness(templateId, values, locale, confirmed)
        if (!readiness.ready && !allowIncomplete) {
            val reasons = buildList {
                if (readiness.missingOrBlankPlaceholders.isNotEmpty()) {
                    add("missing/blank placeholders: ${readiness.missingOrBlankPlaceholders.joinToString(", ")}")
                }
                if (readiness.remainingTokens.isNotEmpty()) {
                    add("remaining tokens: ${readiness.remainingTokens.joinToString(", ")}")
                }
                if (readiness.missingEnclosures.isNotEmpty()) {
                    add("missing enclosures: ${readiness.missingEnclosures.joinToString(", ")}")
                }
            }
            throw IllegalStateException(
                "Export blocked for $templateId (${locale.code}): ${reasons.joinToString("; ")}"
            )
        }
        val nonBlank = values.filterValues { !it.isNullOrBlank() }
        val rendered = readiness.renderedText ?: template.render(nonBlank, strict = false)
        val base = "${template.id.lowercase()}-${locale.code}"

        val content = when (format) {
            ExportFormat.TXT -> renderTxt(template, rendered)
            ExportFormat.MD -> renderMarkdown(template, rendered)
            ExportFormat.CSV -> renderCsv(template, values)
            ExportFormat.JSON -> renderJson(template, values, rendered)
            ExportFormat.PDF -> renderPdf(template, rendered)
        }
        return ExportArtifact(format, "$base.${format.extension}", format.mimeType, content, readiness.ready)
    }

    fun exportAll(
        templateId: String,
        values: Map<String, String>,
        locale: TemplateLocale = TemplateLocale.EN,
        allowIncomplete: Boolean = false,
    ): List<ExportArtifact> =
        ExportFormat.entries.map { export(templateId, values, locale, it, allowIncomplete) }

    // -- text formats ------------------------------------------------------

    private fun renderTxt(template: DisputeTemplate, rendered: String): String = buildString {
        appendLine(template.title)
        appendLine("Template: ${template.id} (${template.locale.code})")
        appendLine("=".repeat(60))
        appendLine()
        append(rendered)
        appendLine()
    }

    private fun renderMarkdown(template: DisputeTemplate, rendered: String): String = buildString {
        appendLine("# ${template.title}")
        appendLine()
        appendLine("- **Template:** `${template.id}`")
        appendLine("- **Locale:** `${template.locale.code}`")
        appendLine()
        appendLine("---")
        appendLine()
        append(rendered)
        appendLine()
    }

    // -- csv ---------------------------------------------------------------

    private const val CSV_EOL = "\r\n"

    /**
     * RFC 4180 cell: quoted when it contains a comma, quote or line break.
     * Cells starting with a spreadsheet formula character are prefixed with a
     * single quote so Excel / Sheets / LibreOffice treat them as text.
     */
    private fun csvCell(value: String): String {
        val guarded =
            if (value.isNotEmpty() && value.first() in charArrayOf('=', '+', '-', '@', '\t', '\r')) {
                "'$value"
            } else {
                value
            }
        return if (guarded.any { it == ',' || it == '"' || it == '\n' || it == '\r' }) {
            "\"" + guarded.replace("\"", "\"\"") + "\""
        } else {
            guarded
        }
    }

    private fun renderCsv(template: DisputeTemplate, values: Map<String, String>): String {
        val rows = buildList {
            add(listOf("placeholder", "value"))
            for (key in DisputeTemplateRegistry.extractTokenKeys(template).sorted()) {
                add(listOf(key, values[key] ?: ""))
            }
        }
        return rows.joinToString(CSV_EOL) { row -> row.joinToString(",") { csvCell(it) } } + CSV_EOL
    }

    // -- json --------------------------------------------------------------

    private fun jsonEscape(value: String): String = buildString {
        for (c in value) {
            when {
                c == '"' -> append("\\\"")
                c == '\\' -> append("\\\\")
                c == '\n' -> append("\\n")
                c == '\r' -> append("\\r")
                c == '\t' -> append("\\t")
                c.isSurrogate() -> append("\\u%04X".format(c.code))
                c.code < 0x20 -> append("\\u%04X".format(c.code))
                else -> append(c)
            }
        }
    }

    /** Keys are emitted in sorted order so exports diff and hash deterministically. */
    private fun renderJson(
        template: DisputeTemplate,
        values: Map<String, String>,
        rendered: String,
    ): String = buildString {
        append("{\"templateId\":\"").append(jsonEscape(template.id)).append("\",")
        append("\"title\":\"").append(jsonEscape(template.title)).append("\",")
        append("\"locale\":\"").append(jsonEscape(template.locale.code)).append("\",")
        append("\"fields\":{")
        val keys = DisputeTemplateRegistry.extractTokenKeys(template).sorted()
        keys.forEachIndexed { index, key ->
            if (index > 0) append(',')
            append('"').append(jsonEscape(key)).append("\":\"")
            append(jsonEscape(values[key] ?: "")).append('"')
        }
        append("},\"renderedText\":\"").append(jsonEscape(rendered)).append("\"}")
    }

    // -- pdf ---------------------------------------------------------------

    /**
     * Maps text to the WinAnsiEncoding subset this app emits.
     *
     * Helvetica without /Encoding uses StandardEncoding, which has no Spanish
     * accents, and raw UTF-8 multi-byte sequences would render as mojibake
     * (ñ as Ã±). Typographic punctuation is normalized first; every character
     * in the Latin-1 range is emitted as one WinAnsi byte, anything else
     * becomes '?'. Each returned Char is exactly one byte in ISO-8859-1.
     */
    private fun winAnsiText(text: String): String = buildString {
        for (raw in text) {
            val c = when (raw) {
                '\u2018', '\u2019' -> '\''
                '\u201C', '\u201D' -> '"'
                '\u2013', '\u2014' -> '-'
                '\u00A0' -> ' '
                '\u2026' -> '.'
                else -> raw
            }
            append(if (c.code <= 0xFF) c else '?')
        }
    }

    /** Escape order matters: backslash first, then the string delimiters. */
    private fun pdfEscape(text: String): String =
        text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    private fun wrapLine(line: String, width: Int): List<String> {
        if (line.length <= width) return listOf(line)
        val out = mutableListOf<String>()
        var rest = line
        while (rest.length > width) {
            var cut = rest.lastIndexOf(' ', width)
            if (cut <= 0) cut = width
            out.add(rest.substring(0, cut))
            rest = rest.substring(cut).trimStart()
        }
        out.add(rest)
        return out
    }

    private fun renderPdf(template: DisputeTemplate, rendered: String): String {
        val text = winAnsiText(rendered)
        val lines = text.lines().flatMap { wrapLine(it, 92) }
        val pages = lines.chunked(46).ifEmpty { listOf(emptyList()) }
        val pageCount = pages.size
        val fontId = 3 + pageCount * 2

        val objects = mutableListOf<String>()
        objects.add("<< /Type /Catalog /Pages 2 0 R >>")
        val kids = (0 until pageCount).joinToString(" ") { "${3 + it * 2} 0 R" }
        objects.add("<< /Type /Pages /Kids [$kids] /Count $pageCount >>")
        for ((i, pageLines) in pages.withIndex()) {
            val pageId = 3 + i * 2
            val contentId = pageId + 1
            objects.add(
                "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] " +
                    "/Resources << /Font << /F1 $fontId 0 R >> >> /Contents $contentId 0 R >>"
            )
            val stream = buildString {
                appendLine("BT")
                appendLine("/F1 10 Tf")
                appendLine("12 TL")
                appendLine("54 738 Td")
                for (line in pageLines) {
                    append('(').append(pdfEscape(line)).appendLine(") Tj")
                    appendLine("T*")
                }
                append("ET")
            }
            // /Length is the exact byte count of the stream payload, measured
            // on the encoded bytes - never String.length.
            val lengthBytes = stream.toByteArray(StandardCharsets.ISO_8859_1).size
            objects.add("<< /Length $lengthBytes >>\nstream\n$stream\nendstream")
        }
        objects.add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")

        // Serialize into bytes and take every offset from the byte counter, so
        // xref offsets can never drift from the object headers.
        val out = ByteArrayOutputStream()
        fun emit(value: String) = out.write(value.toByteArray(StandardCharsets.ISO_8859_1))
        emit("%PDF-1.4\n")
        val offsets = mutableListOf<Int>()
        for ((i, body) in objects.withIndex()) {
            offsets.add(out.size())
            emit("${i + 1} 0 obj\n").also { }
            emit(body)
            emit("\nendobj\n")
        }
        val xrefPos = out.size()
        emit("xref\n")
        emit("0 ${objects.size + 1}\n")
        emit("0000000000 65535 f \n")
        for (offset in offsets) {
            // Exactly 20 bytes per entry: 10-digit offset, space, 5-digit gen,
            // space, type, space, newline.
            emit("%010d 00000 n \n".format(offset))
        }
        emit("trailer\n")
        emit("<< /Size ${objects.size + 1} /Root 1 0 R >>\n")
        emit("startxref\n")
        emit("$xrefPos\n")
        emit("%%EOF\n")
        return String(out.toByteArray(), StandardCharsets.ISO_8859_1)
    }
}
