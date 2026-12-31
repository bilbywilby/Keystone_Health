package com.keystone.health.ui.denial

import androidx.compose.runtime.Immutable
import androidx.compose.runtime.Stable

/** Stable, immutable presentation models for the Denial Decoder. */
@Immutable
enum class DecoderTab(
    val label: String,
    val shortDescription: String,
) {
    MEANING("Code Meaning", "Plain-language CARC/RARC translation and claim impact"),
    APPEAL("Appeal Trigger", "Statutory packet route and evidence checklist"),
    CONTRACT("Contract Check", "PA/federal protection and fee-schedule audit gates"),
}

@Immutable
data class DenialCodeRecord(
    val code: String,
    val codeType: String = "CARC",
    val shortTitle: String = "",
    val plainMeaning: String = "",
    val appealTrigger: String = "",
    val contractCheck: String = "",
    val suggestedForm: String = "",
    val appealWindowDays: Int? = null,
    val rarcCodes: List<String> = emptyList(),
    val statutoryNote: String? = null,
    val title: String = shortTitle,
    val filingWindowDays: Int? = appealWindowDays,
    val evidenceChecklist: List<String> = emptyList(),
)

@Immutable
data class ContractCheckItem(
    val title: String,
    val detail: String,
    val status: CheckStatus,
)

@Immutable
enum class CheckStatus {
    FLAGGED,
    VERIFY_REQUIRED,
    CLEAR,
}

@Stable
data class DenialDecoderUiState(
    val isSheetVisible: Boolean = false,
    val isLoading: Boolean = false,
    val query: String = "",
    val selectedTab: DecoderTab = DecoderTab.MEANING,
    val codes: List<DenialCodeRecord> = emptyList(),
    val selectedCode: DenialCodeRecord? = null,
    val quickJumpCodes: List<String> = listOf("CO-45", "CO-50", "PR-96", "OA-23", "N130", "MA130"),
    val offlineBridgeReady: Boolean = true,
    val formValid: Boolean = true,
    val lastError: String? = null,
    val activeTab: DecoderTab = selectedTab,
    val matches: List<DenialCodeRecord> = codes,
    val isOfflineRulesetVerified: Boolean = offlineBridgeReady,
    val bridgeReady: Boolean = offlineBridgeReady,
)
