package com.keystone.health.ui.m3

// Second batch of Material 3 add-ons for the audit app.
//
// Requires: androidx.compose.material3 (1.4.x), material-icons-extended,
// androidx.compose.animation. Compile-checked with :app:compileDebugKotlin.

import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.DarkMode
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material.icons.outlined.HourglassTop
import androidx.compose.material.icons.outlined.LightMode
import androidx.compose.material.icons.outlined.Mic
import androidx.compose.material.icons.outlined.Notifications
import androidx.compose.material.icons.outlined.Sync
import androidx.compose.material.icons.outlined.Verified
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.ListItem
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.PlainTooltip
import androidx.compose.material3.SearchBar
import androidx.compose.material3.Switch
import androidx.compose.material3.Tab
import androidx.compose.material3.TabRow
import androidx.compose.material3.Text
import androidx.compose.material3.TooltipBox
import androidx.compose.material3.TooltipDefaults
import androidx.compose.material3.rememberTooltipState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

// ---------------------------------------------------------------------------
// 1. Animated health data card
// ---------------------------------------------------------------------------

data class PlanSummary(
    val id: String,
    val name: String,
    val coverageFraction: Float,
    val detail: String,
)

@Composable
fun AnimatedHealthCard(
    plans: List<PlanSummary>,
    selectedPlanId: String,
    onSelect: (PlanSummary) -> Unit,
    modifier: Modifier = Modifier,
) {
    val selected = plans.firstOrNull { it.id == selectedPlanId } ?: plans.firstOrNull() ?: return
    AnimatedContent(
        targetState = selected,
        transitionSpec = { fadeIn() togetherWith fadeOut() },
        label = "plan-card",
        modifier = modifier,
    ) { plan ->
        ElevatedCard(
            onClick = { onSelect(plan) },
            modifier = Modifier.fillMaxWidth(),
            elevation = CardDefaults.elevatedCardElevation(8.dp),
        ) {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(plan.name, style = MaterialTheme.typography.headlineSmall)
                Text(plan.detail, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                LinearProgressIndicator(
                    progress = { plan.coverageFraction.coerceIn(0f, 1f) },
                    modifier = Modifier.fillMaxWidth(),
                )
            }
        }
    }
}

// ---------------------------------------------------------------------------
// 2. Interactive claims timeline
// ---------------------------------------------------------------------------

enum class ClaimStatus { PENDING, APPROVED, DENIED }

data class TimelineClaim(
    val id: String,
    val date: String,
    val provider: String,
    val status: ClaimStatus,
)

@Composable
fun ClaimsTimeline(claims: List<TimelineClaim>, modifier: Modifier = Modifier) {
    Column(modifier) {
        for (claim in claims) {
            val (icon: ImageVector, tint: Color) = when (claim.status) {
                ClaimStatus.APPROVED -> Icons.Outlined.CheckCircle to MaterialTheme.colorScheme.primary
                ClaimStatus.DENIED -> Icons.Outlined.ErrorOutline to MaterialTheme.colorScheme.error
                ClaimStatus.PENDING -> Icons.Outlined.HourglassTop to MaterialTheme.colorScheme.secondary
            }
            ListItem(
                headlineContent = { Text(claim.date) },
                supportingContent = { Text(claim.provider) },
                overlineContent = { Text(claim.id) },
                leadingContent = { Icon(icon, contentDescription = claim.status.name, tint = tint) },
                trailingContent = { AssistChip(onClick = {}, label = { Text(claim.status.name, maxLines = 1) }) },
            )
        }
    }
}

// ---------------------------------------------------------------------------
// 3. Provider comparison with tabs
// ---------------------------------------------------------------------------

data class ProviderRow(val name: String, val costUsd: String, val rating: String)

@Composable
fun ProviderComparisonTabs(providers: List<ProviderRow>, modifier: Modifier = Modifier) {
    var selectedTab by remember { mutableIntStateOf(0) }
    val tabs = listOf("Cost", "Ratings")
    Column(modifier) {
        TabRow(selectedTabIndex = selectedTab) {
            tabs.forEachIndexed { index, title ->
                Tab(selected = selectedTab == index, onClick = { selectedTab = index }, text = { Text(title) })
            }
        }
        for (provider in providers) {
            ListItem(
                headlineContent = { Text(provider.name) },
                trailingContent = {
                    Text(
                        if (selectedTab == 0) provider.costUsd else provider.rating,
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold,
                    )
                },
            )
        }
    }
}

// ---------------------------------------------------------------------------
// 4. Search bar with a voice affordance
// ---------------------------------------------------------------------------

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun VoiceSearchBar(
    query: String,
    onQueryChange: (String) -> Unit,
    onSearch: (String) -> Unit,
    onVoice: () -> Unit,
    modifier: Modifier = Modifier,
) {
    var active by remember { mutableStateOf(false) }
    SearchBar(
        query = query,
        onQueryChange = onQueryChange,
        onSearch = { onSearch(it); active = false },
        active = active,
        onActiveChange = { active = it },
        placeholder = { Text("Search claims, providers or CPT codes") },
        trailingIcon = {
            IconButton(onClick = onVoice) {
                Icon(Icons.Outlined.Mic, contentDescription = "Voice search")
            }
        },
        modifier = modifier.fillMaxWidth(),
    ) {
        Text("Type a term or use the microphone.", Modifier.padding(16.dp))
    }
}

// ---------------------------------------------------------------------------
// 5. Theme switch
// ---------------------------------------------------------------------------

@Composable
fun ThemeModeSwitch(darkMode: Boolean, onToggle: (Boolean) -> Unit, modifier: Modifier = Modifier) {
    Row(modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Text("Dark theme", Modifier.padding(end = 12.dp), style = MaterialTheme.typography.bodyLarge)
        Switch(
            checked = darkMode,
            onCheckedChange = onToggle,
            thumbContent = {
                Icon(
                    imageVector = if (darkMode) Icons.Outlined.DarkMode else Icons.Outlined.LightMode,
                    contentDescription = null,
                    modifier = Modifier.size(16.dp),
                )
            },
        )
    }
}

// ---------------------------------------------------------------------------
// 6. Notification badge
// ---------------------------------------------------------------------------

@Composable
fun NotificationBadgeButton(count: Int, onClick: () -> Unit, modifier: Modifier = Modifier) {
    BadgedBox(
        badge = { if (count > 0) Badge { Text(if (count > 99) "99+" else count.toString()) } },
        modifier = modifier,
    ) {
        IconButton(onClick = onClick) {
            Icon(Icons.Outlined.Notifications, contentDescription = "Notifications")
        }
    }
}

// ---------------------------------------------------------------------------
// 7. Tooltip for dense terminology
// ---------------------------------------------------------------------------

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TermTooltip(
    term: String,
    explanation: String,
    modifier: Modifier = Modifier,
) {
    TooltipBox(
        positionProvider = TooltipDefaults.rememberPlainTooltipPositionProvider(),
        tooltip = { PlainTooltip { Text(explanation) } },
        state = rememberTooltipState(),
        modifier = modifier,
    ) {
        Text(term, style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.Medium)
    }
}

// ---------------------------------------------------------------------------
// 8. Offline sync indicator
// ---------------------------------------------------------------------------

@Composable
fun SyncStatusRow(isLoading: Boolean, lastSynced: String, modifier: Modifier = Modifier) {
    Row(modifier, horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
        if (isLoading) {
            CircularProgressIndicator(Modifier.size(18.dp), strokeWidth = 2.dp)
        } else {
            Icon(Icons.Outlined.Sync, contentDescription = null, modifier = Modifier.size(18.dp))
        }
        Text(
            if (isLoading) "Syncing local audit data…" else "Last synced $lastSynced",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

// ---------------------------------------------------------------------------
// 9. Compliance progress card
// ---------------------------------------------------------------------------

@Composable
fun ComplianceProgressCard(progress: Float, milestone: String, modifier: Modifier = Modifier) {
    ElevatedCard(modifier.fillMaxWidth()) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text("Audit completion", style = MaterialTheme.typography.titleMedium)
            LinearProgressIndicator(progress = { progress.coerceIn(0f, 1f) }, modifier = Modifier.fillMaxWidth())
            AssistChip(
                onClick = {},
                label = { Text(milestone) },
                leadingIcon = { Icon(Icons.Outlined.Verified, contentDescription = null, modifier = Modifier.size(18.dp)) },
            )
        }
    }
}

// ---------------------------------------------------------------------------
// 10. Audit stepper cards
// ---------------------------------------------------------------------------

data class AuditStep(val title: String, val detail: String, val done: Boolean)

@Composable
fun AuditStepperCards(steps: List<AuditStep>, modifier: Modifier = Modifier) {
    Column(modifier, verticalArrangement = Arrangement.spacedBy(8.dp)) {
        steps.forEachIndexed { index, step ->
            val content: @Composable () -> Unit = {
                Row(Modifier.padding(16.dp), horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text("${index + 1}", style = MaterialTheme.typography.titleMedium)
                    Column(Modifier.weight(1f)) {
                        Text(step.title, style = MaterialTheme.typography.titleSmall)
                        Text(step.detail, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    if (step.done) {
                        Icon(Icons.Outlined.CheckCircle, contentDescription = "done", tint = MaterialTheme.colorScheme.primary)
                    }
                }
            }
            if (step.done) {
                OutlinedCard(Modifier.fillMaxWidth()) { content() }
            } else {
                ElevatedCard(Modifier.fillMaxWidth(), elevation = CardDefaults.elevatedCardElevation(6.dp)) { content() }
            }
        }
    }
}
