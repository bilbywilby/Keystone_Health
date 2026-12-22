package com.keystone.health.ui.v13

// JVM unit tests for the #6 dispute letter composer models.
// Pure Kotlin/JDK - no Android, no network.

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class DisputeLetterModelsTest {

    private val seed = DisputeLetterSeed(
        template = LetterTemplate.BALANCE_BILLING_NSA,
        claimId = "CLM-PA-0001",
        providerName = "Penn Medicine",
        cptOrHcpcs = "99285",
        deltaFormatted = "+$450.00",
        prefillNote = "Emergency visit at an in-network facility."
    )

    @Test
    fun bodyIncludesCitationClaimCptAndDelta() {
        val body = DisputeLetterTemplates.buildBody(seed)
        assertTrue(body.contains("No Surprises Act"))
        assertTrue(body.contains("CLM-PA-0001"))
        assertTrue(body.contains("Penn Medicine"))
        assertTrue(body.contains("CPT/HCPCS 99285"))
        assertTrue(body.contains("disputed delta: +$450.00"))
        assertTrue(body.contains("Emergency visit at an in-network facility."))
    }

    @Test
    fun blankFieldsUsePlaceholdersAndTheDefaultNote() {
        val body = DisputeLetterTemplates.buildBody(DisputeLetterSeed())
        assertTrue(body.contains("[Provider / Billing Department]"))
        assertTrue(body.contains("[Claim ID]"))
        assertTrue(body.contains("Please reprocess this claim"))
        assertFalse(body.contains("CPT/HCPCS"))
    }

    @Test
    fun eachTemplateUsesItsOwnCitationAndWording() {
        val bodies = LetterTemplate.entries.map { template ->
            template to DisputeLetterTemplates.buildBody(seed.copy(template = template))
        }
        bodies.forEach { (template, body) ->
            assertTrue("${template}: citation missing", body.contains(template.statutoryCitation))
        }
        assertEquals(3, bodies.map { it.second }.distinct().size)
    }

    @Test
    fun suggestedFileNameSanitizesClaimId() {
        assertEquals(
            "dispute-nsa-CLM-PA-0001.txt",
            DisputeLetterTemplates.suggestedFileName(
                LetterTemplate.BALANCE_BILLING_NSA,
                "CLM-PA-0001"
            )
        )
        assertEquals(
            "dispute-501-r-claim.txt",
            DisputeLetterTemplates.suggestedFileName(
                LetterTemplate.ECA_MORATORIUM_501R,
                ""
            )
        )
        assertEquals(
            "dispute-cost-share-CLM12.txt",
            DisputeLetterTemplates.suggestedFileName(
                LetterTemplate.COST_SHARE_OR_CODING,
                "CLM/1 2"
            )
        )
    }

    @Test
    fun wizardTemplatesMapToComposerTemplates() {
        assertEquals(
            LetterTemplate.BALANCE_BILLING_NSA,
            DisputeTemplate.BALANCE_BILLING_NSA.toLetterTemplate()
        )
        assertEquals(
            LetterTemplate.ECA_MORATORIUM_501R,
            DisputeTemplate.ECA_MORATORIUM_501R.toLetterTemplate()
        )
        assertEquals(
            LetterTemplate.COST_SHARE_OR_CODING,
            DisputeTemplate.COST_SHARE_OR_CODING.toLetterTemplate()
        )
    }

    @Test
    fun utf8DigestMatchesTheRawByteDigest() {
        val text = "Keystone Health - disputa\n"
        val bytes = text.toByteArray(Charsets.UTF_8)
        assertEquals(sha256Hex(bytes), sha256Hex(text))
        assertEquals(64, sha256Hex(text).length)
    }

    @Test
    fun sha256HexMatchesTheRfcVectorForBytesAndIsDeterministic() {
        val input = "abc".toByteArray(Charsets.UTF_8)
        val expected = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"

        assertEquals(expected, sha256Hex(input))
        assertEquals(expected, sha256Hex("abc".toByteArray(Charsets.UTF_8)))
    }

    @Test
    fun digestIsSensitiveToNonAsciiUtf8AndDeltaChanges() {
        val hashA = sha256Hex(
            DisputeLetterTemplates.buildBody(seed).toByteArray(Charsets.UTF_8)
        )
        val hashB = sha256Hex(
            DisputeLetterTemplates.buildBody(
                seed.copy(deltaFormatted = "+$450.01")
            ).toByteArray(Charsets.UTF_8)
        )
        val hashNonAscii = sha256Hex("Δ $125.00 · § 501(r)".toByteArray(Charsets.UTF_8))

        assertEquals(64, hashA.length)
        assertNotEquals(hashA, hashB)
        assertTrue(hashNonAscii.matches(Regex("[0-9a-f]{64}")))
    }
}
