package com.keystone.health.ui.v13

// Add-on #9 UI: Plan Comparison Board. PrimaryScrollableTabRow switches the
// comparison dimension; each metric is a ListItem card where the best-value
// plan(s) get a secondaryContainer highlight and a "Best" badge.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Badge
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.ListItem
import androidx.compose.material3.ListItemDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.PrimaryScrollableTabRow
import androidx.compose.material3.Surface
import androidx.compose.material3.Tab
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PlanComparisonView(
    plans: List<HealthPlanOption> = KeystoneV13Samples.healthPlans,
    language: V13Language = V13Language.EN,
    onSelectPlan: (HealthPlanOption) -> Unit = {},
    modifier: Modifier = Modifier
) {
    val activePlans = remember(plans) { plans.take(PlanComparisonBuilder.MAX_COMPARED_PLANS) }
    val allRows = remember(activePlans) { PlanComparisonBuilder.buildRows(activePlans) }
    var selectedTabIndex by rememberSaveable { mutableIntStateOf(0) }
    val tabs = PlanComparisonTab.entries
    val currentTab = tabs[selectedTabIndex]
    val visibleRows = remember(allRows, currentTab) {
        if (currentTab == PlanComparisonTab.ALL) {
            allRows
        } else {
            allRows.filter { it.tab == currentTab }
        }
    }

    Column(
        modifier = modifier
            .fillMaxSize()
            .testTag("v13-plans")
    ) {
        PrimaryScrollableTabRow(
            selectedTabIndex = selectedTabIndex,
            edgePadding = 16.dp
        ) {
            tabs.forEachIndexed { index, tab ->
                Tab(
                    selected = selectedTabIndex == index,
                    onClick = { selectedTabIndex = index },
                    text = {
                        Text(
                            text = tab.label(language),
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                )
            }
        }

        if (activePlans.isEmpty()) {
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(24.dp),
                verticalArrangement = Arrangement.Center,
                horizontalAlignment = Alignment.CenterHorizontally
            ) {
                Text(
                    text = localized(
                        "Add up to 3 Pennsylvania plans to compare them side by side.",
                        "Agrega hasta 3 planes de Pensilvania para compararlos lado a lado.",
                        language
                    ),
                    style = MaterialTheme.typography.bodyLarge
                )
            }
            return@Column
        }

        LazyColumn(
            modifier = Modifier.fillMaxSize(),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            item(key = "plan-header") {
                PlanHeaderStrip(
                    plans = activePlans,
                    language = language,
                    onSelectPlan = onSelectPlan
                )
            }
            items(visibleRows, key = { it.id }) { row ->
                MetricComparisonCard(
                    plans = activePlans,
                    row = row,
                    language = language
                )
            }
            item(key = "plans-disclaimer") { V13Disclaimer(language) }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun PlanHeaderStrip(
    plans: List<HealthPlanOption>,
    language: V13Language,
    onSelectPlan: (HealthPlanOption) -> Unit
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        plans.forEach { plan ->
            Surface(
                onClick = { onSelectPlan(plan) },
                modifier = Modifier.weight(1f),
                shape = MaterialTheme.shapes.medium,
                color = MaterialTheme.colorScheme.surfaceContainerHigh
            ) {
                Column(
                    modifier = Modifier.padding(10.dp),
                    verticalArrangement = Arrangement.spacedBy(2.dp)
                ) {
                    Text(
                        text = plan.metalTier.label.uppercase(),
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.primary,
                        fontWeight = FontWeight.Bold
                    )
                    Text(
                        text = plan.carrierName,
                        style = MaterialTheme.typography.titleSmall,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                    Text(
                        text = plan.planName,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                }
            }
        }
    }
}

@Composable
private fun MetricComparisonCard(
    plans: List<HealthPlanOption>,
    row: ComparisonMetricRow,
    language: V13Language
) {
    Card(
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surfaceContainerLow
        ),
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(modifier = Modifier.fillMaxWidth()) {
            ListItem(
                headlineContent = {
                    Text(text = row.label(language), fontWeight = FontWeight.SemiBold)
                },
                supportingContent = { Text(row.subtitle(language)) },
                colors = ListItemDefaults.colors(
                    containerColor = MaterialTheme.colorScheme.surfaceContainerLow
                )
            )
            HorizontalDivider()

            plans.forEachIndexed { index, plan ->
                val rawValue = row.values.firstOrNull { it.first == plan.planId }?.second
                val formatted = rawValue?.let { formatPlanMetric(it, row.format) } ?: "—"
                val isBest = row.isBest(plan.planId)

                ListItem(
                    headlineContent = {
                        Text(
                            text = "${plan.carrierName} (${plan.metalTier.label})",
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                            fontWeight = if (isBest) FontWeight.Bold else FontWeight.Normal
                        )
                    },
                    trailingContent = {
                        Row(
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            if (isBest) {
                                Badge(
                                    containerColor = MaterialTheme.colorScheme.primaryContainer,
                                    contentColor = MaterialTheme.colorScheme.onPrimaryContainer,
                                    modifier = Modifier.semantics {
                                        contentDescription = "Best value for ${row.label(V13Language.EN)}"
                                    }
                                ) {
                                    Text(localized("Best", "Mejor", language))
                                }
                            }
                            Text(
                                text = formatted,
                                style = MaterialTheme.typography.titleSmall,
                                fontWeight = if (isBest) FontWeight.Bold else FontWeight.Medium
                            )
                        }
                    },
                    colors = ListItemDefaults.colors(
                        containerColor = if (isBest) {
                            MaterialTheme.colorScheme.secondaryContainer
                        } else {
                            MaterialTheme.colorScheme.surfaceContainerLow
                        },
                        headlineColor = if (isBest) {
                            MaterialTheme.colorScheme.onSecondaryContainer
                        } else {
                            MaterialTheme.colorScheme.onSurface
                        },
                        trailingIconColor = if (isBest) {
                            MaterialTheme.colorScheme.onSecondaryContainer
                        } else {
                            MaterialTheme.colorScheme.onSurface
                        }
                    )
                )
                if (index < plans.lastIndex) {
                    HorizontalDivider()
                }
            }
        }
    }
}
