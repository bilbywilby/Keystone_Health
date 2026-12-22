package com.keystone.health.ui.v13

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun RatingAreaSheetView(modifier: Modifier = Modifier) {
    Column(modifier = modifier.padding(16.dp)) {
        Text("RatingAreaSheetView", style = MaterialTheme.typography.titleMedium)
    }
}

@Composable
fun ImprovedCountyCostComparator(modifier: Modifier = Modifier) {
    Column(modifier = modifier.padding(16.dp)) {
        Text("ImprovedCountyCostComparator", style = MaterialTheme.typography.titleMedium)
    }
}

@Composable
fun CountyPremiumCard(modifier: Modifier = Modifier) {
    Column(modifier = modifier.padding(16.dp)) {
        Text("CountyPremiumCard", style = MaterialTheme.typography.titleMedium)
    }
}
