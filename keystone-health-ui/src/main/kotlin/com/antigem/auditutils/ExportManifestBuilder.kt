package com.antigem.auditutils

/** Sorted MANIFEST.sha256 builder and fail-explicit parser. */
object ExportManifestBuilder {

    data class ManifestEntry(val path: String, val sha256Hex: String)

    enum class RejectionReason(val code: String) {
        MALFORMED_ROW("MALFORMED_ROW"),
        INVALID_SHA256("INVALID_SHA256"),
        UNSAFE_PATH("UNSAFE_PATH"),
        DUPLICATE_CONFLICT("DUPLICATE_CONFLICT"),
        ENCODING_ATTACK("ENCODING_ATTACK"),
    }

    data class RejectedRow(val lineNumber: Int, val reason: RejectionReason, val message: String)

    data class ParseResult(val valid: List<ManifestEntry>, val rejected: List<RejectedRow>) {
        val rejectedRows: Int get() = rejected.size
        val isClean: Boolean get() = rejected.isEmpty()
    }

    fun buildLines(entries: List<ManifestEntry>): List<String> {
        require(entries.all { it.sha256Hex.matches(Regex("^[0-9a-fA-F]{64}$")) }) {
            "Every SHA-256 digest must contain exactly 64 hexadecimal characters"
        }
        require(entries.all { safeRelativePath(it.path) }) {
            "Manifest paths must be relative, normalized, and must not traverse directories"
        }
        val grouped = entries.groupBy { it.path }
        require(grouped.all { group -> group.value.map { it.sha256Hex.lowercase() }.distinct().size == 1 }) {
            "Duplicate manifest paths have conflicting SHA-256 digests"
        }
        return grouped.values.flatten().distinctBy { it.path }.sortedBy { it.path }
            .map { "${it.sha256Hex.lowercase()}  ${it.path}" }
    }

    fun parseManifest(lines: List<String>): ParseResult {
        val valid = mutableListOf<ManifestEntry>()
        val rejected = mutableListOf<RejectedRow>()
        val seen = mutableMapOf<String, ManifestEntry>()

        lines.forEachIndexed { index, line ->
            val lineNumber = index + 1
            val normalizedLine = line.removeSuffix("\r")
            val idx = normalizedLine.indexOf("  ")
            if (idx < 0) {
                rejected += RejectedRow(lineNumber, RejectionReason.MALFORMED_ROW, "missing two-column separator")
                return@forEachIndexed
            }

            val sha = normalizedLine.substring(0, idx).trim()
            val path = normalizedLine.substring(idx + 2).trim()

            if (!sha.matches(Regex("^[0-9a-fA-F]{64}$"))) {
                rejected += RejectedRow(lineNumber, RejectionReason.INVALID_SHA256, "invalid SHA-256 digest")
                return@forEachIndexed
            }
            if (path.contains('\u0000') || hasEncodedTraversal(path)) {
                rejected += RejectedRow(lineNumber, RejectionReason.ENCODING_ATTACK, "encoded or null-byte traversal")
                return@forEachIndexed
            }
            if (!safeRelativePath(path)) {
                rejected += RejectedRow(lineNumber, RejectionReason.UNSAFE_PATH, "unsafe absolute or traversal path")
                return@forEachIndexed
            }

            val entry = ManifestEntry(path = path, sha256Hex = sha.lowercase())
            val previous = seen[path]
            if (previous != null && previous.sha256Hex != entry.sha256Hex) {
                rejected += RejectedRow(lineNumber, RejectionReason.DUPLICATE_CONFLICT, "duplicate path with conflicting digest")
                return@forEachIndexed
            }
            if (previous == null) {
                seen[path] = entry
                valid += entry
            }
        }

        return ParseResult(valid = valid, rejected = rejected)
    }

    fun parseLines(lines: List<String>): List<ManifestEntry> = parseManifest(lines).valid

    private fun hasEncodedTraversal(path: String): Boolean {
        val lowered = path.lowercase()
        return lowered.contains("%2e") || lowered.contains("%2f") || lowered.contains("%5c")
    }

    private fun safeRelativePath(path: String): Boolean {
        if (path.isBlank() || path.contains('\u0000') || path.startsWith("/") || path.startsWith("\\")) return false
        if (hasEncodedTraversal(path)) return false
        val segments = path.replace('\\', '/').split('/')
        return segments.none { it.isBlank() || it == "." || it == ".." }
    }
}
