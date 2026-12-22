package com.keystone.health.ui.v13

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun BillMapView(modifier: Modifier = Modifier) {
    Column(modifier = modifier.padding(16.dp)) {
        Text("BillMapView", style = MaterialTheme.typography.titleMedium)
    }
}

@Composable
fun BillMapRegionCard(modifier: Modifier = Modifier) {
    Column(modifier = modifier.padding(16.dp)) {
        Text("BillMapRegionCard", style = MaterialTheme.typography.titleMedium)
    }
}
