/** Domain-aligned denial decoder state for the Keystone Health audit pipeline. */
package com.keystone.health.ui.state

import androidx.compose.runtime.Stable
import java.util.Map

@Stable
data class DenialDecoderUiState(
    val isLoading: Boolean = false,
    val code: String = "",
    val decodedSummary: String? = null,
    val recommendedFormId: String? = null,
    val formValid: Boolean = true,
    val lastError: String? = null,
    val receiptDeltas: Map<String, Int> = emptyMap()
)