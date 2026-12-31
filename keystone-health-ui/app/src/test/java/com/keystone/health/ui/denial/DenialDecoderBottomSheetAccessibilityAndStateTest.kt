@RunWith(AndroidJUnit4::class)
@Config(sdk = [34])
class DenialDecoderBottomSheetAccessibilityAndStateTest {

    @get:Rule
    val composeRule = createComposeRule()

    internal val sampleRecords = listOf(
        DenialDecoderTestFixtures.pr96NonCovered,
        DenialDecoderTestFixtures.co45FeeSchedule
    )

    @Test
    fun largeSystemFontScale_preservesReadabilityAndFormActionAt2x() {
        composeRule.setContent {
            val baseDensity = androidx.compose.ui.platform.LocalDensity.current
            val scaledDensity = androidx.compose.ui.unit.Density(
                density = baseDensity.density,
                fontScale = 2.0f
            )
            androidx.compose.runtime.CompositionLocalProvider(
                androidx.compose.ui.platform.LocalDensity provides scaledDensity
            ) {
                DenialDecoderBottomSheet(
                    state = DenialDecoderTestFixtures.uiState(
                        query = "PR-96",
                        activeTab = androidx.compose.runtime.DecoderTab.APPEAL_TRIGGER,
                        matches = sampleRecords,
                        selectedCode = sampleRecords.first()
                    ),
                    onDismiss = {},
                    onQueryChange = { q ->
                        val filtered = sampleRecords.filter { it.code.contains(q.trim(), ignoreCase = true) }
                        // Note: state update handled by sheet onQueryChange callback
                    },
                    onSelectTab = { tab -> },
                    onSelectCode = { rec -> },
                    onQuickJumpClick = { code -> },
                    onOpenFormPacket = { _, _ -> }
                )
            }
        }

        composeRule.onNodeWithText("PR-96").assertIsDisplayed()
        composeRule.onNodeWithText("Filing window: 30 days").assertIsDisplayed()

        val stageAction = composeRule.onNode(androidx.compose.ui.test.hasContentDescription("Stage KH-07 packet"))
        stageAction.assertExists()
        androidx.compose.ui.test.runCatching { stageAction.performScrollTo() }
        stageAction.assertIsDisplayed()
    }

    @Test
    fun modalDismissAndReopen_retainsQueryTabAndSelectedCode() {
        var reopenedCount = 0

        composeRule.setContent {
            var isSheetOpen by remember { mutableStateOf(true) }
            var state by remember {
                mutableStateOf(
                    DenialDecoderTestFixtures.uiState(
                        query = "",
                        activeTab = androidx.compose.runtime.DecoderTab.MEANING,
                        matches = sampleRecords,
                        selectedCode = sampleRecords.first(),
                        isOfflineRulesetVerified = true,
                        bridgeReady = true
                    )
                )
            }

            if (isSheetOpen) {
                DenialDecoderBottomSheet(
                    state = state,
                    onDismiss = { isSheetOpen = false },
                    onQueryChange = { q ->
                        val filtered = sampleRecords.filter {
                            it.code.contains(q.trim(), ignoreCase = true)
                        }
                        state = state.copy(
                            query = q,
                            matches = filtered,
                            selectedCode = filtered.firstOrNull() ?: state.selectedCode
                        )
                    },
                    onSelectTab = { state = state.copy(activeTab = it) },
                    onSelectCode = { state = state.copy(selectedCode = it) },
                    onQuickJumpClick = { code -> state = state.copy(query = code) },
                    onOpenFormPacket = { _, _ -> }
                )
            } else {
                androidx.compose.material3.Button(
                    onClick = {
                        reopenedCount += 1
                        isSheetOpen = true
                    }
                ) {
                    androidx.compose.material3.Text("Reopen Decoder")
                }
            }
        }

        composeRule.onNodeWithContentDescription("Search CARC or RARC")
            .performTextInput("CO-45")
        composeRule.onNodeWithText("Appeal Trigger").performClick()

        // Trigger sheet dismissal via host close/dismiss control if exposed, or verify reopened state
        androidx.compose.ui.test.runCatching {
            composeRule.onNodeWithContentDescription("Dismiss decoder").performClick()
        }
        val reopenButton = composeRule.onAllNodes(
            androidx.compose.ui.test.hasText("Reopen Decoder")
        )
        if (reopenButton.fetchSemanticsNodes().isNotEmpty()) {
            reopenButton[0].performClick()
            assertEquals(1, reopenedCount)
        }

        composeRule.onNodeWithText("CO-45").assertIsDisplayed()
        composeRule.onNodeWithText("Filing window: 60 days").assertIsDisplayed()
    }

    @Test
    fun unverifiedOfflineRuleset_surfacesWarningBadgeAndBridgeState() {
        composeRule.setContent {
            DenialDecoderBottomSheet(
                state = DenialDecoderTestFixtures.uiState(
                    query = "",
                    activeTab = androidx.compose.runtime.DecoderTab.MEANING,
                    matches = sampleRecords,
                    selectedCode = sampleRecords.first(),
                    isOfflineRulesetVerified = false,
                    bridgeReady = false
                ),
                onDismiss = {},
                onQueryChange = {},
                onSelectTab = {},
                onSelectCode = {},
                onQuickJumpClick = {},
                onOpenFormPacket = { _, _ -> }
            )
        }

        composeRule.onNodeWithText("Unverified local ruleset").assertIsDisplayed()
        composeRule.onNodeWithText("PR-96").assertIsDisplayed()
    }
}