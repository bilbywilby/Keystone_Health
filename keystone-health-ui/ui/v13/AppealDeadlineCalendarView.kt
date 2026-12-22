package com.keystone.health.ui.v13

// Add-on #3 UI: appeal deadline calendar. DatePicker for date jumping, a
// BadgedBox filter strip (the 1.4.0 DatePicker has no custom day-cell slot),
// and a day-tap ModalBottomSheet with the statutory trigger, filing steps,
// a draft-letter hand-off and a zero-permission calendar export.

import android.content.Context
import android.content.Intent
import android.provider.CalendarContract
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.DatePicker
import androidx.compose.material3.DatePickerDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.SelectableDates
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.rememberDatePickerState
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AppealDeadlineCalendarView(
    todayIso: String,
    language: V13Language = V13Language.EN,
    initialDeadline: AppealDeadline? = null,
    onDraftLetter: (AppealDeadline) -> Unit = {},
    modifier: Modifier = Modifier
) {
    val context = LocalContext.current
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)

    var deadlines by remember(initialDeadline) {
        val base = KeystoneV13Samples.appealDeadlines
        mutableStateOf(
            if (initialDeadline != null && base.none { it.id == initialDeadline.id }) {
                base + initialDeadline
            } else {
                base
            }
        )
    }
    var selectedDateIso by rememberSaveable { mutableStateOf(todayIso) }
    var activeFilter by rememberSaveable { mutableStateOf<AppealDeadlineKind?>(null) }
    var sheetDateIso by remember { mutableStateOf<String?>(null) }

    val state = remember(deadlines, selectedDateIso, activeFilter) {
        AppealCalendarState(
            deadlines = deadlines,
            selectedDateIso = selectedDateIso,
            activeFilter = activeFilter
        )
    }

    val datePickerState = rememberDatePickerState(
        initialSelectedDateMillis = isoDateToUtcEpochMillis(selectedDateIso),
        selectableDates = object : SelectableDates {
            override fun isSelectableDate(utcTimeMillis: Long): Boolean = true
        }
    )

    LaunchedEffect(datePickerState.selectedDateMillis) {
        val millis = datePickerState.selectedDateMillis ?: return@LaunchedEffect
        val picked = utcEpochMillisToIsoDate(millis)
        if (picked != selectedDateIso) {
            selectedDateIso = picked
            if (state.deadlinesOn(picked).isNotEmpty()) {
                sheetDateIso = picked
            }
        }
    }

    LazyColumn(
        modifier = modifier
            .fillMaxSize()
            .testTag("v13-calendar"),
    ) {
        item(key = "filters") {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .horizontalScroll(rememberScrollState())
                    .padding(horizontal = 16.dp, vertical = 8.dp),
                horizontalArrangement = Arrangement.spacedBy(12.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                FilterChip(
                    selected = activeFilter == null,
                    onClick = { activeFilter = null },
                    label = { Text(localized("All (${deadlines.size})", "Todos (${deadlines.size})", language)) }
                )
                AppealDeadlineKind.entries.forEach { kind ->
                    val count = state.countByKind(kind)
                    BadgedBox(
                        badge = {
                            if (count > 0) {
                                Badge(
                                    modifier = Modifier.semantics {
                                        contentDescription = "$count ${kind.shortLabelEn} deadlines"
                                    }
                                ) {
                                    Text("$count")
                                }
                            }
                        }
                    ) {
                        FilterChip(
                            selected = activeFilter == kind,
                            onClick = {
                                activeFilter = if (activeFilter == kind) null else kind
                            },
                            label = { Text(kind.shortLabel(language)) }
                        )
                    }
                }
            }
        }

        item(key = "picker") {
            DatePicker(
                state = datePickerState,
                showModeToggle = false,
                colors = DatePickerDefaults.colors(
                    containerColor = MaterialTheme.colorScheme.surfaceContainerLow
                ),
                title = {
                    Text(
                        text = if (state.deadlinesOn(selectedDateIso).isNotEmpty()) {
                            localized(
                                "$selectedDateIso · deadline day",
                                "$selectedDateIso · día con plazo",
                                language
                            )
                        } else {
                            localized(
                                "Select a date ($selectedDateIso)",
                                "Selecciona una fecha ($selectedDateIso)",
                                language
                            )
                        },
                        modifier = Modifier.padding(start = 24.dp, end = 12.dp, top = 16.dp),
                        style = MaterialTheme.typography.labelLarge
                    )
                }
            )
        }

        item(key = "upcoming-header") {
            HorizontalDivider()
            Text(
                text = localized("Upcoming deadlines", "Próximos plazos", language),
                style = MaterialTheme.typography.titleSmall,
                fontWeight = FontWeight.SemiBold,
                modifier = Modifier.padding(horizontal = 16.dp, vertical = 10.dp)
            )
        }

        items(state.visibleDeadlines.sortedBy { it.dueDateIso }, key = { it.id }) { deadline ->
            Surface(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 16.dp, vertical = 4.dp)
                    .clickable {
                        selectedDateIso = deadline.dueDateIso
                        datePickerState.selectedDateMillis =
                            isoDateToUtcEpochMillis(deadline.dueDateIso)
                        sheetDateIso = deadline.dueDateIso
                    },
                shape = MaterialTheme.shapes.medium,
                color = MaterialTheme.colorScheme.surfaceContainerLow
            ) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(14.dp),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                        Text(
                            text = deadline.title(language),
                            style = MaterialTheme.typography.titleSmall,
                            fontWeight = FontWeight.SemiBold
                        )
                        Text(
                            text = localized(
                                "Due ${deadline.dueDateIso} · Trigger ${deadline.triggerDateIso}",
                                "Vence ${deadline.dueDateIso} · Disparador ${deadline.triggerDateIso}",
                                language
                            ),
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                    Badge(
                        containerColor = MaterialTheme.colorScheme.secondaryContainer,
                        contentColor = MaterialTheme.colorScheme.onSecondaryContainer
                    ) {
                        Text(deadline.kind.badgeCode)
                    }
                }
            }
        }

        item(key = "calendar-disclaimer") {
            Spacer(Modifier.height(24.dp))
            V13Disclaimer(language, Modifier.padding(horizontal = 16.dp))
            Spacer(Modifier.height(24.dp))
        }
    }

    val activeDate = sheetDateIso
    if (activeDate != null) {
        val dayDeadlines = state.deadlinesOn(activeDate)
        ModalBottomSheet(
            onDismissRequest = { sheetDateIso = null },
            sheetState = sheetState
        ) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .verticalScroll(rememberScrollState())
                    .padding(horizontal = 20.dp, vertical = 12.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                Text(
                    text = localized("Deadlines on $activeDate", "Plazos el $activeDate", language),
                    style = MaterialTheme.typography.titleLarge,
                    fontWeight = FontWeight.SemiBold
                )

                dayDeadlines.forEach { deadline ->
                    Card(
                        colors = CardDefaults.cardColors(
                            containerColor = MaterialTheme.colorScheme.surfaceContainerLow
                        )
                    ) {
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(14.dp),
                            verticalArrangement = Arrangement.spacedBy(6.dp)
                        ) {
                            Text(
                                text = deadline.title(language),
                                style = MaterialTheme.typography.titleMedium,
                                fontWeight = FontWeight.Bold
                            )
                            Text(
                                text = localized(
                                    "Statutory trigger: ${deadline.kind.statutoryCitation} (triggered ${deadline.triggerDateIso})",
                                    "Disparador legal: ${deadline.kind.statutoryCitation} (iniciado ${deadline.triggerDateIso})",
                                    language
                                ),
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                            AppealDeadlineCalculator.filingSteps(
                                deadline.kind,
                                deadline.dueDateIso,
                                language
                            ).forEachIndexed { index, step ->
                                Text(
                                    text = "${index + 1}. $step",
                                    style = MaterialTheme.typography.bodyMedium
                                )
                            }
                            Spacer(Modifier.height(4.dp))
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.spacedBy(8.dp)
                            ) {
                                OutlinedButton(
                                    onClick = { onDraftLetter(deadline) },
                                    modifier = Modifier.weight(1f)
                                ) {
                                    Text(localized("Draft letter", "Redactar carta", language))
                                }
                                Button(
                                    onClick = { exportDeadlineToCalendar(context, deadline, language) },
                                    modifier = Modifier.weight(1f)
                                ) {
                                    Text(localized("Add to calendar", "Agregar al calendario", language))
                                }
                            }
                        }
                    }
                }
                Spacer(Modifier.height(16.dp))
            }
        }
    }
}

/** Hands the deadline to the device calendar app; needs no calendar permission. */
private fun exportDeadlineToCalendar(
    context: Context,
    deadline: AppealDeadline,
    language: V13Language
) {
    val startMillis = isoDateToUtcEpochMillis(deadline.dueDateIso)
    val intent = Intent(Intent.ACTION_INSERT).apply {
        data = CalendarContract.Events.CONTENT_URI
        putExtra(CalendarContract.Events.TITLE, deadline.title(language))
        putExtra(
            CalendarContract.Events.DESCRIPTION,
            buildString {
                appendLine("Statutory basis: ${deadline.kind.statutoryCitation}")
                appendLine("Trigger date: ${deadline.triggerDateIso}")
                appendLine()
                AppealDeadlineCalculator.filingSteps(
                    deadline.kind,
                    deadline.dueDateIso,
                    language
                ).forEachIndexed { index, step ->
                    appendLine("${index + 1}. $step")
                }
            }
        )
        putExtra(CalendarContract.EXTRA_EVENT_ALL_DAY, true)
        putExtra(CalendarContract.EXTRA_EVENT_BEGIN_TIME, startMillis)
        putExtra(CalendarContract.EXTRA_EVENT_END_TIME, startMillis + 86_400_000L)
    }
    context.startActivity(intent)
}
