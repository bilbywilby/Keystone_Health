package com.keystone.health.ui.v13

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Card
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun RatingAreaSheetView(
    language: V13Language = V13Language.EN,
    modifier: Modifier = Modifier
) {
    var selectedArea by remember { mutableStateOf<Int?>(null) }
    val counties = if (selectedArea == null) PaRatingAreaCatalog.counties else PaRatingAreaCatalog.countiesFor(selectedArea!!)

    Column(modifier = modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(localized("PA Rating Areas (RA1–RA9)", "Áreas de calificación de PA (RA1–RA9)", language), style = MaterialTheme.typography.titleLarge)
        Text(
            localized("County-to-rating-area mapping (public data). No personal data.", "Asignación de condado a área de calificación (datos públicos). Sin datos personales.", language),
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            FilterChip(selected = selectedArea == null, onClick = { selectedArea = null }, label = { Text(localized("All", "Todos", language)) })
        }
        LazyColumn(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            item {
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp), modifier = Modifier.fillMaxWidth()) {
                    PaRatingAreaCatalog.areas.take(5).forEach { area ->
                        FilterChip(selected = selectedArea == area, onClick = { selectedArea = if (selectedArea == area) null else area }, label = { Text("RA$area") })
                    }
                }
            }
            item {
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp), modifier = Modifier.fillMaxWidth()) {
                    PaRatingAreaCatalog.areas.drop(5).forEach { area ->
                        FilterChip(selected = selectedArea == area, onClick = { selectedArea = if (selectedArea == area) null else area }, label = { Text("RA$area") })
                    }
                }
            }
            items(counties, key = { it.fips }) { county ->
                Card(modifier = Modifier.fillMaxWidth()) {
                    Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                        Text("${county.county} (RA${county.ratingArea})", style = MaterialTheme.typography.titleSmall)
                        Text(county.regionLabel, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Text("FIPS ${county.fips}", style = MaterialTheme.typography.labelSmall)
                    }
                }
            }
        }
    }
}

@Composable
fun ImprovedCountyCostComparator(modifier: Modifier = Modifier) {
    Column(modifier = modifier.padding(16.dp)) {
        Text("County cost comparator", style = MaterialTheme.typography.titleMedium)
    }
}

@Composable
fun CountyPremiumCard(modifier: Modifier = Modifier) {
    Column(modifier = modifier.padding(16.dp)) {
        Text("County premium", style = MaterialTheme.typography.titleMedium)
    }
}
