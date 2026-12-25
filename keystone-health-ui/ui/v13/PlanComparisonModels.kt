package com.keystone.health.ui.v13

import com.keystone.health.ui.audit.MetalTier

// Add-on #9 plan comparison models: up to three PA plans, metric rows with a
// preference direction, exact-cent best-value evaluation and deterministic
// locale-independent formatting. Pure Kotlin/JDK.

enum class PlanComparisonTab(val labelEn: String, val labelEs: String) {
    ALL("All metrics", "Todas las métricas"),
    COSTS("Costs", "Costos"),
    OOP("Deductible & OOP", "Deducible y máximo"),
    NETWORK("Network", "Red");

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)
}

data class HealthPlanOption(
    val planId: String,
    val carrierName: String,
    val planName: String,
    val metalTier: MetalTier,
    val monthlyPremiumCents: Long,
    val annualDeductibleCents: Long,
    val oopMaxCents: Long,
    val primaryCareCopayCents: Long,
    val networkProviderCount: Int
) {
    init {
        require(planId.isNotBlank()) { "planId must not be blank" }
        require(carrierName.isNotBlank()) { "carrierName must not be blank" }
        require(
            monthlyPremiumCents >= 0 && annualDeductibleCents >= 0 &&
                oopMaxCents >= 0 && primaryCareCopayCents >= 0 && networkProviderCount >= 0
        ) { "amounts must be non-negative" }
    }

    val annualPremiumCents: Long get() = monthlyPremiumCents * 12L
}

enum class MetricPreference {
    LOWER_IS_BETTER,
    HIGHER_IS_BETTER
}

enum class MetricFormat { MONEY, COUNT }

/** Locale-independent thousands grouping for provider counts. */
fun formatProviderCount(count: Long): String =
    count.toString().reversed().chunked(3).joinToString(",").reversed()

fun formatPlanMetric(value: Long, format: MetricFormat): String = when (format) {
    MetricFormat.MONEY -> formatUsdCents(value)
    MetricFormat.COUNT -> formatProviderCount(value)
}

data class ComparisonMetricRow(
    val id: String,
    val tab: PlanComparisonTab,
    val labelEn: String,
    val labelEs: String,
    val subtitleEn: String,
    val subtitleEs: String,
    val preference: MetricPreference,
    val format: MetricFormat,
    val values: List<Pair<String, Long>>
) {
    init {
        require(id.isNotBlank()) { "id must not be blank" }
        require(values.isNotEmpty()) { "a metric row needs at least one plan value" }
    }

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)

    fun subtitle(language: V13Language): String = localized(subtitleEn, subtitleEs, language)

    val bestValue: Long?
        get() = when (preference) {
            MetricPreference.LOWER_IS_BETTER -> values.minOfOrNull { it.second }
            MetricPreference.HIGHER_IS_BETTER -> values.maxOfOrNull { it.second }
        }

    /** True for every plan that ties on the best value, not just the first. */
    fun isBest(planId: String): Boolean {
        val target = bestValue ?: return false
        return values.firstOrNull { it.first == planId }?.second == target
    }
}

object PlanComparisonBuilder {

    const val MAX_COMPARED_PLANS: Int = 3

    fun buildRows(plans: List<HealthPlanOption>): List<ComparisonMetricRow> {
        val active = plans.take(MAX_COMPARED_PLANS)
        if (active.isEmpty()) return emptyList()

        return listOf(
            ComparisonMetricRow(
                id = "monthly_premium",
                tab = PlanComparisonTab.COSTS,
                labelEn = "Monthly premium",
                labelEs = "Prima mensual",
                subtitleEn = "Billed before any subsidy adjustments",
                subtitleEs = "Facturada antes de ajustes de subsidio",
                preference = MetricPreference.LOWER_IS_BETTER,
                format = MetricFormat.MONEY,
                values = active.map { it.planId to it.monthlyPremiumCents }
            ),
            ComparisonMetricRow(
                id = "annual_premium",
                tab = PlanComparisonTab.COSTS,
                labelEn = "Annual premium (12 mo)",
                labelEs = "Prima anual (12 meses)",
                subtitleEn = "Yearly fixed cost",
                subtitleEs = "Costo fijo anual",
                preference = MetricPreference.LOWER_IS_BETTER,
                format = MetricFormat.MONEY,
                values = active.map { it.planId to it.annualPremiumCents }
            ),
            ComparisonMetricRow(
                id = "pcp_copay",
                tab = PlanComparisonTab.COSTS,
                labelEn = "Primary care copay",
                labelEs = "Copago de atención primaria",
                subtitleEn = "In-network office visit",
                subtitleEs = "Visita en la red",
                preference = MetricPreference.LOWER_IS_BETTER,
                format = MetricFormat.MONEY,
                values = active.map { it.planId to it.primaryCareCopayCents }
            ),
            ComparisonMetricRow(
                id = "deductible",
                tab = PlanComparisonTab.OOP,
                labelEn = "Individual deductible",
                labelEs = "Deducible individual",
                subtitleEn = "Amount paid before coinsurance starts",
                subtitleEs = "Monto pagado antes del coaseguro",
                preference = MetricPreference.LOWER_IS_BETTER,
                format = MetricFormat.MONEY,
                values = active.map { it.planId to it.annualDeductibleCents }
            ),
            ComparisonMetricRow(
                id = "oop_max",
                tab = PlanComparisonTab.OOP,
                labelEn = "Out-of-pocket maximum",
                labelEs = "Máximo de bolsillo",
                subtitleEn = "Hard annual ceiling for covered in-network care",
                subtitleEs = "Tope anual para atención cubierta en la red",
                preference = MetricPreference.LOWER_IS_BETTER,
                format = MetricFormat.MONEY,
                values = active.map { it.planId to it.oopMaxCents }
            ),
            ComparisonMetricRow(
                id = "network_size",
                tab = PlanComparisonTab.NETWORK,
                labelEn = "In-network providers",
                labelEs = "Proveedores en la red",
                subtitleEn = "Count of local doctors and facilities in the PA rating area",
                subtitleEs = "Médicos e instalaciones locales en el área de tarifa de PA",
                preference = MetricPreference.HIGHER_IS_BETTER,
                format = MetricFormat.COUNT,
                values = active.map { it.planId to it.networkProviderCount.toLong() }
            )
        )
    }
}
