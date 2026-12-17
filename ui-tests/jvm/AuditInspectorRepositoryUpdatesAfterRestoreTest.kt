package com.keystone.health.ui.audit

import androidx.lifecycle.SavedStateHandle
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runTest
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNotNull
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.extension.RegisterExtension

private const val TEST_KEY_SELECTED_RATING_AREAS = "audit_selected_rating_areas"
private const val TEST_KEY_SELECTED_SEVERITY = "audit_selected_severity"
private const val TEST_KEY_SELECTED_MODE_INDEX = "audit_selected_mode_index"
private const val TEST_KEY_INSPECTED_LINE_ID = "audit_inspected_line_id"

@OptIn(ExperimentalCoroutinesApi::class)
class AuditInspectorRepositoryUpdatesAfterRestoreTest {

    @JvmField
    @RegisterExtension
    val mainDispatcherRule = MainDispatcherRule()

    @Test
    fun `inspectedLine and filteredLines stay consistent when repository lines update after restoration`() = runTest {
        val initialLines = SamplePaClaimFixtures.allClaims
        val targetLine = initialLines.first { it.ratingArea == "RA5" }
        val restoredAreas = setOf("RA5", "RA8")

        val handle = SavedStateHandle(
            mapOf(
                TEST_KEY_SELECTED_RATING_AREAS to restoredAreas,
                TEST_KEY_SELECTED_SEVERITY to AuditFlagSeverity.ALL.name,
                TEST_KEY_SELECTED_MODE_INDEX to 0,
                TEST_KEY_INSPECTED_LINE_ID to targetLine.id
            )
        )
        val fakeRepository = FakeClaimAuditRepository(initialLines = initialLines)
        val viewModel = AuditInspectorViewModel(
            savedStateHandle = handle,
            repository = fakeRepository
        )
        val collectJob = launch { viewModel.feedUiState.collect {} }

        // 1. Verify initial restoration matches both filteredLines and inspectedLine
        val initialExpectedFiltered = initialLines.filter { it.ratingArea in restoredAreas }
        assertEquals(initialExpectedFiltered, viewModel.feedUiState.value.filteredLines)
        assertEquals(targetLine, viewModel.feedUiState.value.inspectedLine)

        // 2. Emit an updated line in-place (same id, updated billed/allowed fields or ratingArea within selection)
        val editedLine = targetLine.copy(
            ratingArea = "RA8",
            billedAmount = targetLine.billedAmount.add(java.math.BigDecimal("125.00"))
        )
        val afterEditLines = initialLines.map { if (it.id == targetLine.id) editedLine else it }
        fakeRepository.emitLines(afterEditLines)

        val afterEditFiltered = afterEditLines.filter { it.ratingArea in restoredAreas }
        assertEquals(afterEditFiltered, viewModel.feedUiState.value.filteredLines)
        assertEquals(editedLine, viewModel.feedUiState.value.inspectedLine)
        assertNotNull(viewModel.feedUiState.value.inspectedLine)

        // 3. Emit a repository update where the inspected line moves outside restored rating areas
        val movedOutsideLine = editedLine.copy(ratingArea = "RA2")
        val afterMoveLines = afterEditLines.map { if (it.id == targetLine.id) movedOutsideLine else it }
        fakeRepository.emitLines(afterMoveLines)

        val afterMoveFiltered = afterMoveLines.filter { it.ratingArea in restoredAreas }
        assertEquals(afterMoveFiltered, viewModel.feedUiState.value.filteredLines)
        val resolvedMovedLine = afterMoveLines.firstOrNull { it.id == targetLine.id }
        assertEquals(resolvedMovedLine, viewModel.feedUiState.value.inspectedLine)

        // 4. Emit a repository update that deletes the inspected line completely
        val afterDeleteLines = afterMoveLines.filterNot { it.id == targetLine.id }
        fakeRepository.emitLines(afterDeleteLines)

        val afterDeleteFiltered = afterDeleteLines.filter { it.ratingArea in restoredAreas }
        assertEquals(afterDeleteFiltered, viewModel.feedUiState.value.filteredLines)
        assertNull(viewModel.feedUiState.value.inspectedLine)

        collectJob.cancel()
    }
}