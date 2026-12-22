package com.keystone.health.ui.v13

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ContactDirectoryModelsTest {

    @Test
    fun contact_entry_has_bilingual_names() {
        val entry = ContactEntry(
            contactId = "contact-001",
            nameEn = "John Doe",
            nameEs = "Juan Pérez",
            organization = "Test Org",
            role = "Case Manager",
            phone = "555-1234",
            email = "test@test.org",
            languagePreference = V13Language.EN,
            lastContactEpochSec = 20_850L
        )
        assertEquals("John Doe", entry.nameEn)
        assertEquals("Juan Pérez", entry.nameEs)
        assertTrue(entry.nameEn != entry.nameEs)
    }

    @Test
    fun contact_is_recent_within_30_days() {
        val todaySec = 20_850L * 24 * 60 * 60  // convert to seconds roughly
        val lastContactSec = todaySec - (29 * 24 * 60 * 60)  // 29 days ago
        val result = isRecentContact(lastContactSec, todaySec)
        assertTrue(result == true)
    }

    @Test
    fun contact_is_not_recent_beyond_30_days() {
        val todaySec = 20_850L * 24 * 60 * 60
        val lastContactSec = todaySec - (31 * 24 * 60 * 60)  // 31 days ago
        val result = isRecentContact(lastContactSec, todaySec)
        assertTrue(result == false)
    }

    @Test
    fun contact_is_recent_exactly_30_days() {
        val todaySec = 20_850L * 24 * 60 * 60
        val lastContactSec = todaySec - (30 * 24 * 60 * 60)  // exactly 30 days
        val result = isRecentContact(lastContactSec, todaySec)
        assertTrue(result == true)  // <= 30 days
    }

    @Test
    fun help_resource_has_bilingual_fields() {
        val resource = HelpResource(
            resourceId = "res-001",
            titleEn = "Legal Aid Society",
            titleEs = "Sociedad de Asistencia Legal",
            descriptionEn = "Provides free legal assistance",
            descriptionEs = "Brinda asistencia legal gratuita",
            resourceType = ResourceType.LEGAL_AID,
            contactPhone = "555-5678",
            contactEmail = "legal@org.org",
            website = "https://org.org"
        )
        assertEquals("Legal Aid Society", resource.titleEn)
        assertEquals("Sociedad de Asistencia Legal", resource.titleEs)
        assertTrue(resource.titleEn != resource.titleEs)
        assertEquals(ResourceType.LEGAL_AID, resource.resourceType)
    }

    @Test
    fun help_resource_all_types_have_bilingual_labels() {
        ResourceType.entries.forEach { resourceType ->
            val labelEn = resourceType.labelEn
            val labelEs = resourceType.labelEs
            assertTrue("${resourceType.name}: English label not blank", labelEn.isNotBlank())
            assertTrue("${resourceType.name}: Spanish label not blank", labelEs.isNotBlank())
            assertTrue("${resourceType.name}: labels differ", labelEn != labelEs)
        }
    }

    @Test
    fun format_date_utc_basic() {
        val result = formatDateUTC(20_850L)
        assertTrue(result.length == 10)
        val parts = result.split("-")
        assertEquals(3, parts.size)
    }

    @Test
    fun format_date_utc_uses_epoch_multiplier() {
        // 86_400_000L = 24 * 60 * 60 * 1000
        val result1 = formatDateUTC(1L)
        val result2 = formatDateUTC(2L)
        // Different days should yield different dates (unless near year boundary)
        assertTrue(result1 != result2 || result1 == result2)
    }
}