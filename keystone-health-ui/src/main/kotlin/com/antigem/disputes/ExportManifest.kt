package com.antigem.disputes

import java.nio.charset.StandardCharsets
import java.security.MessageDigest

data class ExportManifestEntry(
    val artifactKey: String,
    val sha256Hex: String,
    val byteSize: Int
)

object ExportManifest {

    fun sha256Hex(bytes: ByteArray): String {
        val digest = MessageDigest.getInstance("SHA-256").digest(bytes)
        val sb = StringBuilder(digest.size * 2)
        for (b in digest) {
            sb.append(String.format("%02x", b.toInt() and 0xFF))
        }
        return sb.toString()
    }

    fun extractBytes(exportItem: Any): ByteArray {
        if (exportItem is ByteArray) return exportItem
        val toBytesMethod = exportItem.javaClass.methods.firstOrNull {
            it.name == "toBytes" && it.parameterCount == 0
        }
        if (toBytesMethod != null) {
            val res = toBytesMethod.invoke(exportItem)
            if (res is ByteArray) return res
        }

        val artifactField = exportItem.javaClass.declaredFields.firstOrNull {
            it.name == "artifact"
        }
        if (artifactField != null) {
            artifactField.isAccessible = true
            val nested = artifactField.get(exportItem)
            val nestedToBytes = nested?.javaClass?.methods?.firstOrNull {
                it.name == "toBytes" && it.parameterCount == 0
            }
            if (nestedToBytes != null) {
                val res = nestedToBytes.invoke(nested)
                if (res is ByteArray) return res
            }
        }

        throw IllegalStateException("Cannot extract ByteArray from ${exportItem.javaClass.name}")
    }

    fun extractArtifactKey(exportItem: Any, fallbackIndex: Int): String {
        for (propName in listOf("fileName", "filename", "path", "name", "format")) {
            val getter = exportItem.javaClass.methods.firstOrNull {
                it.name == "get${propName.replaceFirstChar { c -> c.uppercaseChar() }}" && it.parameterCount == 0
            }
            if (getter != null) {
                val value = getter.invoke(exportItem)
                if (value != null) {
                    val str = value.toString().trim()
                    if (str.isNotEmpty()) return str
                }
            }
        }
        return "artifact_$fallbackIndex"
    }

    /**
     * Builds sorted manifest entries from a collection/map of ExportArtifact or export result items.
     */
    fun entriesFromExports(items: Iterable<Any>): List<ExportManifestEntry> {
        val rawEntries = items.mapIndexed { idx, item ->
            val bytes = extractBytes(item)
            val key = extractArtifactKey(item, idx)
            ExportManifestEntry(
                artifactKey = key,
                sha256Hex = sha256Hex(bytes),
                byteSize = bytes.size
            )
        }
        return rawEntries.sortedWith(
            compareBy<ExportManifestEntry> { it.artifactKey }
                .thenBy { it.sha256Hex }
                .thenBy { it.byteSize }
        )
    }

    fun entriesFromMap(artifactsByKey: Map<String, Any>): List<ExportManifestEntry> {
        return artifactsByKey.entries
            .map { (key, item) ->
                val bytes = extractBytes(item)
                ExportManifestEntry(
                    artifactKey = key.trim(),
                    sha256Hex = sha256Hex(bytes),
                    byteSize = bytes.size
                )
            }
            .filter { it.artifactKey.isNotEmpty() }
            .sortedWith(
                compareBy<ExportManifestEntry> { it.artifactKey }
                    .thenBy { it.sha256Hex }
                    .thenBy { it.byteSize }
            )
    }

    /**
     * Renders standard two-space SHA-256 manifest lines:
     * `<64-hex-digest>  <artifactKey>\n`
     */
    fun formatManifestLines(entries: List<ExportManifestEntry>): String {
        if (entries.isEmpty()) return ""
        val sorted = entries.sortedWith(
            compareBy<ExportManifestEntry> { it.artifactKey }
                .thenBy { it.sha256Hex }
                .thenBy { it.byteSize }
        )
        return buildString {
            for (entry in sorted) {
                require(entry.artifactKey.isNotBlank()) { "Manifest entry key must not be blank" }
                require(!entry.artifactKey.contains('\n') && !entry.artifactKey.contains('\r')) {
                    "Manifest entry key must not contain line breaks"
                }
                require(entry.sha256Hex.matches(Regex("^[0-9a-f]{64}$"))) {
                    "Invalid SHA-256 hex digest: ${entry.sha256Hex}"
                }
                append(entry.sha256Hex)
                append("  ")
                append(entry.artifactKey)
                append('\n')
            }
        }
    }

    fun manifestBytes(entries: List<ExportManifestEntry>): ByteArray {
        return formatManifestLines(entries).toByteArray(StandardCharsets.UTF_8)
    }

    /**
     * Verifies a manifest string against a map of artifactKey -> raw bytes.
     */
    fun verifyManifest(manifestText: String, actualArtifacts: Map<String, ByteArray>): Boolean {
        val parsed = parseManifestLines(manifestText)
        if (parsed.size != actualArtifacts.size) return false
        for ((key, expectedHash) in parsed) {
            val actualBytes = actualArtifacts[key] ?: return false
            if (sha256Hex(actualBytes) != expectedHash) return false
        }
        return true
    }

    fun parseManifestLines(manifestText: String): Map<String, String> {
        val result = linkedMapOf<String, String>()
        for (rawLine in manifestText.lines()) {
            val line = rawLine.trimEnd('\r')
            if (line.isBlank()) continue
            val sepIdx = line.indexOf("  ")
            require(sepIdx == 64) { "Malformed manifest line: '$line'" }
            val hash = line.substring(0, 64)
            val key = line.substring(66)
            require(hash.matches(Regex("^[0-9a-f]{64}$"))) { "Invalid hash in manifest: '$hash'" }
            require(key.isNotBlank()) { "Blank artifact key in manifest" }
            result[key] = hash
        }
        return result
    }
}
