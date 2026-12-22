package com.keystone.health.ui.v13

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class AppealReadinessModelsTest {

    @Test
    fun defaultItemsAreSix() {
        assertEquals(6, AppealCatalog.defaultItems.size)
    }

    @Test
    fun computeReadiness_allNotStarted() {
        val result = AppealCatalog.computeReadiness(AppealCatalog.initialStatusMap)
        assertTrue(result.completedCount == 0)
        assertTrue(result.totalCount == 6)
        assertTrue(result.remaining.size == 6)
        assertTrue(result.allCompleted == false)
        assertTrue(result.completionPct == 0)
    }

    @Test
    fun computeReadiness_allCompleted() {
        val result = AppealCatalog.computeReadiness(AppealCatalog.completeStatusMap)
        assertTrue(result.completedCount == 6)
        assertTrue(result.totalCount == 6)
        assertTrue(result.remaining.isEmpty())
        assertTrue(result.allCompleted == true)
        assertTrue(result.completionPct == 100)
    }

    @Test
    fun computeReadiness_partial() {
        val statusMap = mapOf(
            "cert-clinical" to AppealItemStatus.COMPLETED,
            "itemized-bills" to AppealItemStatus.COMPLETED,
            "denial-notice" to AppealItemStatus.NOT_STARTED,
            "eob-copies" to AppealItemStatus.IN_PROGRESS,
            "legal-aid" to AppealItemStatus.NOT_STARTED,
            "act-85-deadline" to AppealItemStatus.NOT_STARTED
        )
        val result = AppealCatalog.computeReadiness(statusMap)
        assertTrue(result.completedCount == 2)
        assertTrue(result.totalCount == 6)
        assertTrue(result.remaining.size == 4)
        assertTrue(result.allCompleted == false)
        assertTrue(result.completionPct == 33)
    }

    @Test
    fun itemNamesAreBilingual() {
        val items = AppealCatalog.defaultItems
        items.forEach { item ->
            assertTrue(item.name(V13Language.EN).length > 0)
            assertTrue(item.name(V13Language.ES).length > 0)
            assertTrue(item.name(V13Language.EN) != item.name(V13Language.ES))
            assertTrue(item.description(V13Language.EN).length > 0)
            assertTrue(item.description(V13Language.ES).length > 0)
        }
    }

    @Test
    fun appealItemIdsAreUnique() {
        val ids = AppealCatalog.defaultItems.map { it.id }
        assertTrue(ids.size == 6)
        assertTrue(ids.distinct().size == 6)
    }

    @Test
    fun statutoryDeadlineIsSetForCert() {
        val cert = AppealCatalog.defaultItems.first { it.id == "cert-clinical" }
        assertTrue(cert.deadlineIso != null && cert.deadlineIso.length > 0)
    }

    @Test
    fun generalItemsHaveNoDeadline() {
        val generalIds = listOf("itemized-bills", "denial-notice", "eob-copies", "legal-aid", "act-85-deadline")
        generalIds.forEach { id ->
            val item = AppealCatalog.defaultItems.first { it.id == id }
            assertTrue(item.deadlineIso == null || item.deadlineIso.length == 0)
        }
    }
}