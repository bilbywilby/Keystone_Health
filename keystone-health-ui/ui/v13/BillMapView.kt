package com.keystone.health.ui.v13

import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.keystone.health.ui.v13.BillMapModels.BillMapEntry
import com.keystone.health.ui.v13.BillMapModels.BillMapRegionGroup
import com.keystone.health.ui.v13.BillMapModels.NumberFormatterHALF_UP
import com.keystone.health.ui.v13.V13Language

/** UI for the Pennsylvania Bill Map Tracker add-on.
 *  Users can submit anonymized bill amounts by region,
 *  and view a summary map of regional billing data.
 */
@Composable
fun BillMapView(
    language: V13Language = V13Language.EN,
    modifier: Modifier = Modifier
) {
    // Sample/local data for demonstration; in production this would read from
    // a repository or user-submitted entries.
    val billEntries by remember {
        mutableStateOf(
            listOf(
                BillMapEntry(
                    entryId = "sub-001",
                    region = "Philadelphia",
                    amountCents = 1250,
                    serviceCode = "99213",
                    serviceDescriptionEn = "Office visit",
                    serviceDescriptionEs = "Consulta office",
                    submissionDate = LocalDate.now(),
                    language = language
                ),
                BillMapEntry(
                    entryId = "sub-002",
                    region = "Pittsburgh",
                    amountCents = 890,
                    serviceCode = "99214",
                    serviceDescriptionEn = "Follow-up visit",
                    serviceDescriptionEs = "Consulta de seguimiento",
                    submissionDate = LocalDate.now(),
                    language = language
                ),
                BillMapEntry(
                    entryId = "sub-003",
                    region = "Philadelphia",
                    amountCents = 2100,
                    serviceCode = "J1050",
                    serviceDescriptionEn = "Durable medical equipment",
                    serviceDescriptionEs = "Equipo médico duradero",
                    submissionDate = LocalDate.now(),
                    language = language
                )
            )
        )
    }

    val groups by remember {
        // Group entries by region
        billEntries.groupBy { it.region }
            .entries
            .sortedBy { (region, _) -> region }
            .map { (region, entries) ->
                BillMapRegionGroup(
                    region = region,
                    entries = entries,
                    totalCents = entries.sumBy { it.amountCents },
                    entryCount = entries.size
                )
            }
    }

    val scrollState = rememberScrollState()

    Column(
        modifier = modifier.fillMaxSize().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
        horizontalAlignment = Alignment.CenterStart
    ) {
        // Header
        Text(
            text = localized("Pennsylvania Bill Map Tracker", "Trackeador de Facturas de Pensilvania", language),
            style = MaterialTheme.typography.headlineSmall,
            fontWeight = FontWeight.SemiBold,
            alignment = Alignment.Center
        )

        Text(
            text = localized(
                "Submit anonymous medical bills by Pennsylvania region to compare pricing and track regional costs.",
                "Envie facturas medicas anónimas por región de Pensilvania para comparar precios y seguir los costos regionales.",
                language
            ),
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            alignment = Alignment.Center
        )

        Divider(modifier = Modifier.height(1.dp), color = MaterialTheme.colorScheme.divider)

        // Region groups list
        if (groups.isEmpty()) {
            Text(
                text = localized("No bill entries yet. Submit your first anonymous bill below.", "Aún no hay entradas de facturas. Envie su primera factura anónima abajo.", language),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                alignment = Alignment.Center
            )
        } else {
            LazyColumn(
                modifier = Modifier.fillMaxSize().verticalScroll(scrollState),
                contentPadding = PaddingValues(8.dp),
                verticalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                items(groups) { group ->
                    BillMapRegionCard(group = group, language = language)
                }
            }
        }

        Spacer(modifier = Modifier.height(8.dp))

        // Submit new bill card
        ElevatedCard(
            onClick = {},
            modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp),
            elevation = 1.dp,
            shadowColor = MaterialTheme.colorScheme.shadow
        ) {
            ListItem(
                leadingContent = {
                    Icon(
                        Icons.Outlined.Outlined.Add,
                        contentDescription = localized("Submit bill", "Enviar factura", language),
                        tint = MaterialTheme.colorScheme.primary
                    )
                },
                headlineContent = {
                    Text(
                        text = localized("Submit Anonymous Bill", "Enviar Factura Anónima", language),
                        style = MaterialTheme.typography.titleSmall,
                        fontWeight = FontWeight.SemiBold
                    )
                },
                supportingContent = {
                    Text(
                        text = localized(
                            "Add your bill amount and region to the Pennsylvania map. No personal information is stored.",
                            "Añada su monto y región de factura al mapa de Pensilvania. No se almacena información personal.",
                            language
                        ),
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                )
            )
        }
    }
}

/** Card displaying a region's bill summary. */
@Composable
fun BillMapRegionCard(
    group: BillMapRegionGroup,
    language: V13Language = V13Language.EN
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(4.dp),
        verticalAlignment = Alignment.CenterVertically,
        arrangement = Arrangement.SpaceBetween
    ) {
        Column(
            modifier = Modifier.fillMaxWeight(),
            verticalArrangement = Arrangement.Center,
            horizontalAlignment = Alignment.Start
        ) {
            Text(
                text = group.region,
                style = MaterialTheme.typography.titleSmall,
                fontWeight = FontWeight.Medium,
                color = MaterialTheme.colorScheme.primary
            )
            Text(
                text = localized(
                    "• ${amount} average • ${count} submissions",
                    "• ${promedio} promedio • ${cantidad} envios",
                    language
                ).replace("${amount}", group.averageCents().toString()).replace("${count}", group.entryCount.toString()),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }

        // Amount badge
        Text(
            text = "${group.totalCents.toString()}¢ total",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.primary
        )
    }
}
