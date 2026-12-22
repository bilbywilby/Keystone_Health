package com.keystone.health.ui.v13

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.width
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import java.time.LocalDate

@Composable
fun DeadlineRailView(
    todayIso: String = java.time.LocalDate.now().toString(),
    modifier: Modifier = Modifier.fillMaxSize(),
) {
    val today = LocalDate.parse(todayIso)
    val railHeight = 200.dp

    Surface(
        modifier = modifier.fillMaxWidth(),
        color = MaterialTheme.colorScheme.surface,
        elevation = 8.dp,
    ) {
        Column(
            modifier = Modifier.height(railHeight),
            verticalArrangement = Arrangement.spacedBy(16.dp),
            horizontalAlignment = Alignment.Start,
        ) {
            // Act 85 status badge
            DeadlineKPIs(today = today)

            // Timeline rail with statute deadlines
            DeadlineRail(today = today)

            // Filing steps selector
            FilingStepsSelector(today = today)
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun DeadlineKPIs(today: LocalDate) {
    val act85Status = act85StatusString(today)
    val daysUntil = daysUntilIso("2027-01-15", todayIso = today.toString())
    val remainingFraction = railRemainingFraction("2027-01-15", todayIso = today.toString())

    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(horizontalAlignment = Alignment.Start) {
            Text(
                text = "Act 85 Status: ${act85Status}",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurface,
            )
            Text(
                text = "${daysUntil} days until 2027-01-15",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }

        // Progress circle indicator
        var circularProgress by remember { mutableStateOf(0f) }
        // Simulate animated progress
        circularProgress = if (daysUntil.toInt() > 0) {
            (1f - (daysUntil.value / 90f)).coerceIn(0f, 1f)
        } else 0f

        CircularProgressIndicator(
            progress = circularProgress,
            modifier = Modifier.size(40.dp),
            color = MaterialTheme.colorScheme.primary,
        )
    }
}

@Composable
private fun DeadlineRail(today: LocalDate) {
    // Circular indicator for Act 85 effective date
    val act85DaysRemaining = daysUntil(ACT85_EFFECTIVE_ISO, today.toString())

    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.SpaceBetween,
    ) {
        // Left: Days remaining indicator
        Column(
            verticalArrangement = Arrangement.Center,
            crossAlignment = Alignment.CenterVertically,
        ) {
            Text(
                text = "${act85DaysRemaining}d",
                style = MaterialTheme.typography.displaySmall,
                color = MaterialTheme.colorScheme.primary,
            )
            Text(
                text = "Days to Act 85",
                style = MaterialTheme.typography.caption,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }

        // Center: Statute effective status badge
        val status = act85Status(today.toString())
        Surface(
            color = when (status) {
                "Effective" -> MaterialTheme.colorScheme.successContainer
                else -> MaterialTheme.colorScheme.secondaryContainer
            },
            shape = MaterialTheme.shapes.medium,
            modifier = Modifier.size(80.dp),
        ) {
            Text(
                text = status,
                style = MaterialTheme.typography.bodySmall,
                textAlignment = Alignment.Center,
                color = MaterialTheme.colorScheme.onSuccessContainer,
            )
        }

        // Right: Progress fraction
        val fraction = railRemainingFraction("2027-01-15", today.toString())
        Text(
            text = "${(fraction * 100f).toInt()}% remaining",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

@Composable
private fun FilingStepsSelector(today: LocalDate) {
    val kinds = DeadlineKind.entries
    val selectedKind by remember { mutableStateOf(kinds.first()) }

    FlowRow(
        verticalArrangement = Arrangement.Center,
        horizontalArrangement = Arrangement.SpaceEvenly,
    ) {
        kinds.forEach { kind ->
            FilledButton(
                selected = selectedKind == kind,
                onClick = { /* navigate to kind details */ },
                modifier = Modifier.weight(1f),
            ) {
                Text(kind.label(V13Language.EN))
            }
        }
    }
}