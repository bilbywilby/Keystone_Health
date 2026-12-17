package com.keystone.health.ui.audit

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update
import java.math.BigDecimal
import javax.inject.Inject

private const val KEY_SELECTED_RATING_AREAS = "audit_selected_rating_areas"
private const val KEY_SELECTED_SEVERITY = "audit_selected_severity"
private const val KEY_SELECTED_MODE_INDEX = "audit_selected_mode_index"
private const val KEY_INSPECTED_LINE_ID = "audit_inspected_line_id"
private const val KEY_HIGH_CONTRAST = "audit_high_contrast"
private const val KEY_LARGE_TEXT = "audit_large_text"

private val DEFAULT_RATING_AREAS = listOf("RA5", "RA7", "RA8")

@HiltViewModel
class AuditInspectorViewModel @Inject constructor(
    private val savedStateHandle: SavedStateHandle = SavedStateHandle(),
    private val repository: ClaimAuditRepository = FixtureClaimAuditRepository()
) : ViewModel() {

    private val uiStateFlow = MutableStateFlow(restoreUiState(savedStateHandle))

    val feedUiState: StateFlow<ClaimAuditFeedUiState> = combine(
        repository.observeClaimLines(),
        uiStateFlow
    ) { lines, state ->
        val filtered = lines.filter { line ->
            val matchesArea = state.selectedRatingAreas.isEmpty() ||
                line.ratingArea in state.selectedRatingAreas
            val matchesSeverity = when (state.selectedSeverity) {
                AuditFlagSeverity.ALL -> true
                AuditFlagSeverity.VARIANCE_DETECTED ->
                    ClaimVarianceCalculator.patientDiffVsAllowed(
                        line.eobPatientResponsibility,
                        line.allowedAmount
                    ).compareTo(BigDecimal.ZERO) > 0
                AuditFlagSeverity.NO_SURPRISES_REVIEW ->
                    line.statutoryFlag.contains("No Surprises", ignoreCase = true) ||
                        line.statutoryFlag.contains("SB 1071", ignoreCase = true) ||
                        line.statutoryFlag.contains("Act 252", ignoreCase = true)
                AuditFlagSeverity.CLEAN ->
                    ClaimVarianceCalculator.patientDiffVsAllowed(
                        line.eobPatientResponsibility,
                        line.allowedAmount
                    ).compareTo(BigDecimal.ZERO) <= 0
            }
            matchesArea && matchesSeverity
        }

        ClaimAuditFeedUiState(
            uiState = state,
            filteredLines = filtered,
            inspectedLine = lines.firstOrNull { it.id == state.inspectedLineId },
            summary = ClaimVarianceCalculator.summarize(filtered)
        )
    }.stateIn(
        scope = viewModelScope,
        started = SharingStarted.WhileSubscribed(5_000),
        initialValue = run {
            val initialState = restoreUiState(savedStateHandle)
            val initialLines = SamplePaClaimFixtures.allClaims
            ClaimAuditFeedUiState(
                uiState = initialState,
                filteredLines = initialLines,
                inspectedLine = initialLines.firstOrNull { it.id == initialState.inspectedLineId },
                summary = ClaimVarianceCalculator.summarize(initialLines)
            )
        }
    )

    fun toggleRatingArea(code: String) {
        updateAndPersist { current ->
            val updated = if (code in current.selectedRatingAreas) {
                current.selectedRatingAreas - code
            } else {
                current.selectedRatingAreas + code
            }
            current.copy(selectedRatingAreas = updated)
        }
    }

    fun clearRatingAreaFilter() {
        updateAndPersist { it.copy(selectedRatingAreas = emptySet()) }
    }

    fun setSeverityFilter(severity: AuditFlagSeverity) {
        updateAndPersist { it.copy(selectedSeverity = severity) }
    }

    fun setDiffModeIndex(index: Int) {
        val clamped = index.coerceIn(0, DiffViewMode.entries.lastIndex)
        updateAndPersist { it.copy(selectedModeIndex = clamped) }
    }

    fun openLineInspector(lineId: String) {
        updateAndPersist { it.copy(inspectedLineId = lineId) }
    }

    fun closeLineInspector() {
        updateAndPersist { it.copy(inspectedLineId = null) }
    }

    fun toggleHighContrast() {
        updateAndPersist { it.copy(highContrast = !it.highContrast) }
    }

    fun toggleLargeText() {
        updateAndPersist { it.copy(largeText = !it.largeText) }
    }

    private fun updateAndPersist(transform: (AuditInspectorUiState) -> AuditInspectorUiState) {
        uiStateFlow.update { current ->
            val next = transform(current)
            persistUiState(next)
            next
        }
    }

    private fun persistUiState(state: AuditInspectorUiState) {
        savedStateHandle[KEY_SELECTED_RATING_AREAS] = state.selectedRatingAreas.toList()
        savedStateHandle[KEY_SELECTED_SEVERITY] = state.selectedSeverity.name
        savedStateHandle[KEY_SELECTED_MODE_INDEX] = state.selectedModeIndex
        savedStateHandle[KEY_INSPECTED_LINE_ID] = state.inspectedLineId
        savedStateHandle[KEY_HIGH_CONTRAST] = state.highContrast
        savedStateHandle[KEY_LARGE_TEXT] = state.largeText
    }

    private fun restoreUiState(handle: SavedStateHandle): AuditInspectorUiState {
        val restoredAreas = if (handle.contains(KEY_SELECTED_RATING_AREAS)) {
            handle.get<List<String>>(KEY_SELECTED_RATING_AREAS)?.toSet() ?: emptySet()
        } else {
            DEFAULT_RATING_AREAS.toSet()
        }

        val restoredSeverityName = handle.get<String>(KEY_SELECTED_SEVERITY)
        val restoredSeverity = restoredSeverityName
            ?.let { raw -> AuditFlagSeverity.entries.firstOrNull { it.name == raw } }
            ?: AuditFlagSeverity.ALL

        val restoredModeIndex = (handle.get<Int>(KEY_SELECTED_MODE_INDEX) ?: 1)
            .coerceIn(0, DiffViewMode.entries.lastIndex)

        val restoredInspectedLineId = handle.get<String>(KEY_INSPECTED_LINE_ID)
        val restoredHighContrast = handle.get<Boolean>(KEY_HIGH_CONTRAST) ?: true
        val restoredLargeText = handle.get<Boolean>(KEY_LARGE_TEXT) ?: false

        return AuditInspectorUiState(
            selectedRatingAreas = restoredAreas,
            selectedSeverity = restoredSeverity,
            selectedModeIndex = restoredModeIndex,
            inspectedLineId = restoredInspectedLineId,
            highContrast = restoredHighContrast,
            largeText = restoredLargeText
        )
    }
}