package com.keystone.health.ui.rating

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Slider
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp

@Composable
fun RatingAreaPicker(ratingArea: String, onRatingAreaChanged: (String) -> Unit, modifier: Modifier = Modifier) {
    Column(modifier = modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        (1..9).forEach { ra ->
            val label = "RA$ra"
            AssistChip(
                onClick = { onRatingAreaChanged(label) },
                label = { Text(label) },
                modifier = Modifier.semantics { contentDescription = "Rating area $label" },
            )
        }
    }
}

@Composable
fun ratingAreaSelector(ratingArea: String, onRatingAreaChanged: (String) -> Unit) {
    RatingAreaPicker(ratingArea, onRatingAreaChanged)
}

@Composable
fun planYearSelector(planYear: Int, onPlanYearChanged: (Int) -> Unit) {
    Text("Plan Year: $planYear")
}

@Composable
fun localitySelector(locality: String, onLocalityChanged: (String) -> Unit) {
    Text("Locality: $locality")
}

@Composable
fun GPCISlider(value: Float, onValueChanged: (Float) -> Unit) {
    Slider(
        value = value,
        onValueChange = onValueChanged,
        modifier = Modifier.semantics { contentDescription = "GPCI sensitivity $value" },
    )
}
