package com.keystone.health.ui.audit

import androidx.lifecycle.SavedStateHandle
import java.math.BigDecimal

data class AuditInspectorUiState(
    val selectedRatingAreas: Set<String> = emptySet(),
    val selectedSeverity: AuditFlagSeverity = AuditFlagSeverity.ALL,
    val selectedModeIndex: Int = 1,
    val inspectedLineId: String? = null,
    val highContrast: Boolean = false,
    val largeText: Boolean = false
)