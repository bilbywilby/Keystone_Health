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
        val sorted = entries.sortedBy { it.path }
        return sorted.map { "${it.sha256Hex}  ${it.path}" }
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
            ManifestEntry(path = path, sha256Hex = sha)
        }
    }
}
