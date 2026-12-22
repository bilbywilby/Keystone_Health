package com.keystone.health.ui.v13

// Statute Radar models: a searchable registry of the PA and federal
// protections the app cites, with deterministic scoring. Pure Kotlin/JDK.

data class StatuteEntry(
    val id: String,
    val titleEn: String,
    val titleEs: String,
    val citation: String,
    val summaryEn: String,
    val summaryEs: String,
    val topics: List<String>
) {
    init {
        require(id.isNotBlank()) { "id must not be blank" }
        require(titleEn.isNotBlank() && titleEs.isNotBlank()) { "titles must not be blank" }
        require(citation.isNotBlank()) { "citation must not be blank" }
        require(summaryEn.isNotBlank() && summaryEs.isNotBlank()) { "summaries must not be blank" }
        require(topics.isNotEmpty()) { "topics must not be empty" }
    }

    fun title(language: V13Language): String = localized(titleEn, titleEs, language)

    fun summary(language: V13Language): String = localized(summaryEn, summaryEs, language)
}

data class StatuteSearchResult(
    val entry: StatuteEntry,
    val score: Int
)

object StatuteCatalog {

    val entries: List<StatuteEntry> = listOf(
        StatuteEntry(
            "nsa-emergency", "No Surprises Act - emergency services", "Ley de No Sorpresas - servicios de emergencia",
            "42 U.S.C. § 300gg-111 · 45 CFR § 149.110",
            "Emergency care must use in-network cost sharing and the patient cannot be balance billed for it.",
            "La atención de emergencia debe usar el costo compartido en la red y no se puede facturar el saldo al paciente.",
            listOf("surprise billing", "emergency", "balance billing")
        ),
        StatuteEntry(
            "nsa-cost-sharing", "No Surprises Act - cost sharing", "Ley de No Sorpresas - costo compartido",
            "45 CFR § 149.120",
            "Out-of-network cost sharing for protected services is limited to what the in-network rules allow.",
            "El costo compartido fuera de la red para servicios protegidos se limita a lo que permiten las reglas en la red.",
            listOf("surprise billing", "cost sharing")
        ),
        StatuteEntry(
            "nsa-air-ambulance", "No Surprises Act - air ambulance", "Ley de No Sorpresas - ambulancia aérea",
            "45 CFR § 149.130",
            "Air ambulance services are protected from balance billing and use a qualifying payment amount.",
            "Los servicios de ambulancia aérea están protegidos contra la facturación de saldo y usan un monto de pago calificado.",
            listOf("surprise billing", "ambulance")
        ),
        StatuteEntry(
            "pa-act-146", "PA Act 146 - insurer appeals", "Ley 146 de PA - apelaciones del seguro",
            "45 CFR § 147.136 · PA Act 146",
            "Sets the internal appeal and external review process, including deadlines for insurers to respond.",
            "Establece el proceso de apelación interna y revisión externa, incluidos los plazos de respuesta del seguro.",
            listOf("appeals", "deadlines")
        ),
        StatuteEntry(
            "pa-sb-1071", "PA SB 1071 - surprise billing", "SB 1071 de PA - facturación sorpresa",
            "PA SB 1071",
            "Pennsylvania limits patient cost sharing for certain protected services and caps outpatient coinsurance.",
            "Pensilvania limita el costo compartido del paciente para ciertos servicios protegidos y limita el coaseguro ambulatorio.",
            listOf("surprise billing", "cost sharing")
        ),
        StatuteEntry(
            "fceua", "PA FCEUA - debt collection", "FCEUA de PA - cobro de deudas",
            "73 P.S. § 2270.4",
            "Pennsylvania's fair-credit rules require honest, non-deceptive debt collection practices.",
            "Las reglas de crédito justo de Pensilvania exigen prácticas de cobro honestas y no engañosas.",
            listOf("collection", "debt")
        ),
        StatuteEntry(
            "fdcpa-validation", "FDCPA - validation notice", "FDCPA - aviso de validación",
            "15 U.S.C. § 1692g · 12 CFR § 1006.34",
            "A collector's first contact must carry validation information and a 30-day dispute window.",
            "El primer contacto del cobrador debe incluir información de validación y una ventana de disputa de 30 días.",
            listOf("collection", "debt", "deadlines")
        ),
        StatuteEntry(
            "sol-5525", "PA statute of limitations", "Plazo legal de PA",
            "42 Pa.C.S. § 5525(a)",
            "Pennsylvania's four-year limitations period for this kind of debt (a time-barred debt check).",
            "El plazo de cuatro años de Pensilvania para este tipo de deuda (revisión de deuda prescrita).",
            listOf("collection", "debt", "deadlines")
        ),
        StatuteEntry(
            "irc-501r", "Nonprofit hospital financial assistance", "Asistencia financiera de hospitales sin fines de lucro",
            "26 U.S.C. § 501(r) · 26 CFR 1.501(r)-6",
            "Nonprofit hospitals must have a written FAP and cannot take extraordinary collection actions before screening.",
            "Los hospitales sin fines de lucro deben tener una política escrita de asistencia financiera y no pueden tomar acciones extraordinarias de cobro antes de evaluar.",
            listOf("financial assistance", "charity care", "collection")
        ),
        StatuteEntry(
            "act-52-breast", "Act 52 of 2025 - breast imaging", "Ley 52 de 2025 - imágenes mamarias",
            "Act 52 of 2025 (SB 88)",
            "Diagnostic breast imaging has no patient cost sharing on state-regulated plans from 2025-06-13.",
            "Las imágenes mamarias diagnósticas no tienen costo compartido en planes regulados por el estado desde 2025-06-13.",
            listOf("breast imaging", "cost sharing", "preventive")
        ),
        StatuteEntry(
            "act-85-sud", "Act 85 of 2026 - SUD parity", "Ley 85 de 2026 - paridad SUD",
            "Act 85 of 2026 (HB 2464)",
            "Behavioral-health and substance-use services get parity protections on state-regulated plans from 2026-12-21.",
            "Los servicios de salud conductual y uso de sustancias tienen protecciones de paridad en planes regulados por el estado desde 2026-12-21.",
            listOf("mental health", "parity", "preventive")
        ),
        StatuteNote252()
    )

    private fun StatuteNote252(): StatuteEntry = StatuteEntry(
        "act-252", "PA Act 252 - provider disclosures", "Ley 252 de PA - divulgaciones del proveedor",
        "PA Act 252 (2023)",
        "Providers must give required billing disclosures; a missing notice can support a PA Insurance Department review.",
        "Los proveedores deben dar las divulgaciones de facturación requeridas; un aviso faltante puede apoyar una revisión del Departamento de Seguros de PA.",
        listOf("surprise billing", "disclosure")
    )

    /** Deterministic: every token must match, title > topics > citation > summary. */
    fun search(query: String): List<StatuteSearchResult> {
        val tokens = query.lowercase().split(Regex("\\s+")).filter { it.isNotBlank() }
        if (tokens.isEmpty()) return emptyList()

        return entries.mapNotNull { entry ->
            val title = entry.titleEn.lowercase()
            val topics = entry.topics.joinToString(" ").lowercase()
            val citation = entry.citation.lowercase()
            val summary = (entry.summaryEn + " " + entry.summaryEs).lowercase()
            val haystack = listOf(title, topics, citation, summary).joinToString(" ")

            if (!tokens.all { token -> haystack.contains(token) }) return@mapNotNull null

            var score = 0
            tokens.forEach { token ->
                if (title.contains(token)) score += 3
                if (topics.contains(token)) score += 2
                if (citation.contains(token)) score += 2
                if (summary.contains(token)) score += 1
            }
            StatuteSearchResult(entry, score)
        }.sortedWith(compareByDescending<StatuteSearchResult> { it.score }.thenBy { it.entry.id })
    }

    /** Topic chips suggested for the current query (distinct, sorted). */
    fun suggestTopics(query: String): List<String> =
        search(query).flatMap { it.entry.topics }.distinct().sorted()
}
