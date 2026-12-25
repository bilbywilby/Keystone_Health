package com.antigem.disputes

// State-keyed statutory registry: keeps jurisdiction-specific citations out of
// the template prose so another state can be added without duplicating text.

enum class Jurisdiction(val code: String) {
    PA("PA"),
    NY("NY"),
    FEDERAL("US");

    companion object {
        fun fromCode(code: String): Jurisdiction =
            entries.firstOrNull { it.code.equals(code.trim(), ignoreCase = true) }
                ?: throw IllegalArgumentException("Unsupported jurisdiction: '$code'")
    }
}

data class StatuteEntry(
    val id: String,
    val jurisdiction: Jurisdiction,
    val citation: String,
    val title: String,
) {
    init {
        require(id.isNotBlank()) { "Statute id must not be blank" }
        require(citation.isNotBlank()) { "Statute citation must not be blank" }
        require(title.isNotBlank()) { "Statute title must not be blank" }
    }
}

object StatutoryRegistry {
    val entries: List<StatuteEntry> = listOf(
        StatuteEntry("NS_ACT", Jurisdiction.FEDERAL, "45 CFR Part 149", "No Surprises Act balance-billing protections"),
        StatuteEntry("MHPAEA", Jurisdiction.FEDERAL, "29 U.S.C. 1185a; 42 U.S.C. 300gg-26", "Mental health parity"),
        StatuteEntry("FDCPA", Jurisdiction.FEDERAL, "15 U.S.C. 1692g; 12 CFR 1006.34", "Debt validation"),
        StatuteEntry("PPDR", Jurisdiction.FEDERAL, "45 CFR 149.620", "Patient-provider dispute resolution (GFE)"),
        StatuteEntry("PA_ACT_52", Jurisdiction.PA, "PA Act 52 of 2025 (SB 88); Act 1 of 2023", "Diagnostic breast imaging cost-sharing"),
        StatuteEntry("PA_ACT_85", Jurisdiction.PA, "PA Act 85 of 2026; 40 P.S. 908-1 et seq.", "SUD level-of-care and parity"),
        StatuteEntry("PA_ACT_68", Jurisdiction.PA, "40 P.S. 991.2161-991.2164g", "Grievance, appeal and external review"),
        StatuteEntry("PA_FCEUA", Jurisdiction.PA, "73 P.S. 2270.4", "PA debt collection practices"),
        StatuteEntry("NY_FSL_6", Jurisdiction.NY, "NY Financial Services Law Article 6", "Surprise billing and IDR"),
        StatuteEntry("NY_INS_49", Jurisdiction.NY, "NY Insurance Law Article 49", "External appeal"),
        StatuteEntry("NY_GOL_5_336", Jurisdiction.NY, "NY General Obligations Law 5-336", "Debt validation"),
    ).also { list ->
        val ids = list.map { it.id }
        require(ids.size == ids.toSet().size) { "Duplicate statute id in registry" }
    }

    private val byId: Map<String, StatuteEntry> = entries.associateBy { it.id }

    private val templateStatutes: Map<String, List<String>> = mapOf(
        "TPL-01" to listOf("NS_ACT"),
        "TPL-02" to listOf("PA_ACT_52"),
        "TPL-03" to listOf("MHPAEA", "PA_ACT_85"),
        "TPL-04" to listOf("PA_ACT_68"),
        "TPL-05" to listOf("FDCPA", "PA_FCEUA"),
    )

    fun byId(id: String): StatuteEntry =
        byId[id] ?: throw IllegalArgumentException("Unknown statute id: '$id'")

    fun forTemplate(templateId: String): List<StatuteEntry> =
        templateStatutes[templateId.trim().uppercase()].orEmpty().map(::byId)

    fun forTemplate(templateId: String, jurisdiction: Jurisdiction): List<StatuteEntry> =
        forTemplate(templateId).filter { it.jurisdiction == jurisdiction }

    fun forJurisdiction(jurisdiction: Jurisdiction): List<StatuteEntry> =
        entries.filter { it.jurisdiction == jurisdiction }

    fun citation(id: String): String = byId(id).citation

    fun supportedTemplates(): Set<String> = templateStatutes.keys
}
