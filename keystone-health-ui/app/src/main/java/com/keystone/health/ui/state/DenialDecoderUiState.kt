package com.keystone.health.ui.state

import androidx.compose.runtime.Stable

/** Small, compatibility state model used by standalone bridge presenters. */
@Stable
data class DenialDecoderUiState(
    val isLoading: Boolean = false,
    val code: String = "",
    val decodedSummary: String? = null,
    val recommendedFormId: String? = null,
    val formValid: Boolean = true,
    val lastError: String? = null,
    val receiptDeltas: Map<String, Int> = emptyMap(),
)
