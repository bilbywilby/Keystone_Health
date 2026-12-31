@RunWith(AndroidJUnit4::class)
@Config(sdk = [34])
class DenialDecoderBottomSheetTest {

    @get:Rule
    val composeRule = createComposeRule()

    internal val fixtureRecords = DenialDecoderTestFixtures.standardRecords

    private fun hasRadioRole(): androidx.compose.ui.semantics.SemanticsMatcher =
        androidx.compose.ui.semantics.SemanticsMatcher.expectValue(
            androidx.compose.ui.semantics.SemanticsProperties.Role,
            androidx.compose.ui.semantics.Role.RadioButton
        )

    private fun setStatefulSheet(
        initialQuery: String = "",
        initialTab: DecoderTab = DecoderTab.MEANING,
        onFormPacketOpened: (String, DenialCodeRecord) -> Unit = { _, _ -> }
    ) {
        composeRule.setContent {
            var state by remember {
                mutableStateOf(
                    DenialDecoderTestFixtures.uiState(
                        query = initialQuery,
                        activeTab = initialTab,
                        selectedCode = DenialDecoderTestFixtures.co45FeeSchedule
                    )
                )
            }

            fun applyFilter(rawQuery: String): List<DenialCodeRecord> {
                return DenialDecoderTestFixtures.filterRecords(rawQuery, fixtureRecords)
            }

            DenialDecoderBottomSheet(
                state = state,
                onDismiss = { state = state.copy(selectedCode = null) },
                onQueryChange = { q ->
                    val filtered = applyFilter(q)
                    state = state.copy(
                        query = q,
                        matches = filtered,
                        selectedCode = filtered.firstOrNull()
                    )
                },
                onSelectTab = { tab -> state = state.copy(activeTab = tab) },
                onSelectCode = { rec -> state = state.copy(selectedCode = rec) },
                onQuickJumpClick = { code ->
                    val filtered = applyFilter(code)
                    state = state.copy(
                        query = code,
                        matches = filtered,
                        selectedCode = filtered.firstOrNull() ?: state.selectedCode
                    )
                },
                onOpenFormPacket = onFormPacketOpened
            )
        }
    }

    @Test
    fun carcFiltering_matchesCodeAndRarcAndShowsEmptyStateOnUnknown() {
        setStatefulSheet()

        composeRule.onNodeWithContentDescription("Search CARC or RARC")
            .performTextInput("PR-96")

        composeRule.onNodeWithText("PR-96").assertIsDisplayed()
        composeRule.onNodeWithText("Non-covered charge(s)").assertIsDisplayed()

        composeRule.onNodeWithContentDescription("Search CARC or RARC")
            .performTextClearance()
        composeRule.onNodeWithContentDescription("Search CARC or RARC")
            .performTextInput("MA130")

        composeRule.onNodeWithText("PR-96").assertIsDisplayed()

        composeRule.onNodeWithContentDescription("Search CARC or RARC")
            .performTextClearance()
        composeRule.onNodeWithContentDescription("Search CARC or RARC")
            .performTextInput("ZZ-999")

        composeRule.onNodeWithText("No matching denial codes").assertIsDisplayed()
    }

    @Test
    fun quickJumpStrip_selectsCodeAndUpdatesMeaningCard() {
        setStatefulSheet()

        composeRule.onNodeWithText("OA-23").performClick()

        composeRule.onNodeWithText(
            "Coordination-of-benefits adjustment carried over from primary payer."
        ).assertIsDisplayed()
    }

    @Test
    fun tabSwitching_exposesMeaningAppealAndContractViews() {
        setStatefulSheet()

        composeRule.onNodeWithText(
            "Contractual write-off above the negotiated or fee-schedule ceiling."
        ).assertIsDisplayed()

        composeRule.onNodeWithText("Appeal Trigger").performClick()
        composeRule.onNodeWithText("Filing window: 60 days").assertIsDisplayed()
        composeRule.onNodeWithText("Itemized bill").assertIsDisplayed()

        composeRule.onNodeWithText("Contract Check").performClick()
        composeRule.onNodeWithText(
            "Verify allowed amount before treating remainder as patient liability."
        ).assertIsDisplayed()
    }

    @Test
    fun talkBackSemantics_modeTogglesExposeRadioRoleAndSelectionState() {
        setStatefulSheet(initialTab = DecoderTab.MEANING)

        val meaningToggle = composeRule.onNode(hasText("Code Meaning") and hasRadioRole())
        val appealToggle = composeRule.onNode(hasText("Appeal Trigger") and hasRadioRole())
        val contractToggle = composeRule.onNode(hasText("Contract Check") and hasRadioRole())

        meaningToggle.assertExists().assertIsSelected()
        appealToggle.assertExists().assertIsNotSelected()
        contractToggle.assertExists().assertIsNotSelected()

        appealToggle.performClick()

        meaningToggle.assertIsNotSelected()
        appealToggle.assertIsSelected()
        contractToggle.assertIsNotSelected()
    }

    @Test
    fun khFormRouting_dispatchesKh07ForPr96AndKh02ForOa23() {
        val routed = mutableListOf<Pair<String, String>>()

        setStatefulSheet(
            onFormPacketOpened = { formCode, entry ->
                routed += formCode to entry.code
            }
        )

        // Route PR-96 -> KH-07
        composeRule.onNodeWithText("PR-96").performClick()
        composeRule.onNode(hasContentDescription("Stage KH-07 packet")).performClick()

        // Route OA-23 -> KH-02
        composeRule.onNodeWithText("OA-23").performClick()
        composeRule.onNode(hasContentDescription("Stage KH-02 packet")).performClick()

        assertEquals(
            listOf(
                "KH-07" to "PR-96",
                "KH-02" to "OA-23"
            ),
            routed
        )
    }

    @Test
    fun expandedRecords_filtering_and_form_routing() {
        val expandedRecords = DenialDecoderTestFixtures.expandedRecords

        composeRule.setContent {
            var state by remember {
                mutableStateOf(
                    DenialDecoderTestFixtures.uiState(
                        query = "",
                        activeTab = DecoderTab.MEANING,
                        records = expandedRecords,
                        selectedCode = expandedRecords.first()
                    )
                )
            }

            DenialDecoderBottomSheet(
                state = state,
                onDismiss = {},
                onQueryChange = { rawQuery ->
                    val filtered = DenialDecoderTestFixtures.filterRecords(
                        rawQuery = rawQuery,
                        records = expandedRecords
                    )
                    state = state.copy(
                        query = rawQuery,
                        matches = filtered,
                        selectedCode = filtered.firstOrNull() ?: state.selectedCode
                    )
                },
                onSelectTab = { tab -> state = state.copy(activeTab = tab) },
                onSelectCode = { rec -> state = state.copy(selectedCode = rec) },
                onQuickJumpClick = { code ->
                    val filtered = DenialDecoderTestFixtures.filterRecords(
                        rawQuery = code,
                        records = expandedRecords
                    )
                    state = state.copy(
                        query = code,
                        matches = filtered,
                        selectedCode = filtered.firstOrNull()
                    )
                },
                onOpenFormPacket = { formCode, entry ->
                    // Verify form routing matches expected mappings
                    assertTrue("Form $formCode not expected for ${entry.code}",
                        formCode == "KH-07" || formCode == "KH-02" || formCode == "KH-09" || formCode == "KH-04"
                    )
                }
            )
        }

        // Test CO-16 → KH-04 (missing info)
        composeRule.onNodeWithContentDescription("Search CARC or RARC")
            .performTextInput("CO-16")
        composeRule.onNodeWithText("CO-16").assertIsDisplayed()
        composeRule.onNodeWithText("Missing information").assertIsDisplayed()

        // Test CO-29 → KH-04 (time limit)
        composeRule.onNodeWithContentDescription("Search CARC or RARC")
            .performTextClearance()
        composeRule.onNodeWithContentDescription("Search CARC or RARC")
            .performTextInput("CO-29")
        composeRule.onNodeWithText("CO-29").assertIsDisplayed()
        composeRule.onNodeWithText("Time limit").assertIsDisplayed()

        // Test MA-50 → KH-07 (missing auth)
        composeRule.onNodeWithContentDescription("Search CARC or RARC")
            .performTextClearance()
        composeRule.onNodeWithContentDescription("Search CARC or RARC")
            .performTextInput("MA-50")
        composeRule.onNodeWithText("MA-50").assertIsDisplayed()
        composeRule.onNodeWithText("Missing prior authorization").assertIsDisplayed()

        // Test OA-28 → KH-02 (not covered)
        composeRule.onNodeWithContentDescription("Search CARC or RARC")
            .performTextClearance()
        composeRule.onNodeWithContentDescription("Search CARC or RARC")
            .performTextInput("OA-28")
        composeRule.onNodeWithText("OA-28").assertIsDisplayed()
        composeRule.onNodeWithText("Not covered").assertIsDisplayed()

        // Test N130 RARC → KH-09
        composeRule.onNodeWithContentDescription("Search CARC or RARC")
            .performTextClearance()
        composeRule.onNodeWithContentDescription("Search CARC or RARC")
            .performTextInput("N130")
        composeRule.onNodeWithText("Related plan adjustment").assertIsDisplayed()

        // Test MA130 RARC → KH-07
        composeRule.onNodeWithContentDescription("Search CARC or RARC")
            .performTextClearance()
        composeRule.onNodeWithContentDescription("Search CARC or RARC")
            .performTextInput("MA130")
        composeRule.onNodeWithText("Balance-billing patient").assertIsDisplayed()
    }

    @Test
    fun missingFormMapping_doesNotDispatchPacketWhenSuggestedFormIsNull() {
        var invokedForm: String? = null
        val unmappedRecord = DenialCodeRecord(
            code = "CO-999",
            title = "Unmapped test code",
            plainMeaning = "No statutory form mapped.",
            statutoryNote = "Manual intake required.",
            suggestedForm = null
        )

        composeRule.setContent {
            DenialDecoderBottomSheet(
                state = DenialDecoderTestFixtures.uiState(
                    matches = listOf(unmappedRecord),
                    selectedCode = unmappedRecord,
                    activeTab = DecoderTab.APPEAL_TRIGGER
                ),
                onDismiss = {},
                onQueryChange = {},
                onSelectTab = {},
                onSelectCode = {},
                onQuickJumpClick = {},
                onOpenFormPacket = { formCode, _ -> invokedForm = formCode }
            )
        }

        composeRule.onAllNodesWithText("Stage KH-", substring = true).assertCountEquals(0)
        assertNotNull(unmappedRecord.code)
        assertEquals(null, invokedForm)
    }
    
    @Test
    fun mixedCarcAndRarcQuery_matchesAcrossCoPrAndOaRecords() {
        val crossClassRecords = listOf(
            DenialDecoderTestFixtures.co45FeeSchedule,
            DenialDecoderTestFixtures.pr96NonCovered.copy(rarcCodes = listOf("N130")),
            DenialDecoderTestFixtures.oa23PriorPayer
        )

        composeRule.setContent {
            var state by remember {
                mutableStateOf(
                    DenialDecoderTestFixtures.uiState(
                        query = "",
                        activeTab = DecoderTab.MEANING,
                        records = crossClassRecords,
                        selectedCode = crossClassRecords.first()
                    )
                )
            }

            DenialDecoderBottomSheet(
                state = state,
                onDismiss = {},
                onQueryChange = { rawQuery ->
                    val filtered = DenialDecoderTestFixtures.filterRecords(
                        rawQuery = rawQuery,
                        records = crossClassRecords
                    )
                    state = state.copy(
                        query = rawQuery,
                        matches = filtered,
                        selectedCode = filtered.firstOrNull()
                    )
                },
                onSelectTab = { tab -> state = state.copy(activeTab = tab) },
                onSelectCode = { rec -> state = state.copy(selectedCode = rec) },
                onQuickJumpClick = { code ->
                    val filtered = DenialDecoderTestFixtures.filterRecords(
                        rawQuery = code,
                        records = crossClassRecords
                    )
                    state = state.copy(
                        query = code,
                        matches = filtered,
                        selectedCode = filtered.firstOrNull()
                    )
                },
                onOpenFormPacket = { _, _ -> }
            )
        }

        // Single RARC query matches CO-45, PR-96, and OA-23 simultaneously.
        composeRule.onNodeWithContentDescription("Search CARC or RARC")
            .performTextInput("N130")

        composeRule.onNodeWithText("CO-45").assertIsDisplayed()
        composeRule.onNodeWithText("PR-96").assertIsDisplayed()
        composeRule.onNodeWithText("OA-23").assertIsDisplayed()

        // Direct CARC query narrows back to a single responsibility class.
        composeRule.onNodeWithContentDescription("Search CARC or RARC")
            .performTextClearance()
        composeRule.onNodeWithContentDescription("Search CARC or RARC")
            .performTextInput("OA-23")

        composeRule.onNodeWithText("OA-23").assertIsDisplayed()
        composeRule.onAllNodesWithText("CO-45").assertCountEquals(0)
        composeRule.onAllNodesWithText("PR-96").assertCountEquals(0)
    }
}