package com.keystone.health.ui.v13

// Entry point for the v1.3 Material 3 views: one scrollable tab row over the
// four screens. State stays immutable and flows down; events flow up.

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Balance
import androidx.compose.material.icons.outlined.Event
import androidx.compose.material.icons.outlined.Gavel
import androidx.compose.material.icons.outlined.Policy
import androidx.compose.material.icons.outlined.UploadFile
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.PrimaryScrollableTabRow
import androidx.compose.material3.Tab
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.dp
import java.time.LocalDate

enum class V13Destination(
    val title: String,
    val shortLabel: String,
    val icon: ImageVector
) {
    TRIAGE("Case & Overturn Triage", "Triage", Icons.Outlined.Gavel),
    INTAKE("Guided Bill & EOB Intake", "Intake", Icons.Outlined.UploadFile),
    RULES("Statutory Rule & Dispute Breakdown", "Rules", Icons.Outlined.Policy),
    VARIANCE("Variance Waterfall (PA claims)", "Variance", Icons.Outlined.Balance),
    DEADLINES("Deadline & Appeal Timeline", "Deadlines", Icons.Outlined.Event)
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun KeystoneV13Hub(
    triageEntries: List<OverturnTriageEntry> = KeystoneV13Samples.triageEntries,
    rules: List<RuleExplanation> = KeystoneV13Samples.ruleExplanations,
    deadlines: List<DeadlineItem> = KeystoneV13Samples.deadlines,
    paClaimLines: List<PaClaimLine> = KeystoneV13Samples.paClaimLines,
    todayIso: String = LocalDate.now().toString(),
    modifier: Modifier = Modifier
) {
    var destination by rememberSaveable { mutableStateOf(V13Destination.TRIAGE) }

    Column(modifier.fillMaxSize()) {
        PrimaryScrollableTabRow(
            selectedTabIndex = destination.ordinal,
            edgePadding = 16.dp,
            containerColor = MaterialTheme.colorScheme.surfaceContainerLow
        ) {
            V13Destination.entries.forEach { entry ->
                Tab(
                    selected = destination == entry,
                    onClick = { destination = entry },
                    icon = { Icon(entry.icon, contentDescription = null) },
                    text = { Text(entry.shortLabel) }
                )
            }
        }

        when (destination) {
            V13Destination.TRIAGE -> CaseOverturnTriageHub(
                entries = triageEntries,
                todayIso = todayIso,
                onOpenRuleBreakdown = { destination = V13Destination.RULES },
                onStartDisputePacket = { destination = V13Destination.DEADLINES },
                modifier = Modifier.weight(1f)
            )

            V13Destination.INTAKE -> GuidedAuditIntake(
                modifier = Modifier.weight(1f)
            )

            V13Destination.RULES -> StatutoryRuleBreakdownView(
                rules = rules,
                todayIso = todayIso,
                modifier = Modifier.weight(1f)
            )

            V13Destination.VARIANCE -> VarianceWaterfallView(
                lines = paClaimLines,
                modifier = Modifier.weight(1f)
            )

            V13Destination.DEADLINES -> DeadlineTimelineTracker(
                items = deadlines,
                todayIso = todayIso,
                modifier = Modifier.weight(1f)
            )
        }
    }
}
