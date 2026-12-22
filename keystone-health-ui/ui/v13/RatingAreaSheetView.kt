package com.keystone.health.ui.v13

// Rating-area sheet UI: a FilterChip row across RA1-RA9, the real 67-county
// list, and a ModalBottomSheet comparing plan tiers and rate-filing variances
// without leaving the claim view. material3 1.4.0 has no SegmentedListItem, so
// the sheet uses SegmentedButton for the tier and ListItem rows below it.

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.Button
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.ListItem
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.keystone.health.ui.audit.MetalTier
import com.keystone.health.ui.audit.PaRateFiling
import com.keystone.health.ui.audit.PaRateFilings

private val ACA_TIERS = listOf(MetalTier.BRONZE, MetalTier.SILVER, MetalTier.GOLD)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun RatingAreaSheetView(
    language: V13Language = V13Language.EN,
    filings: List<PaRateFiling> = PaRateFilings.samples,
    modifier: Modifier = Modifier
) {
    var state by remember { mutableStateOf(RatingAreaSheetState()) }
    var showSheet by rememberSaveable { mutableStateOf(false) }
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)

    val counties = remember(state.effectiveAreas) { state.visibleCounties() }
    val variances = remember(state.effectiveAreas, filings) {
        ratingAreaVariances(filings, state.effectiveAreas)
    }

    Column(
        modifier = modifier
            .fillMaxSize()
            .testTag("v13-rating-areas")
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .horizontalScroll(rememberScrollState())
                .padding(horizontal = 16.dp, vertical = 8.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            FilterChip(
                selected = state.selectedAreas.isEmpty(),
                onClick = { state = state.copy(selectedAreas = emptySet()) },
                label = { Text(localized("All", "Todos", language)) }
            )
            PaRatingAreaCatalog.areas.forEach { area ->
                FilterChip(
                    selected = area in state.selectedAreas,
                    onClick = { state = state.toggleArea(area) },
                    label = { Text("RA$area") },
                    modifier = Modifier.semantics {
                        contentDescription = "Rating area $area"
                    }
                )
            }
        }

        Text(
            text = localized(
                "${counties.size} counties across ${state.effectiveAreas.size} rating area(s)",
                "${counties.size} condados en ${state.effectiveAreas.size} área(s) de tarifa",
                language
            ),
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(horizontal = 16.dp)
        )

        Button(
            onClick = { showSheet = true },
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp)
                .testTag("v13-rating-open-sheet")
        ) {
            Text(
                localized(
                    "Compare plan tiers & rate filings",
                    "Comparar niveles de plan y tarifas",
                    language
                )
            )
        }

        HorizontalDivider()

        LazyColumn(
            modifier = Modifier.fillMaxSize(),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            items(counties, key = { it.fips }) { county ->
                ListItem(
                    headlineContent = { Text(county.county) },
                    supportingContent = {
                        Text(
                            text = "${county.regionLabel} · FIPS ${county.fips}",
                            style = MaterialTheme.typography.bodySmall
                        )
                    },
                    trailingContent = {
                        Surface(
                            shape = MaterialTheme.shapes.small,
                            color = MaterialTheme.colorScheme.secondaryContainer,
                            contentColor = MaterialTheme.colorScheme.onSecondaryContainer
                        ) {
                            Text(
                                text = "RA${county.ratingArea}",
                                modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
                                style = MaterialTheme.typography.labelMedium
                            )
                        }
                    }
                )
            }
        }
    }

    if (showSheet) {
        ModalBottomSheet(
            onDismissRequest = { showSheet = false },
            sheetState = sheetState
        ) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 20.dp)
                    .padding(bottom = 24.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                Text(
                    text = localized("Rating-area comparison", "Comparación por área de tarifa", language),
                    style = MaterialTheme.typography.titleLarge
                )
                Text(
                    text = localized(
                        "Areas: ${state.effectiveAreas.sorted().joinToString(", ") { "RA$it" }}",
                        "Áreas: ${state.effectiveAreas.sorted().joinToString(", ") { "RA$it" }}",
                        language
                    ),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )

                SingleChoiceSegmentedButtonRow(modifier = Modifier.fillMaxWidth()) {
                    ACA_TIERS.forEachIndexed { index, tier ->
                        SegmentedButton(
                            selected = state.selectedTier == tier,
                            onClick = {
                                state = state.copy(
                                    selectedTier = if (state.selectedTier == tier) null else tier
                                )
                            },
                            shape = SegmentedButtonDefaults.itemShape(
                                index = index,
                                count = ACA_TIERS.size
                            )
                        ) {
                            Text(tier.label)
                        }
                    }
                }

                val visible = variances.filter {
                    state.selectedTier == null || it.metalTier == state.selectedTier
                }
                if (visible.isEmpty()) {
                    Text(
                        text = localized(
                            "No rate filings for these areas yet.",
                            "Aún no hay presentaciones de tarifas para estas áreas.",
                            language
                        ),
                        style = MaterialTheme.typography.bodyMedium
                    )
                } else {
                    visible.forEach { variance ->
                        ListItem(
                            headlineContent = { Text("RA${variance.ratingArea} · ${variance.metalTier.label}") },
                            supportingContent = {
                                Text(
                                    text = localized(
                                        "Requested ${variance.requestedPct.toPlainString()}% · approved ${variance.approvedPct.toPlainString()}%",
                                        "Solicitado ${variance.requestedPct.toPlainString()}% · aprobado ${variance.approvedPct.toPlainString()}%",
                                        language
                                    ),
                                    style = MaterialTheme.typography.bodySmall
                                )
                            },
                            trailingContent = {
                                Text(
                                    text = variance.variancePct.toPlainString() + " pp",
                                    style = MaterialTheme.typography.labelMedium,
                                    color = if (variance.variancePct.signum() > 0) {
                                        MaterialTheme.colorScheme.error
                                    } else {
                                        MaterialTheme.colorScheme.primary
                                    }
                                )
                            }
                        )
                    }
                }

                HorizontalDivider()
                Text(
                    text = localized(
                        "This sheet stays inside the claim view - filtering it never navigates away.",
                        "Esta hoja permanece dentro de la vista del reclamo: filtrarla nunca navega fuera.",
                        language
                    ),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                OutlinedButton(
                    onClick = { showSheet = false },
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(localized("Close", "Cerrar", language))
                }
            }
        }
    }
}
