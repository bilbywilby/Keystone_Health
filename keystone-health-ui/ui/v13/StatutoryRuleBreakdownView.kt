package com.keystone.health.ui.v13

// 3. Statutory Rule & Dispute Breakdown - a swipeable pager of expandable rule
// cards, each translating a backend rule match into plain language with a
// copyable dispute paragraph and tooltips for billing codes.

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.EnterTransition
import androidx.compose.animation.ExitTransition
import androidx.compose.animation.expandVertically
import androidx.compose.animation.shrinkVertically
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
import androidx.compose.foundation.verticalScroll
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
import androidx.compose.material3.TextButton
import androidx.compose.material3.TooltipBox
import androidx.compose.material3.TooltipDefaults
import androidx.compose.material3.adaptive.ExperimentalMaterial3AdaptiveApi
import androidx.compose.material3.adaptive.navigation.rememberSupportingPaneScaffoldNavigator
import androidx.compose.material3.rememberTooltipState
import androidx.activity.compose.BackHandler
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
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
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3Api::class, ExperimentalMaterial3AdaptiveApi::class)
@Composable
fun StatutoryRuleBreakdownView(
    rules: List<RuleExplanation>,
    todayIso: String,
    language: V13Language = V13Language.EN,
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
            Text(
                text = localized(
                    "No rule matches to explain yet.",
                    "Aún no hay reglas coincidentes para explicar.",
                    language
                ),
                style = MaterialTheme.typography.bodyMedium
            )
        }
        return
    }

    val pagerState = rememberPagerState(pageCount = { rules.size })
    val navigator = rememberSupportingPaneScaffoldNavigator<String>()
    val scope = rememberCoroutineScope()
    var supporting by remember { mutableStateOf(SupportingPaneState<String>()) }
    val currentRule = rules[pagerState.currentPage.coerceIn(0, rules.lastIndex)]

    // Keep an open supporting pane in sync with the rule currently shown.
    LaunchedEffect(pagerState.currentPage, supporting.isVisible) {
        if (supporting.isVisible) {
            supporting = supporting.openContext(currentRule.ruleId)
        }
    }
    BackHandler(enabled = navigator.canNavigateBack()) {
        scope.launch { navigator.navigateBack() }
    }

    KeystoneV13SupportingScaffold(
        navigator = navigator,
        supportingState = supporting,
        language = language,
        onTogglePinSupporting = {
            supporting = if (supporting.mode == SupportingPaneMode.PINNED_REFERENCE) {
                supporting.unpin()
            } else {
                supporting.pin()
            }
        },
        onDismissSupporting = { supporting = supporting.dismiss() },
        mainContent = { onOpenSupporting ->
            Column(
                modifier = Modifier.fillMaxSize(),
                verticalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                RuleSummaryHeader(
                    totalCents = totalSavingsCents(rules),
                    deadlineIso = earliestDeadline(rules),
                    todayIso = todayIso,
                    language = language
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
                        language = language,
                        onCopyDisputeWording = onCopyDisputeWording
                    )
                }
                Row(
                    modifier = Modifier.fillMaxWidth(),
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
                TextButton(
                    onClick = {
                        supporting = supporting.openContext(currentRule.ruleId)
                        onOpenSupporting()
                    },
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(bottom = 8.dp)
                        .testTag("v13-supporting-open")
                ) {
                    Text(localized("Citation details", "Detalles de la cita", language))
                }
            }
        },
        supportingContent = { ruleId ->
            val rule = rules.firstOrNull { it.ruleId == ruleId } ?: currentRule
            RuleCitationPane(
                rule = rule,
                todayIso = todayIso,
                language = language,
                modifier = Modifier
                    .fillMaxSize()
                    .verticalScroll(rememberScrollState())
            )
        },
        modifier = modifier.fillMaxSize()
    )
}

/**
 * Supporting pane (#2): citation provenance for the rule currently in the
 * pager, shown side-by-side on wide windows or in a sheet on phones.
 */
@Composable
fun RuleCitationPane(
    rule: RuleExplanation,
    todayIso: String,
    language: V13Language,
    modifier: Modifier = Modifier
) {
    Column(modifier, verticalArrangement = Arrangement.spacedBy(8.dp)) {
        V13SectionTitle(localized("Citation details", "Detalles de la cita", language))
        SupportingLine(localized("Rule id", "ID de regla", language), rule.ruleId)
        SupportingLine(localized("Citation", "Cita", language), rule.citation)
        SupportingLine(localized("Filing deadline", "Fecha límite", language), rule.filingDeadlineIso)
        V13UrgencyBadge(urgencyFor(rule.filingDeadlineIso, todayIso), language)
        if (rule.codeDefinitions.isNotEmpty()) {
            HorizontalDivider()
            V13SectionTitle(localized("Billing codes", "Códigos de facturación", language))
            rule.codeDefinitions.forEach { (code, definition) ->
                Text(
                    text = code,
                    style = MaterialTheme.typography.labelMedium,
                    fontFamily = FontFamily.Monospace
                )
                Text(text = definition, style = MaterialTheme.typography.bodySmall)
            }
        }
        HorizontalDivider()
        Text(
            text = localized(
                "Citations identify the rule that applies. They are summaries for consumers: open the official source for authoritative wording.",
                "Las citas identifican la regla aplicable. Son resúmenes para consumidores: abre la fuente oficial para el texto autoritativo.",
                language
            ),
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}

@Composable
private fun SupportingLine(label: String, value: String) {
    Row(Modifier.fillMaxWidth()) {
        Text(
            text = label,
            style = MaterialTheme.typography.bodySmall,
            modifier = Modifier.weight(1f)
        )
        Text(
            text = value,
            style = MaterialTheme.typography.bodySmall,
            fontFamily = FontFamily.Monospace
        )
    }
}

@Composable
private fun RuleSummaryHeader(
    totalCents: Long,
    deadlineIso: String?,
    todayIso: String,
    language: V13Language
) {
    ElevatedCard(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp)
    ) {
        Column(
            modifier = Modifier.padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            V13SectionTitle(localized("Estimated savings at stake", "Ahorro estimado en juego", language))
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
                    V13UrgencyBadge(urgencyFor(deadlineIso, todayIso), language)
                    Text(
                        text = localized(
                            "Next filing deadline $deadlineIso",
                            "Próxima fecha límite de presentación $deadlineIso",
                            language
                        ),
                        style = MaterialTheme.typography.bodySmall
                    )
                }
            }
            Text(
                text = localized(
                    "Estimates are informational and depend on the payer's review - not a promise of payment.",
                    "Los estimados son informativos y dependen de la revisión del pagador: no son una promesa de pago.",
                    language
                ),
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
    language: V13Language,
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
                        contentDescription = if (expanded) {
                            localized("Collapse rule", "Ocultar regla", language)
                        } else {
                            localized("Expand rule", "Mostrar regla", language)
                        }
                    )
                }
            }

            AnimatedVisibility(
                visible = expanded,
                enter = if (LocalV13ReducedMotion.current) EnterTransition.None else expandVertically(),
                exit = if (LocalV13ReducedMotion.current) ExitTransition.None else shrinkVertically()
            ) {
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {

                RuleSection(
                    title = localized("What happened", "Qué sucedió", language),
                    body = rule.whatHappenedText(language),
                    language = language
                )
                RuleSection(
                    title = localized("Which rule applies", "Qué regla aplica", language),
                    body = rule.ruleAppliesText(language),
                    language = language
                )
                RuleSection(
                    title = localized("Copyable dispute wording", "Texto de disputa para copiar", language),
                    body = rule.disputeWordingText(language),
                    copyable = true,
                    language = language,
                    onCopy = onCopyDisputeWording
                )

                if (rule.codeDefinitions.isNotEmpty()) {
                    V13SectionTitle(localized("Billing codes", "Códigos de facturación", language))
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
                    V13UrgencyBadge(urgencyFor(rule.filingDeadlineIso, todayIso), language)
                    Text(
                        text = localized(
                            "Next action: file or request review by ${rule.filingDeadlineIso}.",
                            "Próximo paso: presenta o solicita revisión antes del ${rule.filingDeadlineIso}.",
                            language
                        ),
                        style = MaterialTheme.typography.bodySmall,
                        modifier = Modifier.weight(1f)
                    )
                }
            
                }
            }
        }
    }
}

@Composable
private fun RuleSection(
    title: String,
    body: String,
    language: V13Language,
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
                    Icon(Icons.Outlined.ContentCopy, contentDescription = localized("Copy", "Copiar", language) + " " + title)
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
