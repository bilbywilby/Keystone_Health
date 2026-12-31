package com.keystone.health.ui.denial

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

@Composable
fun DenialSheetHeader(offlineBridgeReady: Boolean, totalMatches: Int) {
    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
        Column(modifier = Modifier.weight(1f)) {
            Text("CARC / RARC Denial Decoder", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.SemiBold)
            Text("$totalMatches matching remittance rule${if (totalMatches == 1) "" else "s"}", style = MaterialTheme.typography.bodyMedium)
        }
        Surface(shape = RoundedCornerShape(999.dp), color = if (offlineBridgeReady) MaterialTheme.colorScheme.secondaryContainer else MaterialTheme.colorScheme.errorContainer) {
            Text(if (offlineBridgeReady) "Local Rules" else "Degraded", modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp), style = MaterialTheme.typography.labelMedium)
        }
    }
}
