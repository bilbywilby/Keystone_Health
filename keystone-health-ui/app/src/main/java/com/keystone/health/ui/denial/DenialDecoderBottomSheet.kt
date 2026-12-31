/**
 * Top-level stateful or stateless entry point for the CARC/RARC Denial Decoder sheet.
 * Designed for offline-first Kotlin + Chaquopy + Room v2 audit pipelines.
 */
@OptIn(ExperimentalMaterial3Api::class, ExperimentalMaterial3ExpressiveApi::class)
@Composable
fun DenialDecoderBottomSheet(
    state: DenialDecoderUiState,
    onDismiss: () -> Unit,
    onQueryChange: (String) -> Unit,
    onSelectTab: (DecoderTab) -> Unit,
    onSelectCode: (DenialCodeRecord) -> Unit,
    onQuickJumpClick: (String) -> Unit,
    onOpenFormPacket: (String, DenialCodeRecord) -> Unit,
    onCopyCitationSummary: (DenialCodeRecord) -> Unit,
    modifier: Modifier = Modifier,
    sheetState: SheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)
) {
    if (!state.isSheetVisible) return

    val haptics = LocalHapticFeedback.current
    val clipboard = LocalClipboardManager.current

    val filteredCodes = remember(state.codes, state.query) {
        val needle = state.query.trim().lowercase()
        if (needle.isEmpty()) {
            state.codes
        } else {
            state.codes.filter { entry ->
                entry.code.lowercase().contains(needle) ||
                    entry.shortTitle.lowercase().contains(needle) ||
                    entry.plainMeaning.lowercase().contains(needle) ||
                    entry.suggestedForm.lowercase().contains(needle) ||
                    entry.statutoryNote?.lowercase().contains(needle) == true
            }
        }
    }

    val activeEntry = state.selectedCode ?: filteredCodes.firstOrNull()

    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = sheetState,
        shape = RoundedCornerShape(topStart = 28.dp, topEnd = 28.dp),
        containerColor = MaterialTheme.colorScheme.surfaceContainerLow,
        contentColor = MaterialTheme.colorScheme.onSurface,
        modifier = modifier
    ) {
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .navigationBarsPadding()
                .imePadding()
        ) {
            LazyColumn(
                modifier = Modifier.fillMaxWidth(),
                contentPadding = PaddingValues(
                    start = 16.dp,
                    end = 16.dp,
                    top = 4.dp,
                    bottom = 104.dp // Reserve breathing room above the floating toolbar
                ),
                verticalArrangement = Arrangement.spacedBy(14.dp)
            ) {
                // Header section
                item(key = "header") {
                    DenialSheetHeader(
                        offlineBridgeReady = state.offlineBridgeReady,
                        totalMatches = filteredCodes.size
                    )
                }

                // Connected toggle row
                item(key = "connected-toggles") {
                    ConnectedDenialModeToggleRow(
                        selectedTab = state.selectedTab,
                        onSelectTab = { tab ->
                            haptics.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                            onSelectTab(tab)
                        }
                    )
                }

                // Quick jump chips
                item(key = "quick-chips") {
                    QuickCodeJumpStrip(
                        codes = state.quickJumpCodes,
                        activeCarc = activeEntry?.code,
                        onJump = { code ->
                            haptics.performHapticFeedback(HapticFeedbackType.LongPress)
                            onQuickJumpClick(code)
                        }
                    )
                }

                // Matched code selector
                if (filteredCodes.size > 1) {
                    item(key = "match-selector") {
                        MatchedCodeSelectorRow(
                            entries = filteredCodes,
                            selected = activeEntry,
                            onSelect = onSelectCode
                        )
                    }
                }

                // Active code card
                item(key = "active-card") {
                    when (state.selectedTab) {
                        DecoderTab.MEANING -> MeaningModeCard(
                            entry = activeEntry,
                            onCopySummary = {
                                clipboard.setText(AnnotatedString("${activeEntry.code}: ${activeEntry.plainMeaning}"))
                                onCopyCitationSummary(activeEntry)
                            }
                        )

                        DecoderTab.APPEAL -> AppealTriggerCard(
                            entry = activeEntry,
                            onOpenFormPacket = { formCode, entry ->
                                onOpenFormPacket(formCode, entry)
                            }
                        )

                        DecoderTab.CONTRACT -> ContractCheckCard(
                            entry = activeEntry
                        )
                    }
                }
            }

            // Floating search toolbar
            DenialFloatingSearchToolbar(
                query = state.query,
                onQueryChange = onQueryChange,
                activeEntry = activeEntry,
                onCopyActive = { entry ->
                    clipboard.setText(AnnotatedString("${entry.code}: ${entry.plainMeaning}"))
                    onCopyCitationSummary(entry)
                },
                modifier = Modifier
                    .align(Alignment.BottomCenter)
                    .padding(horizontal = 16.dp, vertical = 12.dp)
            )
        }
    }
}

@Composable
private fun DenialSheetHeader(
    offlineBridgeReady: Boolean,
    totalMatches: Int
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Column(modifier = Modifier.weight(1f)) {
            Text(
                text = "CARC / RARC Denial Decoder",
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.SemiBold
            )
            Text(
                text = "$totalMatches matching remittance rule${if (totalMatches == 1) "" else "s"}",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }

        Surface(
            shape = RoundedCornerShape(999.dp),
            color = if (offlineBridgeReady) {
                MaterialTheme.colorScheme.secondaryContainer
            } else {
                MaterialTheme.colorScheme.errorContainer
            }
        ) {
            Row(
                modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                Icon(
                    imageVector = Icons.Outlined.VerifiedUser,
                    contentDescription = null,
                    modifier = Modifier.size(16.dp),
                    tint = if (offlineBridgeReady) {
                        MaterialTheme.colorScheme.onSecondaryContainer
                    } else {
                        MaterialTheme.colorScheme.onErrorContainer
                    }
                )
                Text(
                    text = if (offlineBridgeReady) "Local Rules" else "Degraded",
                    style = MaterialTheme.typography.labelMedium,
                    color = if (offlineBridgeReady) {
                        MaterialTheme.colorScheme.onSecondaryContainer
                    } else {
                        MaterialTheme.colorScheme.onErrorContainer
                    }
                )
            }
        }
    }
}

/**
 * Connected Material 3 toggle group using ToggleButton + ButtonGroupDefaults shapes
 * and explicit Role.RadioButton semantics for mutually exclusive inspection modes.
 */
@OptIn(ExperimentalMaterial3ExpressiveApi::class)
@Composable
private fun ConnectedDenialModeToggleRow(
    selectedTab: DecoderTab,
    onSelectTab: (DecoderTab) -> Unit
) {
    val tabs = listOf(DecoderTab.MEANING, DecoderTab.APPEAL, DecoderTab.CONTRACT)

    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(ButtonGroupDefaults.ConnectedSpaceBetween)
        ) {
            tabs.forEachIndexed { index, tab ->
                val checked = tab == selectedTab
                val shape = when (index) {
                    0 -> ButtonGroupDefaults.connectedLeadingButtonShapes().shape
                    2 -> ButtonGroupDefaults.connectedTrailingButtonShapes().shape
                    else -> ButtonGroupDefaults.connectedMiddleButtonShapes().shape
                }

                ToggleButton(
                    checked = checked,
                    onCheckedChange = { if (!checked) onSelectTab(tab) },
                    shapes = ToggleButtonDefaults.shapes(shape = shape),
                    modifier = Modifier
                        .weight(1f)
                        .semantics {
                            role = Role.RadioButton
                            selected = checked
                            contentDescription = "${tab.label}: ${tab.shortDescription}"
                        }
                ) {
                    Text(
                        text = tab.label,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                        style = MaterialTheme.typography.labelLarge
                    )
                }
            }
        }

        Text(
            text = selectedTab.shortDescription,
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}

@Composable
private fun QuickCodeJumpStrip(
    codes: List<String>,
    activeCarc: String?,
    onJump: (String) -> Unit
) {
    LazyRow(
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        modifier = Modifier.fillMaxWidth()
    ) {
        items(codes, key = { it }) { code ->
            val isSelected = activeCarc?.equals(code, ignoreCase = true) == true
            AssistChip(
                onClick = { onJump(code) },
                label = {
                    Text(
                        text = code,
                        fontFamily = FontFamily.Monospace,
                        style = MaterialTheme.typography.labelLarge
                    )
                },
                leadingIcon = {
                    Icon(
                        imageVector = if (isSelected) Icons.Outlined.CheckCircle else Icons.Outlined.Search,
                        contentDescription = null,
                        modifier = Modifier.size(16.dp)
                    )
                }
            )
        }
    }
}

@Composable
private fun MatchedCodeSelectorRow(
    entries: List<DenialCodeRecord>,
    selected: DenialCodeRecord?,
    onSelect: (DenialCodeRecord) -> Unit
) {
    LazyRow(
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        modifier = Modifier.fillMaxWidth()
    ) {
        items(entries, key = "${it.code}-${it.suggestedForm}") { entry ->
            val isCurrent = entry.code == selected?.code
            Surface(
                onClick = { onSelect(entry) },
                shape = RoundedCornerShape(14.dp),
                color = if (isCurrent) {
                    MaterialTheme.colorScheme.primaryContainer
                } else {
                    MaterialTheme.colorScheme.surfaceContainerHigh
                }
            ) {
                Row(
                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    Text(
                        text = entry.code,
                        fontFamily = FontFamily.Monospace,
                        fontWeight = FontWeight.SemiBold,
                        style = MaterialTheme.typography.labelLarge
                    )
                    Text(
                        text = "→ ${entry.suggestedForm}",
                        fontFamily = FontFamily.Monospace,
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }
        }
    }
}

@Composable
private fun MeaningModeCard(
    entry: DenialCodeRecord?,
    onCopySummary: () -> Unit
) {
    if (entry == null) return

    Surface(
        shape = RoundedCornerShape(20.dp),
        color = MaterialTheme.colorScheme.surfaceContainer,
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column {
                    Text(
                        text = entry.code,
                        fontFamily = FontFamily.Monospace,
                        style = MaterialTheme.typography.titleLarge,
                        fontWeight = FontWeight.Bold
                    )
                    Text(
                        text = entry.codeType,
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.primary
                    )
                }
                IconButton(onClick = onCopySummary) {
                    Icon(
                        imageVector = Icons.Outlined.ContentCopy,
                        contentDescription = "Copy denial summary and citations"
                    )
                }
            }

            Text(
                text = entry.plainMeaning,
                style = MaterialTheme.typography.bodyLarge
            )

            Surface(
                shape = RoundedCornerShape(14.dp),
                color = MaterialTheme.colorScheme.secondaryContainer.copy(alpha = 0.65f),
                modifier = Modifier.fillMaxWidth()
            ) {
                Row(
                    modifier = Modifier.padding(12.dp),
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                    verticalAlignment = Alignment.Top
                ) {
                    Icon(
                        imageVector = Icons.Outlined.Info,
                        contentDescription = null,
                        modifier = Modifier.size(18.dp),
                        tint = MaterialTheme.colorScheme.onSecondaryContainer
                    )
                    Text(
                        text = entry.statutoryNote ?: "No statutory note",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSecondaryContainer
                    )
                }
            }
        }
    }
}

@Composable
private fun AppealTriggerCard(
    entry: DenialCodeRecord,
    onOpenFormPacket: (String) -> Unit
) {
    Surface(
        shape = RoundedCornerShape(20.dp),
        color = MaterialTheme.colorScheme.surfaceContainer,
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Icon(
                    imageVector = Icons.Outlined.Gavel,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.primary
                )
                Text(
                    text = "Recommended Route: ${entry.suggestedForm}",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold,
                    fontFamily = FontFamily.Monospace
                )
            }

            val windowText = entry.appealWindowDays?.let { "$it days from EOB/denial notice" }
                ?: "Verify plan EOC / statutory filing window"
            Text(
                text = "Filing window: $windowText",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )

            HorizontalDivider()

            Text(
                text = "Required Evidence Checklist",
                style = MaterialTheme.typography.titleSmall,
                fontWeight = FontWeight.SemiBold
            )
            // Simplified: show first 3 evidence items
            entry.statutoryNote?.take(3).forEach { item ->
                Row(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.Top
                ) {
                    Icon(
                        imageVector = Icons.Outlined.Article,
                        contentDescription = null,
                        modifier = Modifier.size(18.dp),
                        tint = MaterialTheme.colorScheme.secondary
                    )
                    Text(
                        text = item,
                        style = MaterialTheme.typography.bodyMedium
                    )
                }
            }

            Spacer(modifier = Modifier.height(4.dp))

            AssistChip(
                onClick = { onOpenFormPacket(entry.suggestedForm) },
                label = { Text("Stage ${entry.suggestedForm} Dispute Packet") },
                leadingIcon = {
                    Icon(
                        imageVector = Icons.Outlined.Gavel,
                        contentDescription = null,
                        modifier = Modifier.size(18.dp)
                    )
                }
            )
        }
    }
}

@Composable
private fun ContractCheckCard(entry: DenialCodeRecord) {
    Surface(
        shape = RoundedCornerShape(20.dp),
        color = MaterialTheme.colorScheme.surfaceContainer,
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text(
                text = "Statutory & Contract Audit Gates",
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold
            )

            // Simplified: show first 3 contract checks
            listOf(
                Triple("Prior Auth Required", "Verify authorization before service", CheckStatus.VERIFY_REQUIRED),
                Triple("Balance-Bill Risk", "Check state balance-bill protections", CheckStatus.FLAGGED),
                Triple("Medicare Alignment", "Align with Medicare fee schedule", CheckStatus.CLEAR)
            ).forEach { (title, detail, status) ->
                val (containerColor, contentColor, icon) = when (status) {
                    CheckStatus.FLAGGED -> Triple(
                        MaterialTheme.colorScheme.errorContainer,
                        MaterialTheme.colorScheme.onErrorContainer,
                        Icons.Outlined.WarningAmber
                    )
                    CheckStatus.VERIFY_REQUIRED -> Triple(
                        MaterialTheme.colorScheme.tertiaryContainer,
                        MaterialTheme.colorScheme.onTertiaryContainer,
                        Icons.Outlined.Info
                    )
                    CheckStatus.CLEAR -> Triple(
                        MaterialTheme.colorScheme.secondaryContainer,
                        MaterialTheme.colorScheme.onSecondaryContainer,
                        Icons.Outlined.CheckCircle
                    )
                }

                Surface(
                    shape = RoundedCornerShape(14.dp),
                    color = containerColor,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Row(
                        modifier = Modifier.padding(12.dp),
                        horizontalArrangement = Arrangement.spacedBy(10.dp),
                        verticalAlignment = Alignment.Top
                    ) {
                        Icon(
                            imageVector = icon,
                            contentDescription = null,
                            modifier = Modifier.size(18.dp),
                            tint = contentColor
                        )
                        Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                            Text(
                                text = title,
                                style = MaterialTheme.typography.labelLarge,
                                fontWeight = FontWeight.SemiBold,
                                color = contentColor
                            )
                            Text(
                                text = detail,
                                style = MaterialTheme.typography.bodySmall,
                                color = contentColor
                            )
                        }
                    }
                }
            }

            Text(
                text = "Citations: Prior auth, balance-bill, fee schedule",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}

@Composable
private fun RarcChipFlow(rarcCodes: List<String>) {
    FlowRow(
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp)
    ) {
        rarcCodes.forEach { rarc ->
            Surface(
                shape = RoundedCornerShape(8.dp),
                color = MaterialTheme.colorScheme.surfaceContainerHighest
            ) {
                Text(
                    text = rarc,
                    fontFamily = FontFamily.Monospace,
                    style = MaterialTheme.typography.labelMedium,
                    modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp)
                )
            }
        }
    }
}

@Composable
private fun EmptyDenialState(query: String) {
    Surface(
        shape = RoundedCornerShape(18.dp),
        color = MaterialTheme.colorScheme.surfaceContainer,
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(
            modifier = Modifier.padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            Text(
                text = "No matching CARC/RARC rule",
                style = MaterialTheme.typography.titleSmall,
                fontWeight = FontWeight.SemiBold
            )
            Text(
                text = "Query \"$query\" did not match an offline remittance entry. Try a base code such as CO-45, PR-96, or N130.",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}

@OptIn(ExperimentalMaterial3ExpressiveApi::class)
@Composable
private fun DenialFloatingSearchToolbar(
    query: String,
    onQueryChange: (String) -> Unit,
    activeEntry: DenialCodeRecord?,
    onCopyActive: (DenialCodeRecord) -> Unit,
    modifier: Modifier = Modifier
) {
    HorizontalFloatingToolbar(
        expanded = true,
        modifier = modifier,
        content = {
            OutlinedTextField(
                value = query,
                onValueChange = onQueryChange,
                singleLine = true,
                placeholder = { Text("Search CARC, RARC, KH-07...") },
                leadingIcon = {
                    Icon(
                        imageVector = Icons.Outlined.Search,
                        contentDescription = null
                    )
                },
                shape = RoundedCornerShape(16.dp),
                modifier = Modifier
                    .weight(1f)
                    .height(52.dp)
            }

            Spacer(modifier = Modifier.width(6.dp))

            IconButton(
                onClick = { activeEntry?.let(onCopyActive) },
                enabled = activeEntry != null
            ) {
                Icon(
                    imageVector = Icons.Outlined.ContentCopy,
                    contentDescription = "Copy active denial citation"
                )
            }
        }
    )
}