package com.antigem.disputes

import java.nio.charset.StandardCharsets

object ExportManifestTestSuite {

    private fun invokeExportAll(templateId: String, locale: TemplateLocale, fields: Map<String, String>): List<Any> =
        DisputeExporter.exportAll(templateId, fields, locale)

    fun testDeterministicManifestAcrossRepeatedRuns() {
        val fields = sampleTpl02Values()
        val run1Items = invokeExportAll("TPL-02", TemplateLocale.EN, fields)
        val run2Items = invokeExportAll("TPL-02", TemplateLocale.EN, fields)

        assertTrue(run1Items.size >= 5, "Expected all 5 export formats (PDF, CSV, TXT, MD, JSON)")
        assertEquals(run1Items.size, run2Items.size, "Expected identical export artifact count across runs")

        val entries1 = ExportManifest.entriesFromExports(run1Items)
        val entries2 = ExportManifest.entriesFromExports(run2Items)

        val manifest1 = ExportManifest.formatManifestLines(entries1)
        val manifest2 = ExportManifest.formatManifestLines(entries2)

        assertTrue(manifest1.isNotEmpty(), "Manifest output must not be empty")
        assertEquals(manifest1, manifest2, "Manifest lines must be deterministic across repeated runs")

        for (entry in entries1) {
            assertTrue(
                entry.sha256Hex.matches(Regex("^[0-9a-f]{64}$")),
                "SHA-256 must be 64 lowercase hex chars, got: ${entry.sha256Hex}",
            )
            assertTrue(entry.byteSize > 0, "Artifact byteSize must be positive for ${entry.artifactKey}")
        }
    }

    fun testOrderIndependenceAndTamperDetection() {
        val fields = sampleTpl02Values()
        val items = invokeExportAll("TPL-02", TemplateLocale.ES, fields)

        val keyedMap = linkedMapOf<String, ByteArray>()
        items.forEachIndexed { idx, item ->
            val key = ExportManifest.extractArtifactKey(item, idx)
            keyedMap[key] = ExportManifest.extractBytes(item)
        }

        // Reverse insertion order to verify sorting does not depend on map order
        val reversedMap = linkedMapOf<String, ByteArray>()
        keyedMap.entries.toList().asReversed().forEach { (k, v) ->
            reversedMap[k] = v
        }

        val forwardEntries = ExportManifest.entriesFromMap(keyedMap)
        val reversedEntries = ExportManifest.entriesFromMap(reversedMap)
        assertEquals(
            ExportManifest.formatManifestLines(forwardEntries),
            ExportManifest.formatManifestLines(reversedEntries),
            "Manifest must be invariant to input map ordering",
        )

        val manifestText = ExportManifest.formatManifestLines(forwardEntries)
        assertTrue(
            ExportManifest.verifyManifest(manifestText, keyedMap),
            "Manifest verification should succeed for untampered artifacts",
        )

        // Mutate one byte of the first artifact and confirm verification fails
        val firstKey = keyedMap.keys.first()
        val tamperedMap = keyedMap.toMutableMap()
        val tamperedBytes = tamperedMap.getValue(firstKey).copyOf()
        tamperedBytes[tamperedBytes.lastIndex] = tamperedBytes.lastIndexByteFlip()
        tamperedMap[firstKey] = tamperedBytes

        assertTrue(
            !ExportManifest.verifyManifest(manifestText, tamperedMap),
            "Manifest verification must fail when an artifact's bytes are modified",
        )
    }

    private fun ByteArray.lastIndexByteFlip(): Byte {
        val last = this[this.lastIndex].toInt() and 0xFF
        return (last xor 0x01).toByte()
    }

    fun testManifestValidationGuards() {
        assertThrowsIllegalArgument("Reject malformed manifest lines") {
            ExportManifest.parseManifestLines("not-a-valid-sha256-line  file.txt\n")
        }

        assertThrowsIllegalArgument("Reject newline in manifest entry key") {
            val validHash = ExportManifest.sha256Hex("sample".toByteArray(StandardCharsets.UTF_8))
            ExportManifest.formatManifestLines(
                listOf(ExportManifestEntry("bad\nkey.txt", validHash, 6)),
            )
        }
    }

    fun runAll() {
        testDeterministicManifestAcrossRepeatedRuns()
        testOrderIndependenceAndTamperDetection()
        testManifestValidationGuards()
        println("OK: ExportManifestTestSuite passed.")
    }
}

fun main() {
    ExportManifestTestSuite.runAll()
}
