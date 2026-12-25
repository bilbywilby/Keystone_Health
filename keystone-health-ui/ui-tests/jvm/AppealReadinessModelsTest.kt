package com.keystone.health.ui.v13

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class AppealReadinessModelsTest {

    @Test
    fun computeReadiness_allCompleted() {
        val statusMap = mapOf(
            "clin_cert_act85" to ItemStatus.COMPLETED,
            "itemized_bills" to ItemStatus.COMPLETED,
            "denial_notice" to ItemStatus.COMPLETED,
            "eob_copies" to ItemStatus.COMPLETED,
            "legal_aid" to ItemStatus.COMPLETED,
            "act_85_deadline" to ItemStatus.COMPLETED
        )
        val result = AppealCatalog.computeReadiness(statusMap)
        assertTrue(result.completedCount == 6)
        assertTrue(result.totalCount == 6)
        assertTrue(result.remaining.isEmpty())
        assertTrue(result.allCompleted == true)
        assertTrue(result.completionPct == 100)
    }

    @Test
    fun computeReadiness_partial() {
        val statusMap = mapOf(
            "clin_cert_act85" to ItemStatus.COMPLETED,
            "itemized_bills" to ItemStatus.COMPLETED,
            "denial_notice" to ItemStatus.NOT_STARTED,
            "eob_copies" to ItemStatus.IN_PROGRESS,
            "legal_aid" to ItemStatus.NOT_STARTED,
            "act_85_deadline" to ItemStatus.NOT_STARTED
        )
        val result = AppealCatalog.computeReadiness(statusMap)
        assertTrue(result.completedCount == 2)
        assertTrue(result.totalCount == 6)
        assertTrue(result.remaining.size == 4)
        assertTrue(result.allCompleted == false)
        assertTrue(result.completionPct == 33)
    }

    @Test
    fun computeReadiness_noCompleted() {
        val statusMap = mapOf(
            "clin_cert_act85" to ItemStatus.NOT_STARTED,
            "itemized_bills" to ItemStatus.NOT_STARTED,
            "denial_notice" to ItemStatus.NOT_STARTED,
            "eob_copies" to ItemStatus.NOT_STARTED,
            "legal_aid" to ItemStatus.NOT_STARTED,
            "act_85_deadline" to ItemStatus.NOT_STARTED
        )
        val result = AppealCatalog.computeReadiness(statusMap)
        assertTrue(result.completedCount == 0)
        assertTrue(result.totalCount == 6)
        assertTrue(result.remaining.size == 6)
        assertTrue(result.allCompleted == false)
        assertTrue(result.completionPct == 0)
    }

    @Test
    fun itemName_englishSpanishMatch() {
        val item = AppealCatalog.defaultItems.first { it.id == "clin_cert_act85" }
        assertTrue(item.name(V13Language.EN).isNotEmpty())
        assertTrue(item.name(V13Language.ES).isNotEmpty())
        assertTrue(item.name(V13Language.EN) != item.name(V13Language.ES))
    }

    @Test
    fun itemDescription_englishSpanishMatch() {
        val item = AppealCatalog.defaultItems.first { it.id == "clin_cert_act85" }
        assertTrue(item.description(V13Language.EN).length > 0)
        assertTrue(item.description(V13Language.ES).length > 0)
    }

    @Test
    fun statutoryDeadlineEpochIsSetForCert() {
        val cert = AppealCatalog.defaultItems.first { it.id == "clin_cert_act85" }
        assertTrue(cert.dueEpochDay != null && cert.dueEpochDay!! > 0)
    }

    @Test
    fun generalItemsHaveNoDeadline() {
        val generalIds = listOf("itemized_bills", "denial_notice", "eob_copies", "legal_aid", "act_85_deadline")
        generalIds.forEach { id ->
            val item = AppealCatalog.defaultItems.first { it.id == id }
            assertTrue(item.dueEpochDay == null || item.dueEpochDay == 0L)
        }
    }
}