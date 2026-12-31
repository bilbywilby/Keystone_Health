package com.keystone.health.ui.denial

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun MatchedCodeSelectorRow(records: List<DenialCodeRecord>, selectedCode: DenialCodeRecord?, onSelect: (DenialCodeRecord) -> Unit) {
    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        records.forEach { record ->
            FilterChip(
                selected = selectedCode?.code == record.code,
                onClick = { onSelect(record) },
                label = { Text(record.code) },
            )
        }
    }
}
