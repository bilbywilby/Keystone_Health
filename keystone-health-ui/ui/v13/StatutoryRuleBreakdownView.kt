package com.keystone.health.ui.v13

// 3. Statutory Rule & Dispute Breakdown - a swipeable pager of expandable rule
// cards, each translating a backend rule match into plain language with a
// copyable dispute paragraph and tooltips for billing codes.

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.ContentCopy
import androidx.compose.material.icons.outlined.ExpandLess
import androidx.compose.material.icons.outlined.ExpandMore
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material.icons.outlined.Policy
import androidx.compose.material3.AssistChip
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.PlainTooltip
import androidx.compose.material3.Text
import androidx.compose.material3.TooltipBox
import androidx.compose.material3.TooltipDefaults
import androidx.compose.material3.rememberTooltipState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun StatutoryRuleBreakdownView(
    rules: List<RuleExplanation>,
    todayIso: String,
    modifier: Modifier = Modifier,
    onCopyDisputeWording: ((String) -> Unit)? = null
) {
    if (rules.isEmpty()) {
        Column(
            modifier = modifier
                .fillMaxSize()
                .padding(24.dp),
            verticalArrangement = Arrangement.Center,
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Icon(Icons.Outlined.Info, contentDescription = null)
            Text("No rule matches to explain yet.", style = MaterialTheme.typography.bodyMedium)
        }
        return
    }

    val pagerState = rememberPagerState(pageCount = { rules.size })

    Column(
        modifier = modifier.fillMaxSize(),
        verticalArrangement = Arrangement.spacedBy(10.dp)
    ) {
        RuleSummaryHeader(
            totalCents = totalSavingsCents(rules),
            deadlineIso = earliestDeadline(rules),
            todayIso = todayIso
        )
        HorizontalPager(
            state = pagerState,
            modifier = Modifier
                .weight(1f)
                .testTag("v13-rule-pager"),
            contentPadding = PaddingValues(horizontal = 16.dp),
            pageSpacing = 12.dp
        ) { page ->
            RuleCard(
                rule = rules[page],
                todayIso = todayIso,
                active = pagerState.currentPage == page,
                onCopyDisputeWording = onCopyDisputeWording
            )
        }
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(bottom = 12.dp),
            horizontalArrangement = Arrangement.Center
        ) {
            repeat(rules.size) { index ->
                val active = index == pagerState.currentPage
                Box(
                    modifier = Modifier
                        .padding(horizontal = 3.dp)
                        .size(if (active) 10.dp else 8.dp)
                        .background(
                            color = if (active) {
                                MaterialTheme.colorScheme.primary
                            } else {
                                MaterialTheme.colorScheme.outlineVariant
                            },
                            shape = CircleShape
                        )
                )
            }
        }
    }
}

@Composable
private fun RuleSummaryHeader(totalCents: Long, deadlineIso: String?, todayIso: String) {
    ElevatedCard(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp)
    ) {
        Column(
            modifier = Modifier.padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            V13SectionTitle("Estimated savings at stake")
            Text(
                text = formatUsdCents(totalCents),
                style = MaterialTheme.typography.headlineSmall,
                fontFamily = FontFamily.Monospace,
                fontWeight = FontWeight.SemiBold
            )
            if (deadlineIso != null) {
                Row(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    V13UrgencyBadge(urgencyFor(deadlineIso, todayIso))
                    Text(
                        text = "Next filing deadline $deadlineIso",
                        style = MaterialTheme.typography.bodySmall
                    )
                }
            }
            Text(
                text = "Estimates are informational and depend on the payer's review - not a promise of payment.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun RuleCard(
    rule: RuleExplanation,
    todayIso: String,
    active: Boolean,
    onCopyDisputeWording: ((String) -> Unit)?
) {
    var expanded by rememberSaveable(rule.ruleId) { mutableStateOf(true) }
    ElevatedCard(
        modifier = Modifier
            .fillMaxWidth()
            .graphicsLayer { alpha = if (active) 1f else 0.82f }
            .testTag("v13-rule-card-${rule.ruleId}")
    ) {
        Column(
            modifier = Modifier.padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Outlined.Policy, contentDescription = null)
                Spacer(Modifier.width(8.dp))
                Column(Modifier.weight(1f)) {
                    Text(
                        text = rule.shortName,
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold
                    )
                    Text(
                        text = rule.citation,
                        style = MaterialTheme.typography.bodySmall,
                        fontFamily = FontFamily.Monospace,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
                IconButton(onClick = { expanded = !expanded }) {
                    Icon(
                        imageVector = if (expanded) Icons.Outlined.ExpandLess else Icons.Outlined.ExpandMore,
                        contentDescription = if (expanded) "Collapse rule" else "Expand rule"
                    )
                }
            }

            if (expanded) {
                RuleSection("What happened", rule.whatHappened)
                RuleSection("Which rule applies", rule.whichRuleApplies)
                RuleSection(
                    title = "Copyable dispute wording",
                    body = rule.disputeWording,
                    copyable = true,
                    onCopy = onCopyDisputeWording
                )

                if (rule.codeDefinitions.isNotEmpty()) {
                    V13SectionTitle("Billing codes")
                    Row(
                        modifier = Modifier.horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        rule.codeDefinitions.forEach { (code, definition) ->
                            CodeTooltip(code = code, definition = definition)
                        }
                    }
                }

                HorizontalDivider()
                Row(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    V13UrgencyBadge(urgencyFor(rule.filingDeadlineIso, todayIso))
                    Text(
                        text = "Next action: file or request review by ${rule.filingDeadlineIso}.",
                        style = MaterialTheme.typography.bodySmall,
                        modifier = Modifier.weight(1f)
                    )
                }
            }
        }
    }
}

@Composable
private fun RuleSection(
    title: String,
    body: String,
    copyable: Boolean = false,
    onCopy: ((String) -> Unit)? = null
) {
    val context = LocalContext.current
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            V13SectionTitle(title, Modifier.weight(1f))
            if (copyable) {
                IconButton(
                    onClick = {
                        if (onCopy != null) onCopy(body) else copyToClipboard(context, title, body)
                    }
                ) {
                    Icon(Icons.Outlined.ContentCopy, contentDescription = "Copy $title")
                }
            }
        }
        Text(text = body, style = MaterialTheme.typography.bodyMedium)
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun CodeTooltip(code: String, definition: String) {
    TooltipBox(
        positionProvider = TooltipDefaults.rememberPlainTooltipPositionProvider(),
        tooltip = {
            PlainTooltip { Text(definition) }
        },
        state = rememberTooltipState(),
        content = {
            AssistChip(
                onClick = {},
                label = {
                    Text(text = code, fontFamily = FontFamily.Monospace)
                },
                modifier = Modifier.semantics {
                    contentDescription = "Definition for $code"
                }
            )
        }
    )
}

private fun copyToClipboard(context: Context, label: String, text: String) {
    val clipboard = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
    clipboard.setPrimaryClip(ClipData.newPlainText(label, text))
}
