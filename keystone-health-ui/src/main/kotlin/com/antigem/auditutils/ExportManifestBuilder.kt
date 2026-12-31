package com.antigem.auditutils

/**
 * Builds a sorted MANIFEST.sha256 (byte-sorted under LC_ALL=C sort -k2)
 * from a map of file path to SHA-256 hex.
 * Each line: "<sha256>  <path>".
 */
object ExportManifestBuilder {

    data class ManifestEntry(val path: String, val sha256Hex: String)

    /**
     * Build sorted manifest lines from entries.
     */
    fun buildLines(entries: List<ManifestEntry>): List<String> {
        require(entries.all { it.sha256Hex.matches(Regex("^[0-9a-fA-F]{64}$")) }) {
            "Every SHA-256 digest must contain exactly 64 hexadecimal characters"
        }
        require(entries.all { safeRelativePath(it.path) }) {
            "Manifest paths must be relative, normalized, and must not traverse directories"
        }

        val sorted = entries.sortedBy { it.path }
        return sorted.map { "${it.sha256Hex.lowercase()}  ${it.path}" }
    }

    /**
     * Parse manifest lines into entries.
     */
    fun parseLines(lines: List<String>): List<ManifestEntry> {
        return lines.mapNotNull { line ->
            val idx = line.indexOf("  ")
            if (idx < 0) return@mapNotNull null
            val sha = line.substring(0, idx)
            val path = line.substring(idx + 2)
            if (!sha.matches(Regex("^[0-9a-fA-F]{64}$")) || !safeRelativePath(path)) {
                return@mapNotNull null
            }
            ManifestEntry(path = path, sha256Hex = sha.lowercase())
        }
    }

    private fun safeRelativePath(path: String): Boolean {
        if (path.isBlank() || path.startsWith("/") || path.startsWith("\\") ) return false
        val segments = path.replace('\\', '/').split('/')
        return segments.none { it.isBlank() || it == "." || it == ".." }
    }
}
