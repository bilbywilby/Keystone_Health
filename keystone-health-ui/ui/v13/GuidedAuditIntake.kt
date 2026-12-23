package com.keystone.health.ui.v13

// Guided intake: three-step sheet to capture a bill or EOB.
// Pure Compose; no data leaves the device.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun GuidedAuditIntake(language: V13Language = V13Language.EN, modifier: Modifier = Modifier) {
    var open by rememberSaveable { mutableStateOf(false) }
    var step by rememberSaveable { mutableStateOf(1) }

    Column(
        modifier = modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text(
            localized("Guided Bill & EOB Intake", "Entrada guiada de factura y EOB", language),
            style = MaterialTheme.typography.titleMedium
        )
        Text(
            localized(
                "Walk through your bill and EOB one step at a time.",
                "Revise su factura y EOB paso a paso.",
                language
            ),
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )

        if (!open) {
            Button(onClick = { open = true; step = 1 }) {
                Text(localized("Start intake", "Comenzar entrada", language))
            }
        } else {
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(
                    modifier = Modifier.padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    Text(
                        localized("Intake · step $step of 3", "Entrada · paso $step de 3", language),
                        style = MaterialTheme.typography.titleSmall
                    )
                    LinearProgressIndicator(
                        progress = { step / 3f },
                        modifier = Modifier.fillMaxWidth()
                    )
                    when (step) {
                        1 -> Text(
                            localized("Choose bill or EOB", "Elija factura o EOB", language),
                            style = MaterialTheme.typography.bodyMedium
                        )
                        2 -> Text(
                            localized("Enter the amounts exactly as printed", "Ingrese los montos tal como aparecen", language),
                            style = MaterialTheme.typography.bodyMedium
                        )
                        else -> Text(
                            localized("Review what was found", "Revise lo encontrado", language),
                            style = MaterialTheme.typography.bodyMedium
                        )
                    }
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Button(
                            onClick = { step = minOf(3, step + 1) },
                            enabled = step < 3
                        ) {
                            Text(localized("Next", "Siguiente", language))
                        }
                        TextButton(onClick = { open = false; step = 1 }) {
                            Text(localized("Close", "Cerrar", language))
                        }
                    }
                }
            }
        }
    }
}
