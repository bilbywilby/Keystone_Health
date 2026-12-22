package com.keystone.health.ui.v13

// Add-on #7 UI: a five-step chip wizard that routes to the reconciliation,
// appeal-calendar or dispute-composer targets with a typed pre-fill payload.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.input.TextFieldLineLimits
import androidx.compose.foundation.text.input.rememberTextFieldState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun BillWizardView(
    language: V13Language = V13Language.EN,
    onOpenTarget: (WizardRouteTarget) -> Unit = {},
    modifier: Modifier = Modifier
) {
    var step by rememberSaveable { mutableStateOf(WizardStep.BILLER) }
    var answers by remember { mutableStateOf(WizardAnswers()) }
    var routed by remember { mutableStateOf<WizardUiState.ReadyToRoute?>(null) }

    val claimIdState = rememberTextFieldState()
    val cptState = rememberTextFieldState()

    Column(
        modifier = modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp)
            .testTag("v13-wizard"),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        val currentRoute = routed
        if (currentRoute == null) {
            val progress = (step.index + 1).toFloat() / WizardStep.entries.size.toFloat()
            LinearProgressIndicator(
                progress = { progress },
                modifier = Modifier.fillMaxWidth()
            )
            Text(
                text = localized(
                    "Step ${step.index + 1} of ${WizardStep.entries.size}",
                    "Paso ${step.index + 1} de ${WizardStep.entries.size}",
                    language
                ),
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Text(
                text = step.prompt(language),
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.SemiBold
            )

            StepChipSelector(
                step = step,
                answers = answers,
                language = language,
                onUpdateAnswers = { answers = it }
            )

            if (step == WizardStep.CODE) {
                OutlinedTextField(
                    state = cptState,
                    label = { Text(localized("CPT / HCPCS (optional)", "CPT / HCPCS (opcional)", language)) },
                    lineLimits = TextFieldLineLimits.SingleLine,
                    modifier = Modifier
                        .fillMaxWidth()
                        .testTag("v13-wizard-cpt")
                )
                OutlinedTextField(
                    state = claimIdState,
                    label = { Text(localized("Claim id (optional)", "ID del reclamo (opcional)", language)) },
                    lineLimits = TextFieldLineLimits.SingleLine,
                    modifier = Modifier
                        .fillMaxWidth()
                        .testTag("v13-wizard-claim-id")
                )
            }

            Spacer(Modifier.height(8.dp))
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                if (step.index > 0) {
                    OutlinedButton(
                        onClick = {
                            BillWizardRouter.previousStep(step)?.let { step = it }
                        },
                        modifier = Modifier.weight(1f)
                    ) {
                        Text(localized("Back", "Atrás", language))
                    }
                }
                Button(
                    onClick = {
                        val next = BillWizardRouter.nextStep(step)
                        if (next == null) {
                            routed = BillWizardRouter.evaluate(
                                answers.copy(
                                    claimIdHint = claimIdState.text.toString().trim(),
                                    cptHint = cptState.text.toString().trim()
                                )
                            )
                        } else {
                            step = next
                        }
                    },
                    enabled = isStepAnswered(step, answers),
                    modifier = Modifier
                        .weight(1f)
                        .testTag("v13-wizard-next")
                ) {
                    Text(
                        if (step == WizardStep.entries.last()) {
                            localized("Find my tool", "Encontrar mi herramienta", language)
                        } else {
                            localized("Next", "Siguiente", language)
                        }
                    )
                }
            }
        } else {
            RouteSummaryContent(
                state = currentRoute,
                language = language,
                onOpenTarget = onOpenTarget,
                onRestart = {
                    routed = null
                    step = WizardStep.BILLER
                    answers = WizardAnswers()
                }
            )
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun StepChipSelector(
    step: WizardStep,
    answers: WizardAnswers,
    language: V13Language,
    onUpdateAnswers: (WizardAnswers) -> Unit
) {
    FlowRow(
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        when (step) {
            WizardStep.BILLER -> BillerType.entries.forEach { option ->
                FilterChip(
                    selected = answers.biller == option,
                    onClick = { onUpdateAnswers(answers.copy(biller = option)) },
                    label = { Text(option.label(language)) }
                )
            }
            WizardStep.CODE -> CodeContext.entries.forEach { option ->
                FilterChip(
                    selected = answers.codeContext == option,
                    onClick = { onUpdateAnswers(answers.copy(codeContext = option)) },
                    label = { Text(option.label(language)) }
                )
            }
            WizardStep.PLAN_PAYMENT -> PlanPaymentStatus.entries.forEach { option ->
                FilterChip(
                    selected = answers.planPayment == option,
                    onClick = { onUpdateAnswers(answers.copy(planPayment = option)) },
                    label = { Text(option.label(language)) }
                )
            }
            WizardStep.EMERGENCY -> EmergencyStatus.entries.forEach { option ->
                FilterChip(
                    selected = answers.emergency == option,
                    onClick = { onUpdateAnswers(answers.copy(emergency = option)) },
                    label = { Text(option.label(language)) }
                )
            }
            WizardStep.COLLECTION -> CollectionNoticeStatus.entries.forEach { option ->
                FilterChip(
                    selected = answers.collectionNotice == option,
                    onClick = { onUpdateAnswers(answers.copy(collectionNotice = option)) },
                    label = { Text(option.label(language)) }
                )
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun RouteSummaryContent(
    state: WizardUiState.ReadyToRoute,
    language: V13Language,
    onOpenTarget: (WizardRouteTarget) -> Unit,
    onRestart: () -> Unit
) {
    Text(
        text = localized("Recommended next step", "Próximo paso recomendado", language),
        style = MaterialTheme.typography.titleMedium,
        fontWeight = FontWeight.SemiBold
    )

    RouteTargetCard(
        target = state.primaryTarget,
        language = language,
        isPrimary = true,
        onOpen = { onOpenTarget(state.primaryTarget) }
    )

    if (state.secondaryTargets.isNotEmpty()) {
        Text(
            text = localized("Also useful for this bill", "También útil para esta factura", language),
            style = MaterialTheme.typography.titleSmall
        )
        FlowRow(
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            state.secondaryTargets.forEach { secondary ->
                AssistChip(
                    onClick = { onOpenTarget(secondary) },
                    label = { Text(targetShortLabel(secondary, language)) }
                )
            }
        }
    }

    OutlinedButton(onClick = onRestart, modifier = Modifier.fillMaxWidth()) {
        Text(localized("Start over", "Empezar de nuevo", language))
    }
    V13Disclaimer(language)
}

@Composable
private fun RouteTargetCard(
    target: WizardRouteTarget,
    language: V13Language,
    isPrimary: Boolean,
    onOpen: () -> Unit
) {
    Card(
        colors = CardDefaults.cardColors(
            containerColor = if (isPrimary) {
                MaterialTheme.colorScheme.secondaryContainer
            } else {
                MaterialTheme.colorScheme.surfaceContainerLow
            }
        )
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Text(
                text = targetShortLabel(target, language),
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.Bold
            )
            Text(
                text = target.rationale(language),
                style = MaterialTheme.typography.bodyMedium
            )
            when (target) {
                is WizardRouteTarget.ToAppealCalendar -> Text(
                    text = localized(
                        "Window: ${target.windowDays} days · ${target.statutoryHint}",
                        "Plazo: ${target.windowDays} días · ${target.statutoryHint}",
                        language
                    ),
                    style = MaterialTheme.typography.bodySmall
                )
                is WizardRouteTarget.ToDisputeComposer -> Text(
                    text = localized(
                        "Template: ${target.template.label(language)} · ${target.statutoryHint}",
                        "Plantilla: ${target.template.label(language)} · ${target.statutoryHint}",
                        language
                    ),
                    style = MaterialTheme.typography.bodySmall
                )
                is WizardRouteTarget.ToReconciliationViewer -> Text(
                    text = localized(
                        "Issues filter on start: ${if (target.startWithIssuesFilterOn) "Yes" else "No"}",
                        "Filtro de problemas al iniciar: ${if (target.startWithIssuesFilterOn) "Sí" else "No"}",
                        language
                    ),
                    style = MaterialTheme.typography.bodySmall
                )
            }
            Button(onClick = onOpen, modifier = Modifier.fillMaxWidth()) {
                Text(
                    localized(
                        "Open ${targetShortLabel(target, V13Language.EN)}",
                        "Abrir ${targetShortLabel(target, V13Language.ES)}",
                        language
                    )
                )
            }
        }
    }
}

private fun targetShortLabel(target: WizardRouteTarget, language: V13Language): String = when (target) {
    is WizardRouteTarget.ToReconciliationViewer ->
        localized("Bill ↔ EOB Viewer", "Visor factura ↔ EOB", language)
    is WizardRouteTarget.ToAppealCalendar ->
        localized("Appeal Calendar", "Calendario de apelación", language)
    is WizardRouteTarget.ToDisputeComposer ->
        localized("Dispute Letter", "Carta de disputa", language)
}
