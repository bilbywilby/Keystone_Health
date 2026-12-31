package com.keystone.health.ui.filter

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun DenialFilterRail(
    selectedCodeTypes: Set<String>,
    onToggleCodeType: (String) -> Unit,
    modifier: Modifier = Modifier,
) {
    val types = listOf("CARC", "RARC", "PR", "OA", "MA")
    Column(modifier = modifier.fillMaxWidth().padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text("Code Type", style = MaterialTheme.typography.titleMedium)
        LazyColumn(verticalArrangement = Arrangement.spacedBy(6.dp)) {
            items(types) { type ->
                FilterChip(
                    selected = type in selectedCodeTypes,
                    onClick = { onToggleCodeType(type) },
                    label = { Text(type) },
                )
            }
        }
    }
}

@Composable
fun chip(text: String, selected: Boolean, onClick: () -> Unit) {
    FilterChip(selected = selected, onClick = onClick, label = { Text(text) })
}
