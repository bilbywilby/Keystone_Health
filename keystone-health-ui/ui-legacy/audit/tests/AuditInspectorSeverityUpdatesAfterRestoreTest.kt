package com.keystone.health.ui.audit

import androidx.lifecycle.SavedStateHandle
import java.math.BigDecimal
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runTest
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.extension.RegisterExtension

private const val TEST_KEY_SELECTED_RATING_AREAS = "audit_selected_rating_areas"
private const val TEST_KEY_SELECTED_SEVERITY = "audit_selected_severity"
private const val TEST_KEY_SELECTED_MODE_INDEX = "audit_selected_mode_index"

@OptIn(ExperimentalCoroutinesApi::class)
class AuditInspectorSeverityUpdatesAfterRestoreTest {

    @JvmField
    @RegisterExtension
    val mainDispatcherRule = MainDispatcherRule()

    @Test
    fun `filteredLines and summary stay consistent when line severities change after restoration`() = runTest {
        val restoredAreas = setOf("RA5", "RA7", "RA8")
        val targetSeverity = AuditFlagSeverity.HIGH
        val initialLines = SamplePaClaimFixtures.allClaims

        val handle = SavedStateHandle(
            mapOf(
                TEST_KEY_SELECTED_RATING_AREAS to restoredAreas,
                TEST_KEY_SELECTED_SEVERITY to targetSeverity.name,
                TEST_KEY_SELECTED_MODE_INDEX to 0
            )
        )
        val fakeRepository = FakeClaimAuditRepository(initialLines = initialLines)
        val viewModel = AuditInspectorViewModel(
            savedStateHandle = handle,
            repository = fakeRepository
        )
        val collectJob = launch { viewModel.feedUiState.collect {} }

        // 1. Verify initial post-restoration filteredLines and summary match HIGH severity + restoredAreas
        val initialExpectedFiltered = initialLines.filter { line ->
            line.ratingArea in restoredAreas && line.severity == targetSeverity
        }
        val initialExpectedBilled = initialExpectedFiltered.fold(BigDecimal.ZERO) { acc, line ->
            acc.add(line.billedAmount)
        }
        assertEquals(initialExpectedFiltered, viewModel.feedUiState.value.filteredLines)
        assertEquals(initialExpectedFiltered.size, viewModel.feedUiState.value.summary.lineCount)
        assertEquals(0, initialExpectedBilled.compareTo(viewModel.feedUiState.value.summary.totalBilled))

        // 2. Promote a matching-area line into HIGH severity and demote an existing HIGH line out of HIGH
        val candidateToPromote = initialLines.firstOrNull { line ->
            line.ratingArea in restoredAreas && line.severity != targetSeverity
        }
        val candidateToDemote = initialLines.firstOrNull { line ->
            line.ratingArea in restoredAreas && line.severity == targetSeverity
        }

        val updatedLines = initialLines.map { line ->
            when (line.id) {
                candidateToPromote?.id -> line.copy(severity = targetSeverity)
                candidateToDemote?.id -> line.copy(severity = AuditFlagSeverity.LOW)
                else -> line
            }
        }
        fakeRepository.emitLines(updatedLines)

        val afterSeverityChangeFiltered = updatedLines.filter { line ->
            line.ratingArea in restoredAreas && line.severity == targetSeverity
        }
        val afterSeverityChangeBilled = afterSeverityChangeFiltered.fold(BigDecimal.ZERO) { acc, line ->
            acc.add(line.billedAmount)
        }
        assertEquals(afterSeverityChangeFiltered, viewModel.feedUiState.value.filteredLines)
        assertEquals(afterSeverityChangeFiltered.size, viewModel.feedUiState.value.summary.lineCount)
        assertEquals(0, afterSeverityChangeBilled.compareTo(viewModel.feedUiState.value.summary.totalBilled))

        // 3. Emit an update changing severity on a line outside restored rating areas; filteredLines and summary must stay unchanged
        val outsideAreaLine = updatedLines.firstOrNull { line -> line.ratingArea !in restoredAreas }
        if (outsideAreaLine != null) {
            val toggledOutsideSeverity = if (outsideAreaLine.severity == targetSeverity) {
                AuditFlagSeverity.LOW
            } else {
                targetSeverity
            }
            val afterOutsideEditLines = updatedLines.map { line ->
                if (line.id == outsideAreaLine.id) {
                    line.copy(severity = toggledOutsideSeverity)
                } else {
                    line
                }
            }
            fakeRepository.emitLines(afterOutsideEditLines)

            assertEquals(afterSeverityChangeFiltered, viewModel.feedUiState.value.filteredLines)
            assertEquals(afterSeverityChangeFiltered.size, viewModel.feedUiState.value.summary.lineCount)
            assertEquals(0, afterSeverityChangeBilled.compareTo(viewModel.feedUiState.value.summary.totalBilled))
        }

        collectJob.cancel()
    }
}