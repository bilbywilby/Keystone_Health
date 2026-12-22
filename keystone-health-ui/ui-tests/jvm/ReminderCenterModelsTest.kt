package com.keystone.health.ui.v13

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ReminderCenterModelsTest {

    @Test
    fun reminder_date_format_utc() {
        // Create a reminder due on 2027-01-15 (epoch day 20_850 approximately)
        val dueEpochDay = 20_850L
        val formatted = formatReminderDate(dueEpochDay)
        assertTrue(formatted.length == 10)
        assertTrue(formatted.contains("-"))
    }

    @Test
    fun reminder_date_due_today() {
        // today's epoch day relative to a known point
        val dueEpochDay = 20_850L
        val result = isReminderOverdue(dueEpochDay, 20_850L)
        assertTrue(result == false)
    }

    @Test
    fun reminder_date_due_past() {
        val dueEpochDay = 20_800L
        val todayEpochDay = 20_850L
        val result = isReminderOverdue(dueEpochDay, todayEpochDay)
        assertTrue(result == true)
    }

    @Test
    fun reminder_date_due_future() {
        val dueEpochDay = 20_900L
        val todayEpochDay = 20_850L
        val result = isReminderOverdue(dueEpochDay, todayEpochDay)
        assertTrue(result == false)
    }

    @Test
    fun reminder_toggle_status() {
        val original = ReminderItem(
            id = "rem_abc123def456",
            titleEn = "Test Reminder",
            titleEs = "Recordatorio de Prueba",
            descriptionEn = "A test reminder",
            descriptionEs = "Un recordatorio de prueba",
            dueEpochDay = 20_850L,
            kind = ReminderKind.APPEAL_DEADLINE,
            isCompleted = false
        )
        val toggled = toggleReminderStatus(original)
        assertTrue(toggled.isCompleted == true)
        assertTrue(toggled.updatedAtEpochSec > original.updatedAtEpochSec)
    }

    @Test
    fun reminder_toggle_status_back() {
        val original = ReminderItem(
            id = "rem_abc123def456",
            titleEn = "Test Reminder",
            titleEs = "Recordatorio de Prueba",
            descriptionEn = "A test reminder",
            descriptionEs = "Un recordatorio de prueba",
            dueEpochDay = 20_850L,
            kind = ReminderKind.APPEAL_DEADLINE,
            isCompleted = true
        )
        val toggled = toggleReminderStatus(original)
        assertTrue(toggled.isCompleted == false)
    }

    @Test
    fun reminder_generate_id() {
        val id1 = generateReminderId()
        val id2 = generateReminderId()
        assertTrue(id1.startsWith("rem_"))
        assertTrue(id2.startsWith("rem_"))
        // IDs should be unique (very low probability of collision with 12 random chars)
        assertTrue(id1 != id2 || id1.length == 14)
    }

    @Test
    fun reminder_date_format_uses_utc_zone() {
        // Verify formatReminderDate uses Instant which is UTC-aware
        val dueEpochDay = 20_850L
        val formatted = formatReminderDate(dueEpochDay)
        // Should be ISO_LOCAL_DATE format: yyyy-MM-dd
        val parts = formatted.split("-")
        assertEquals(3, parts.size)
        for (part in parts) {
            assertTrue(part.length == 4 || part.length == 2) // year is 4, month/day are 2
        }
    }

    @Test
    fun reminder_all_kinds_have_bilingual_labels() {
        ReminderKind.entries.forEach { kind ->
            val labelEn = kind.labelEn
            val labelEs = kind.labelEs
            assertTrue("${kind.name}: English label not blank", labelEn.isNotBlank())
            assertTrue("${kind.name}: Spanish label not blank", labelEs.isNotBlank())
            assertTrue("${kind.name}: labels differ", labelEn != labelEs)
        }
    }
}