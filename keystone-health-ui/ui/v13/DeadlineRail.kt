package com.keystone.health.ui.v13

// Deadline rail: circular time-remaining indicators for appeal windows,
// external review deadlines and the Act 85 of 2026 effective date. Tapping a
// badge opens a modal sheet with the statutory trigger and filing steps.
// The project pins material3 1.4.0, which has CircularProgressIndicator but
// no CircularWavyProgressIndicator (wavy indicators are 1.5.0+).

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Event
import androidx.compose.material.icons.outlined.Gavel
import androidx.compose.material.icons.outlined.Schedule
import androidx.compose.material.icons.outlined.Warning
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DeadlineRail(
    rows: List<TimelineRow>,
    todayIso: String,
    language: V13Language = V13Language.EN,
    contentPadding: PaddingValues = PaddingValues(horizontal = 16.dp),
    modifier: Modifier = Modifier
) {
    var selected by remember { mutableStateOf<TimelineRow?>(null) }

    LazyRow(
        modifier = modifier
            .fillMaxWidth()
            .testTag("v13-deadline-rail"),
        contentPadding = contentPadding,
        horizontalArrangement = Arrangement.spacedBy(10.dp)
    ) {
        item(key = "act85") { Act85RailCard(todayIso, language) }
        items(rows, key = { it.item.id }) { row ->
            DeadlineRailBadge(
                row = row,
                todayIso = todayIso,
                onClick = { selected = row }
            )
        }
    }

    selected?.let { row ->
        DeadlineDetailSheet(
            row = row,
            todayIso = todayIso,
            language = language,
            onDismiss = { selected = null }
        )
    }
}

@Composable
private fun Act85RailCard(todayIso: String, language: V13Language) {
    val status = act85Status(todayIso)
    val fraction = act85ProgressFraction(todayIso)
    val effective = status == StatuteEffectiveStatus.EFFECTIVE
    Surface(
        modifier = Modifier
            .width(132.dp)
            .testTag("v13-rail-act85"),
        shape = MaterialTheme.shapes.medium,
        color = if (effective) {
            MaterialTheme.colorScheme.primaryContainer
        } else {
            MaterialTheme.colorScheme.surfaceContainerHighest
        },
        contentColor = if (effective) {
            MaterialTheme.colorScheme.onPrimaryContainer
        } else {
            MaterialTheme.colorScheme.onSurface
        }
    ) {
        Column(
            modifier = Modifier.padding(10.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            Box(Modifier.size(48.dp), contentAlignment = Alignment.Center) {
                CircularProgressIndicator(
                    progress = { fraction },
                    modifier = Modifier.size(48.dp),
                    strokeWidth = 5.dp,
                    trackColor = MaterialTheme.colorScheme.outlineVariant
                )
                Icon(
                    imageVector = if (effective) Icons.Outlined.Event else Icons.Outlined.Schedule,
                    contentDescription = null,
                    modifier = Modifier.size(18.dp)
                )
            }
            Text(
                text = "Act 85 of 2026",
                style = MaterialTheme.typography.labelMedium,
                fontWeight = FontWeight.SemiBold,
                textAlign = TextAlign.Center
            )
            Text(
                text = "$ACT85_EFFECTIVE_ISO · ${status.label(language)}",
                style = MaterialTheme.typography.labelSmall,
                fontFamily = FontFamily.Monospace,
                textAlign = TextAlign.Center
            )
        }
    }
}

@Composable
private fun DeadlineRailBadge(
    row: TimelineRow,
    todayIso: String,
    onClick: () -> Unit
) {
    val fraction = railRemainingFraction(row.item.dueIso, todayIso)
    val days = daysUntil(row.item.dueIso, todayIso)
    val flagged = row.urgency == Urgency.OVERDUE || row.urgency == Urgency.DUE_SOON
    val container = if (flagged) {
        MaterialTheme.colorScheme.errorContainer
    } else {
        MaterialTheme.colorScheme.primaryContainer
    }
    val content = if (flagged) {
        MaterialTheme.colorScheme.onErrorContainer
    } else {
        MaterialTheme.colorScheme.onPrimaryContainer
    }

    Surface(
        onClick = onClick,
        modifier = Modifier
            .width(132.dp)
            .testTag("v13-rail-${row.item.id}"),
        shape = MaterialTheme.shapes.medium,
        color = container,
        contentColor = content
    ) {
        Column(
            modifier = Modifier.padding(10.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            Box(Modifier.size(48.dp), contentAlignment = Alignment.Center) {
                CircularProgressIndicator(
                    progress = { fraction },
                    modifier = Modifier.size(48.dp),
                    strokeWidth = 5.dp,
                    trackColor = content.copy(alpha = 0.2f)
                )
                Text(
                    text = if (days < 0) "${-days}d" else "${days}d",
                    style = MaterialTheme.typography.labelMedium,
                    fontFamily = FontFamily.Monospace,
                    fontWeight = FontWeight.SemiBold
                )
            }
            Icon(
                imageVector = if (flagged) Icons.Outlined.Warning else Icons.Outlined.Gavel,
                contentDescription = null,
                modifier = Modifier.size(14.dp)
            )
            Text(
                text = row.item.title,
                style = MaterialTheme.typography.labelSmall,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
                textAlign = TextAlign.Center
            )
            Text(
                text = row.item.dueIso,
                style = MaterialTheme.typography.labelSmall,
                fontFamily = FontFamily.Monospace
            )
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun DeadlineDetailSheet(
    row: TimelineRow,
    todayIso: String,
    language: V13Language,
    onDismiss: () -> Unit
) {
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = false)
    val days = daysUntil(row.item.dueIso, todayIso)

    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = sheetState,
        modifier = Modifier.testTag("v13-deadline-sheet")
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 20.dp)
                .padding(bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(
                    imageVector = if (days < 0) Icons.Outlined.Warning else Icons.Outlined.Event,
                    contentDescription = null
                )
                Spacer(Modifier.width(8.dp))
                Text(
                    text = row.item.title,
                    style = MaterialTheme.typography.titleLarge,
                    fontWeight = FontWeight.SemiBold,
                    modifier = Modifier.weight(1f)
                )
            }

            Row(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                V13UrgencyBadge(row.urgency, language)
                Text(
                    text = row.item.dueIso,
                    style = MaterialTheme.typography.bodyMedium,
                    fontFamily = FontFamily.Monospace
                )
                Text(
                    text = if (days < 0) {
                        localized("${-days} day(s) overdue", "${-days} día(s) vencidos", language)
                    } else {
                        localized("$days day(s) remaining", "$days día(s) restantes", language)
                    },
                    style = MaterialTheme.typography.bodySmall
                )
            }

            V13SectionTitle(localized("Statutory trigger", "Disparador legal", language))
            Text(
                text = statutoryTrigger(row.item.kind, language),
                style = MaterialTheme.typography.bodyMedium
            )

            V13SectionTitle(localized("Filing steps", "Pasos de presentación", language))
            filingSteps(row.item.kind, language).forEachIndexed { index, step ->
                Row(verticalAlignment = Alignment.Top) {
                    Text(
                        text = "${index + 1}.",
                        style = MaterialTheme.typography.labelLarge,
                        fontFamily = FontFamily.Monospace
                    )
                    Spacer(Modifier.width(6.dp))
                    Text(text = step, style = MaterialTheme.typography.bodyMedium)
                }
            }

            if (row.item.detail.isNotBlank()) {
                Text(
                    text = row.item.detail,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }

            V13Disclaimer(language)

            OutlinedButton(onClick = onDismiss, modifier = Modifier.fillMaxWidth()) {
                Text(localized("Close", "Cerrar", language))
            }
        }
    }
}
