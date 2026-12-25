package com.antigem.disputes

// Structured enclosure checklists per dispute template: what a patient must
// attach when filing, so nothing required is silently left out of a packet.

data class EnclosureItem(
    val key: String,
    val label: String,
    val required: Boolean = true,
) {
    init {
        require(key.isNotBlank()) { "Enclosure key must not be blank" }
        require(label.isNotBlank()) { "Enclosure label must not be blank" }
    }
}

object EnclosureChecklists {
    private val checklists: Map<String, List<EnclosureItem>> = mapOf(
        "TPL-01" to listOf(
            EnclosureItem("ENCLOSURE_1", "Explanation of Benefits (EOB) showing the balance bill"),
            EnclosureItem("ENCLOSURE_2", "Itemized provider bill with CPT/HCPCS codes"),
            EnclosureItem("ENCLOSURE_3", "Proof of network status (directory screen or denial)"),
        ),
        "TPL-02" to listOf(
            EnclosureItem("ENCLOSURE_1", "EOB showing the applied deductible/copay/coinsurance"),
            EnclosureItem("ENCLOSURE_2", "Itemized provider bill and imaging order"),
            EnclosureItem("ENCLOSURE_3", "Clinical indication or risk assessment", required = false),
        ),
        "TPL-03" to listOf(
            EnclosureItem("ENCLOSURE_1", "Physician/psychologist certification and referral"),
            EnclosureItem("ENCLOSURE_2", "Clinical notes or ASAM criteria summary and denial notice"),
            EnclosureItem("ENCLOSURE_3", "Comparable medical/surgical NQTL record", required = false),
        ),
        "TPL-04" to listOf(
            EnclosureItem("ENCLOSURE_1", "Adverse benefit determination letter with date and codes"),
            EnclosureItem("ENCLOSURE_2", "EOB or claim denial summary and clinician support records"),
            EnclosureItem("ENCLOSURE_3", "Authorized representative form", required = false),
        ),
        "TPL-05" to listOf(
            EnclosureItem("ENCLOSURE_1", "Collector's validation notice"),
            EnclosureItem("ENCLOSURE_2", "Prior EOB or proof the balance is disputed"),
        ),
    )

    fun forTemplate(templateId: String): List<EnclosureItem> =
        checklists[templateId.trim().uppercase()].orEmpty()

    fun requiredForTemplate(templateId: String): List<EnclosureItem> =
        forTemplate(templateId).filter { it.required }

    fun supportedTemplates(): Set<String> = checklists.keys
}
