package com.keystone.health.ui.v13

// Entry point for the v1.3 Material 3 views: one scrollable tab row over the
// four screens plus the EN/ES toggle bar. State stays immutable and flows
// down; events flow up. Language and tab state are rememberSaveable, so they
// survive configuration changes, and each screen keeps its own filter, search
// and scroll state while the language toggles.

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.layout.width
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Balance
import androidx.compose.material.icons.outlined.Calculate
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.DateRange
import androidx.compose.material.icons.outlined.Edit
import androidx.compose.material.icons.outlined.Event
import androidx.compose.material.icons.outlined.FactCheck
import androidx.compose.material.icons.outlined.Favorite
import androidx.compose.material.icons.outlined.Help
import androidx.compose.material.icons.outlined.Gavel
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material.icons.outlined.Lock
import androidx.compose.material.icons.outlined.Menu
import androidx.compose.material.icons.outlined.MenuBook
import androidx.compose.material.icons.outlined.Place
import androidx.compose.material.icons.outlined.Policy
import androidx.compose.material.icons.outlined.Savings
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material.icons.outlined.Settings
import androidx.compose.material.icons.outlined.Shield
import androidx.compose.material.icons.outlined.UploadFile
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ListItem
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.PrimaryScrollableTabRow
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Tab
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import java.time.LocalDate

enum class V13DestinationGroup(val labelEn: String, val labelEs: String) {
    REVIEW("Review your bills", "Revisa tus facturas"),
    UNDERSTAND("Understand the rules", "Entiende las reglas"),
    ACT("Take action", "Toma acción"),
    TRUST("Device & trust", "Dispositivo y confianza")
}

enum class V13Destination(
    val title: String,
    val shortLabel: String,
    val icon: ImageVector,
    val group: V13DestinationGroup,
    val isPrimary: Boolean = false,
    val usageHint: String = "",
    val accessibilityLabel: String = title
) {
    TRIAGE("Case & Overturn Triage", "Triage", Icons.Outlined.Gavel, V13DestinationGroup.REVIEW, isPrimary = true,
        usageHint = "Review overturned cases and file appeals within statutory deadlines",
        accessibilityLabel = "Case & Overturn Triage"),
    INTAKE("Guided Bill & EOB Intake", "Intake", Icons.Outlined.UploadFile, V13DestinationGroup.REVIEW, isPrimary = true,
        usageHint = "Upload and reconcile EOBs and bills to identify coverage gaps",
        accessibilityLabel = "Guided Bill & EOB Intake"),
    RULES("Statutory Rule & Dispute Breakdown", "Rules", Icons.Outlined.Policy, V13DestinationGroup.UNDERSTAND, isPrimary = true,
        usageHint = "Understand Pennsylvania statutes and dispute resolution procedures",
        accessibilityLabel = "Statutory Rule & Dispute Breakdown"),
    VARIANCE("Variance Waterfall (PA claims)", "Variance", Icons.Outlined.Balance, V13DestinationGroup.REVIEW,
        usageHint = "Analyze claim cost variances and forecast financial impact",
        accessibilityLabel = "Variance Waterfall (PA claims)"),
    RECONCILE("Bill ↔ EOB Reconciliation", "Reconcile", Icons.Outlined.CheckCircle, V13DestinationGroup.REVIEW),
    ESTIMATOR("Precision Cost & Variance Estimator", "Estimate", Icons.Outlined.Balance, V13DestinationGroup.REVIEW),
    DEADLINES("Deadline & Appeal Timeline", "Deadlines", Icons.Outlined.Event, V13DestinationGroup.ACT, isPrimary = true,
        usageHint = "Track appeal deadlines and statutory filing windows",
        accessibilityLabel = "Deadline & Appeal Timeline"),
    CALENDAR("Appeal Deadline Calendar", "Calendar", Icons.Outlined.DateRange, V13DestinationGroup.ACT),
    RELEASE("Release & Data-Pack Integrity", "Release", Icons.Outlined.Shield, V13DestinationGroup.TRUST),
    QUEUE("Audit Queue & Actions", "Queue", Icons.Outlined.FactCheck, V13DestinationGroup.ACT, isPrimary = true),
    SIMULATOR("Cost & Pennie Simulator", "Simulator", Icons.Outlined.Calculate, V13DestinationGroup.ACT),
    WIZARD("What Happened to My Bill?", "Wizard", Icons.Outlined.Info, V13DestinationGroup.ACT,
        usageHint = "Step-by-step wizard to capture bill information and pre-fill forms",
        accessibilityLabel = "What Happened to My Bill?"),
    COMPOSER("Dispute Letter Composer", "Letter", Icons.Outlined.Edit, V13DestinationGroup.ACT),
    GLOSSARY("Bill Glossary & Read-Aloud", "Glossary", Icons.Outlined.MenuBook, V13DestinationGroup.UNDERSTAND),
    PRIVACY("Privacy Shield", "Privacy", Icons.Outlined.Lock, V13DestinationGroup.TRUST),
    COMFORT("Comfort & Accessibility", "Comfort", Icons.Outlined.Settings, V13DestinationGroup.TRUST),
    PLANS("Plan Comparison Board", "Plans", Icons.Outlined.Savings, V13DestinationGroup.REVIEW),
    RATING_AREAS("Rating Area Sheet (RA1-RA9)", "RA Sheet", Icons.Outlined.Place, V13DestinationGroup.UNDERSTAND, isPrimary = true),
    RULE_TRACE("Rule Trace Inspector", "Trace", Icons.Outlined.Search, V13DestinationGroup.UNDERSTAND),
    STATUTE_RADAR("Statute Radar", "Laws", Icons.Outlined.MenuBook, V13DestinationGroup.UNDERSTAND),
    CHARITY_CARE("Charity Care", "Dollar", Icons.Outlined.Favorite, V13DestinationGroup.UNDERSTAND),
    APPEAL_READINESS("Appeal Readiness", "Appeal", Icons.Outlined.CheckCircle, V13DestinationGroup.ACT),
    BILL_MAP("Pennsylvania Bill Map", "Bill Map", Icons.Outlined.Place, V13DestinationGroup.ACT)
}

/**
 * EN/ES toggle bar. Uses the segmented-button group available in the pinned
 * material3 version (ButtonGroup/ToggleButton are not public there yet).
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun V13LanguageToggleBar(
    language: V13Language,
    onLanguageChange: (V13Language) -> Unit,
    modifier: Modifier = Modifier
) {
    Row(
        modifier = modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp, vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.End
    ) {
        Text(
            text = "EN/ES",
            style = MaterialTheme.typography.labelMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Spacer(Modifier.width(8.dp))
        SingleChoiceSegmentedButtonRow {
            V13Language.entries.forEachIndexed { index, option ->
                SegmentedButton(
                    selected = language == option,
                    onClick = { onLanguageChange(option) },
                    shape = SegmentedButtonDefaults.itemShape(
                        index = index,
                        count = V13Language.entries.size
                    ),
                    modifier = Modifier.semantics {
                        contentDescription = "Language: ${option.label}"
                    }
                ) {
                    Text(option.label)
                }
            }
        }
    }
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
    var showMore by rememberSaveable { mutableStateOf(false) }
    var showOnboarding by rememberSaveable { mutableStateOf(true) }
    var language by rememberSaveable { mutableStateOf(V13Language.EN) }
    // rememberSaveable: survives configuration changes and process death.
    var textScale by rememberSaveable { mutableStateOf(ComfortTextScale.NORMAL) }
    // Pre-fill handed from the #7 wizard to the reconciliation viewer.
    var reconcileIssuesOnly by rememberSaveable { mutableStateOf(false) }
    var reconcileCpt by rememberSaveable { mutableStateOf("") }
    // Seed and autosaved draft for the #6 composer.
    var calendarSeed by remember { mutableStateOf<AppealDeadline?>(null) }
    var privacyState by remember { mutableStateOf(PrivacyShieldUiState()) }
    var comfortState by remember { mutableStateOf(ComfortPreferencesState()) }
    var hmacSalt by remember { mutableStateOf<String?>(null) }
    var composerSeed by remember { mutableStateOf(DisputeLetterSeed()) }
    var composerDraft by rememberSaveable { mutableStateOf("") }

    val primaryDestinations = remember { V13Destination.entries.filter { it.isPrimary } }
    val selectedTabIndex = if (showMore || destination !in primaryDestinations) {
        primaryDestinations.size
    } else {
        primaryDestinations.indexOf(destination)
    }

    // Back from a secondary destination returns to the More list first.
    BackHandler(enabled = !showMore && destination !in primaryDestinations) {
        showMore = true
    }

    val density = LocalDensity.current

    // The in-app text-size control re-scales typography without touching the
    // system setting: elderly users often cannot find or change that.
    CompositionLocalProvider(
        LocalDensity provides Density(density = density.density, fontScale = textScale.fontScale),
        LocalV13HighContrast provides (comfortState.contrastMode == ContrastMode.HIGH),
        LocalV13ReducedMotion provides comfortState.reducedMotion
    ) {
        Column(modifier.fillMaxSize()) {
            PrimaryScrollableTabRow(
                selectedTabIndex = selectedTabIndex,
                edgePadding = 16.dp,
                containerColor = MaterialTheme.colorScheme.surfaceContainerLow
            ) {
                primaryDestinations.forEachIndexed { index, entry ->
                    Tab(
                        selected = selectedTabIndex == index,
                        onClick = {
                            showMore = false
                            destination = entry
                        },
                        icon = { Icon(entry.icon, contentDescription = null) },
                        text = { Text(entry.shortLabel) }
                    )
                }
                Tab(
                    selected = selectedTabIndex == primaryDestinations.size,
                    onClick = { showMore = true },
                    icon = { Icon(Icons.Outlined.Menu, contentDescription = null) },
                    text = { Text(localized("More", "Más", language)) }
                )
            }


    // Onboarding overlay for first-time users
    if (showOnboarding) {

        // Hub tour: show primary vs secondary destinations
        Text(
            text = localized(
                "The Keystone Health Hub contains 15 main destinations. Primary destinations (shown at the top tab row) include: Triage, Intake, Rules, Variance, Reconcile, Deadlines, Queue, Simulator, and Rating Areas. Secondary destinations are accessible via the More screen.",
                "El Hub de Keystone Health contiene 15 destinos principales. Los destinos primarios (mostrados en la fila de pestañas superior) incluyen: Triage, Intake, Rules, Variance, Reconcile, Deadlines, Queue, Simulator, y Rating Areas. Los destinos secundarios se accesan a travxe;s de la pantalla de Mas.",
                language
            ),
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.End
        ) {
            TextButton(onClick = { showOnboarding = false }) {
                Text(localized("Got it", "Entendido", language))
            }
        }
    }

            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically
            ) {
                V13LanguageToggleBar(
                    language = language,
                    onLanguageChange = { language = it },
                    modifier = Modifier.weight(1f)
                )
                TextButton(
                    onClick = { textScale = textScale.next() },
                    modifier = Modifier
                        .padding(end = 8.dp)
                        .testTag("v13-text-scale")
                        .semantics {
                            contentDescription = "Text size: ${textScale.label(language)}"
                        }
                ) {
                    Text("Aa", style = MaterialTheme.typography.titleMedium)
                }
            }

            if (showMore) {
                MoreDestinationsScreen(
                    language = language,
                    onSelect = { selected ->
                        showMore = false
                        destination = selected
                    },
                    modifier = Modifier.weight(1f)
                )
            } else {
                when (destination) {
            V13Destination.TRIAGE -> CaseOverturnTriageHub(
                entries = triageEntries,
                todayIso = todayIso,
                language = language,
                onOpenRuleBreakdown = { destination = V13Destination.RULES },
                onStartDisputePacket = { destination = V13Destination.DEADLINES },
                modifier = Modifier.weight(1f)
            )

            V13Destination.INTAKE -> GuidedAuditIntake(
                language = language,
                modifier = Modifier.weight(1f)
            )

            V13Destination.RULES -> StatutoryRuleBreakdownView(
                rules = rules,
                todayIso = todayIso,
                language = language,
                modifier = Modifier.weight(1f)
            )

            V13Destination.VARIANCE -> VarianceWaterfallView(
                lines = paClaimLines,
                language = language,
                modifier = Modifier.weight(1f)
            )

            V13Destination.RECONCILE -> BillEobReconciliationView(
                language = language,
                initialIssuesOnly = reconcileIssuesOnly,
                cptFilter = reconcileCpt,
                onComposeDispute = { pair ->
                    composerSeed = DisputeLetterSeed(
                        template = LetterTemplate.COST_SHARE_OR_CODING,
                        claimId = pair.bill.lineId,
                        cptOrHcpcs = pair.bill.cptCode,
                        deltaFormatted = formatVarianceCents(pair.shareVarianceCents),
                        prefillNote = "Bill line ${pair.bill.lineId} (${pair.bill.serviceDateIso}) vs EOB ${pair.eob.lineId}."
                    )
                    composerDraft = ""
                    destination = V13Destination.COMPOSER
                },
                modifier = Modifier.weight(1f)
            )

            V13Destination.WIZARD -> BillWizardView(
                language = language,
                onOpenTarget = { target ->
                    when (target) {
                        is WizardRouteTarget.ToReconciliationViewer -> {
                            reconcileIssuesOnly = target.startWithIssuesFilterOn
                            reconcileCpt = target.highlightCptHint ?: ""
                            destination = V13Destination.RECONCILE
                        }
                        is WizardRouteTarget.ToAppealCalendar -> {
                            calendarSeed = AppealDeadlineCalculator.buildFromTrigger(
                                id = "wizard-${target.triggerType.name}",
                                kind = deadlineKindFor(target.triggerType),
                                claimId = target.claimIdHint.ifBlank { "NEW-CLAIM" },
                                triggerDateIso = todayIso,
                                windowDays = target.windowDays
                            )
                            destination = V13Destination.CALENDAR
                        }
                        is WizardRouteTarget.ToDisputeComposer -> {
                            composerSeed = DisputeLetterSeed(
                                template = target.template.toLetterTemplate(),
                                claimId = target.claimIdHint,
                                cptOrHcpcs = target.cptHint,
                                prefillNote = target.prefillNote
                            )
                            composerDraft = ""
                            destination = V13Destination.COMPOSER
                        }
                    }
                },
                modifier = Modifier.weight(1f)
            )

            V13Destination.ESTIMATOR -> PrecisionVarianceEstimator(
                language = language,
                modifier = Modifier.weight(1f)
            )

            V13Destination.RELEASE -> ReleaseIntegrityVerifier(
                language = language,
                modifier = Modifier.weight(1f)
            )

            V13Destination.QUEUE -> AuditQueueView(
                todayIso = todayIso,
                language = language,
                modifier = Modifier.weight(1f)
            )

            V13Destination.SIMULATOR -> PennieSimulatorView(
                language = language,
                modifier = Modifier.weight(1f)
            )

            V13Destination.DEADLINES -> DeadlineTimelineTracker(
                items = deadlines,
                todayIso = todayIso,
                language = language,
                modifier = Modifier.weight(1f)
            )

            V13Destination.CALENDAR -> AppealDeadlineCalendarView(
                todayIso = todayIso,
                language = language,
                initialDeadline = calendarSeed,
                onDraftLetter = { deadline ->
                    composerSeed = DisputeLetterSeed(
                        template = LetterTemplate.COST_SHARE_OR_CODING,
                        claimId = deadline.claimId,
                        prefillNote = "Deadline ${deadline.dueDateIso} (${deadline.kind.statutoryCitation})."
                    )
                    composerDraft = ""
                    destination = V13Destination.COMPOSER
                },
                modifier = Modifier.weight(1f)
            )

            V13Destination.STATUTE_RADAR -> StatuteRadarView(
                language = language,
                modifier = Modifier.weight(1f)
            )

            V13Destination.CHARITY_CARE -> CharityCareView(
                language = language,
                modifier = Modifier.weight(1f)
            )

            V13Destination.APPEAL_READINESS -> AppealReadinessView(
                language = language,
                modifier = Modifier.weight(1f)
            )
            V13Destination.BILL_MAP -> BillMapView(
                language = language,
                modifier = Modifier.weight(1f)
            )

            V13Destination.RULE_TRACE -> RuleTraceInspectorView(
                language = language,
                modifier = Modifier.weight(1f)
            )

            // Primary destination: Rating Areas
            V13Destination.RATING_AREAS -> RatingAreaSheetView(
                language = language,
                modifier = Modifier.weight(1f)
            )

            V13Destination.PLANS -> PlanComparisonView(
                language = language,
                modifier = Modifier.weight(1f)
            )

            V13Destination.COMFORT -> ComfortDashboardView(
                state = comfortState,
                language = language,
                textScale = textScale,
                onTextScaleChange = { textScale = it },
                onLanguageChange = { language = it },
                onStateChange = { comfortState = it },
                modifier = Modifier.weight(1f)
            )

            V13Destination.PRIVACY -> PrivacyShieldView(
                state = privacyState.copy(
                    hmacSaltPreview = hmacSalt?.let { maskSalt(it) }
                ),
                language = language,
                onStateChange = { privacyState = it },
                onSaveHmacSalt = { hmacSalt = it },
                modifier = Modifier.weight(1f)
            )

            V13Destination.GLOSSARY -> GlossaryView(
                language = language,
                modifier = Modifier.weight(1f)
            )

            V13Destination.COMPOSER -> DisputeLetterComposerView(
                seed = composerSeed,
                initialBody = composerDraft,
                language = language,
                onAutosaveDraft = { composerDraft = it },
                modifier = Modifier.weight(1f)
            )
                            }
            }
        }
    }
}

@Composable
private fun MoreDestinationsScreen(
    language: V13Language,
    onSelect: (V13Destination) -> Unit,
    modifier: Modifier = Modifier
) {
    LazyColumn(
        modifier = modifier
            .fillMaxSize()
            .testTag("v13-more-list"),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        V13DestinationGroup.entries.forEach { group ->
            item(key = "group-${group.name}") {
                Text(
                    text = localized(group.labelEn, group.labelEs, language),
                    style = MaterialTheme.typography.titleSmall,
                    color = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.padding(top = 8.dp, bottom = 4.dp)
                )
            }
            items(
                V13Destination.entries.filter { it.group == group },
                key = { it.name }
            ) { entry ->
                ElevatedCard(
                    onClick = { onSelect(entry) },
                    modifier = Modifier.fillMaxWidth(),
                    elevation = androidx.compose.material3.CardDefaults.cardElevation(defaultElevation = 1.dp)
                ) {
                    ListItem(
                        leadingContent = { Icon(entry.icon, contentDescription = entry.accessibilityLabel) },
                        headlineContent = { Text(entry.title) },
                        supportingContent = {
                            Text(
                                text = entry.usageHint,
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    )
                }
            }
        }
        item(key = "more-disclaimer") { V13Disclaimer(language) }
        item(key = "more-get-started") {
            Spacer(modifier = Modifier.height(8.dp))
            ElevatedCard(
                onClick = {},
                modifier = Modifier.fillMaxWidth(),
                elevation = androidx.compose.material3.CardDefaults.cardElevation(defaultElevation = 0.dp)
            ) {
                ListItem(
                    leadingContent = { Icon(Icons.Outlined.Help, contentDescription = null) },
                    headlineContent = { Text(localized("Get Started", "Comenzar", language)) },
                    supportingContent = {
                        Text(
                            text = localized(
                                "Tap any destination to explore tools for understanding your bills, appealing denials, and protecting your rights.",
                                "Accede a herramientas para entender tus facturas, impugnar denegaciones y proteger tus derechos.",
                                language
                            ),
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                )
            }
        }
    }
}
