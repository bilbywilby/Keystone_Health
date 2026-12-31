/**
 * Domain-aligned denial decoder modes for the connected toggle group.
 */
enum class DecoderTab(
    val label: String,
    val shortDescription: String
) {
    MEANING(
        label = "Code Meaning",
        shortDescription = "Plain-language CARC/RARC translation and claim impact"
    ),
    APPEAL(
        label = "Appeal Trigger",
        shortDescription = "Statutory packet route and evidence checklist"
    ),
    CONTRACT(
        label = "Contract Check",
        shortDescription = "PA/federal protection and fee-schedule audit gates"
    )
)

@Immutable
data class DenialCodeRecord(
    val code: String,              // e.g., "CO-197", "PR-204", "N362"
    val codeType: String,          // "CARC" or "RARC"
    val shortTitle: String,        // e.g., "Precertification/authorization/notification absent"
    val plainMeaning: String,
    val appealTrigger: String,
    val contractCheck: String,
    val suggestedForm: String,     // e.g., "KH-02", "KH-04", "KH-07", "KH-09"
    val statutoryNote: String? = null
)

@Immutable
data class ContractCheckItem(
    val title: String,
    val detail: String,
    val status: CheckStatus
)

enum class CheckStatus {
    FLAGGED,
    VERIFY_REQUIRED,
    CLEAR
}

@Stable
data class DenialDecoderUiState(
    val isSheetVisible: Boolean = false,
    val query: String = "",
    val selectedTab: DecoderTab = DecoderTab.MEANING,
    val codes: List<DenialCodeRecord> = emptyList(),
    val selectedCode: DenialCodeRecord? = null,
    val quickJumpCodes: List<String> = listOf("CO-45", "CO-50", "PR-96", "OA-23", "N130", "MA130"),
    val offlineBridgeReady: Boolean = true,
    val lastError: String? = null
)