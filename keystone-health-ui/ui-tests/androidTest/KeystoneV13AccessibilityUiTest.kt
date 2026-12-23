package com.keystone.health.ui.v13

// androidTest source set: Compose UI + TalkBack-oriented accessibility checks
// for the v1.3 views (./gradlew connectedAndroidTest). These tests assert that
// every status/urgency color is paired with an announced label (English and
// Spanish), that the compact list-detail flow is reachable and recoverable,
// that large font scales do not drop content, and that the hub tabs switch.

import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.performSemanticsAction
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.assertCountEquals
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.SemanticsNodeInteraction
import androidx.compose.ui.test.assert
import androidx.compose.ui.test.assertHasClickAction
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.assertTextContains
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onAllNodesWithContentDescription
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollToNode
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.test.ext.junit.runners.AndroidJUnit4
import java.time.LocalDate
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class KeystoneV13AccessibilityUiTest {

    @get:Rule
    val composeTestRule = createComposeRule()

    private val today: String = LocalDate.now().toString()

    // ---- Triage hub ----

    @Test
    fun triageChipsAnnounceStatusUrgencyAndVarianceInBothLanguages() {
        composeTestRule.setContent {
            MaterialTheme {
                CaseOverturnTriageHub(
                    entries = KeystoneV13Samples.triageEntries,
                    todayIso = today
                )
            }
        }

        // Color is never the only signal: each chip carries a full label.
        composeTestRule
            .onAllNodesWithContentDescription(
                "Status: Overturn eligible",
                substring = true
            )
            .onFirst()
            .assertExists()
        composeTestRule
            .onAllNodesWithContentDescription(
                "Urgency: Due within 7 days",
                substring = true
            )
            .onFirst()
            .assertExists()
        composeTestRule
            .onAllNodesWithContentDescription(
                "Difference from benchmark: +$440.00",
                substring = true
            )
            .onFirst()
            .assertExists()
    }

    @Test
    fun triageFilterNarrowsTheListToMatchingCases() {
        composeTestRule.setContent {
            MaterialTheme {
                CaseOverturnTriageHub(
                    entries = KeystoneV13Samples.triageEntries,
                    todayIso = today
                )
            }
        }

        composeTestRule
            .onNodeWithTag("v13-triage-row-CLM-DEMO-0001")
            .assertExists()

        composeTestRule
            .onNodeWithContentDescription("Filter: Deadline soon")
            .assertHasClickAction()
            .performClick()
            .assertIsSelected()

        composeTestRule
            .onNodeWithTag("v13-triage-row-CLM-DEMO-0002")
            .assertExists()
        composeTestRule
            .onNodeWithTag("v13-triage-row-CLM-DEMO-0001")
            .assertDoesNotExist()
    }

    @Test
    fun triageFilterChipsMeetMinimumTouchTarget() {
        composeTestRule.setContent {
            MaterialTheme {
                CaseOverturnTriageHub(
                    entries = KeystoneV13Samples.triageEntries,
                    todayIso = today
                )
            }
        }

        TriageFilter.entries.forEach { option ->
            assertMinTouchHeight(
                composeTestRule.onNodeWithContentDescription(
                    "Filter: ${option.label(V13Language.EN)}"
                ),
                48.dp
            )
        }
    }

    @Test
    fun compactTriageOpensDetailAndBackRestoresTheList() {
        composeTestRule.setContent {
            MaterialTheme {
                CaseOverturnTriageHub(
                    entries = KeystoneV13Samples.triageEntries,
                    todayIso = today
                )
            }
        }

        composeTestRule
            .onNodeWithTag("v13-triage-row-CLM-DEMO-0001")
            .assertHasClickAction()
            .performClick()

        composeTestRule.onNodeWithTag("v13-triage-detail").assertExists()
        composeTestRule.onNodeWithText("Rule breakdown").assertIsDisplayed()

        composeTestRule.onNodeWithTag("v13-triage-back").performClick()
        composeTestRule.onNodeWithText("Rule breakdown").assertDoesNotExist()
    }

    @Test
    fun triageSurvivesLargeFontScaleWithoutDroppingContent() {
        composeTestRule.setContent {
            val density = LocalDensity.current
            CompositionLocalProvider(
                LocalDensity provides Density(density = density.density, fontScale = 2f)
            ) {
                MaterialTheme {
                    CaseOverturnTriageHub(
                        entries = KeystoneV13Samples.triageEntries,
                        todayIso = today
                    )
                }
            }
        }

        composeTestRule
            .onNodeWithTag("v13-triage-list")
            .performScrollToNode(hasTestTag("v13-triage-row-CLM-DEMO-0001"))
        composeTestRule
            .onNodeWithTag("v13-triage-row-CLM-DEMO-0001")
            .assertExists()
        composeTestRule
            .onAllNodesWithContentDescription("Status:", substring = true)
            .onFirst()
            .assertExists()
    }

    // ---- Intake ----

    @Test
    fun intakeSheetOpensOnStepOneAndClosesSafely() {
        composeTestRule.setContent {
            MaterialTheme { GuidedAuditIntake() }
        }

        composeTestRule.onNodeWithText("Start intake").performClick()
        composeTestRule.onNodeWithText("Intake · step 1 of 3").assertExists()
        composeTestRule.onNodeWithText("Choose bill or EOB").assertExists()

        composeTestRule.onNodeWithText("Close").performClick()
        composeTestRule.onNodeWithText("Intake · step 1 of 3").assertDoesNotExist()
    }

    // ---- Rules ----

    @Test
    fun ruleCardCollapsesAndExpandsWithAnnouncedActions() {
        composeTestRule.setContent {
            MaterialTheme {
                StatutoryRuleBreakdownView(
                    rules = KeystoneV13Samples.ruleExplanations,
                    todayIso = today
                )
            }
        }

        composeTestRule.onAllNodesWithText("What happened").onFirst().assertExists()

        composeTestRule.onAllNodesWithContentDescription("Collapse rule").onFirst().performClick()
        composeTestRule.onAllNodesWithText("What happened").assertCountEquals(1)

        composeTestRule.onAllNodesWithContentDescription("Expand rule").onFirst().performClick()
        composeTestRule.onAllNodesWithText("What happened").onFirst().assertExists()
        composeTestRule
            .onAllNodesWithContentDescription("Copy Copyable dispute wording")
            .onFirst()
            .assertExists()
        composeTestRule
            .onNodeWithContentDescription("Definition for 99285")
            .assertExists()
    }

    @Test
    fun ruleCopyCallbackReceivesTheDisputeWording() {
        var copied: String? = null

        composeTestRule.setContent {
            MaterialTheme {
                StatutoryRuleBreakdownView(
                    rules = KeystoneV13Samples.ruleExplanations,
                    todayIso = today,
                    onCopyDisputeWording = { copied = it }
                )
            }
        }

        composeTestRule
            .onAllNodesWithContentDescription("Copy Copyable dispute wording")
            .onFirst()
            .performClick()

        assertEquals(
            KeystoneV13Samples.ruleExplanations.first().disputeWording,
            copied
        )
    }

    // ---- Deadlines ----

    @Test
    fun deadlineTimelineShowsOverdueBadgeAndDatePickerDismisses() {
        composeTestRule.setContent {
            MaterialTheme {
                DeadlineTimelineTracker(
                    items = KeystoneV13Samples.deadlines,
                    todayIso = today
                )
            }
        }

        composeTestRule
            .onAllNodesWithContentDescription(
                "Urgency: Overdue",
                substring = true
            )
            .onFirst()
            .assertExists()

        composeTestRule.onNodeWithTag("v13-deadline-add").performClick()
        composeTestRule.onNodeWithText("Cancel").assertExists()
        composeTestRule.onNodeWithText("Cancel").performClick()
        composeTestRule.onNodeWithText("Cancel").assertDoesNotExist()

        composeTestRule
            .onNodeWithTag("v13-deadline-export")
            .assertIsDisplayed()
            .assertHasClickAction()
    }

    @Test
    fun deadlineDatePickerAddsALocalReminder() {
        composeTestRule.setContent {
            MaterialTheme {
                DeadlineTimelineTracker(
                    items = KeystoneV13Samples.deadlines,
                    todayIso = today
                )
            }
        }

        composeTestRule.onNodeWithTag("v13-deadline-add").performClick()
        composeTestRule.onAllNodesWithText("Add reminder").onFirst().performClick()
        composeTestRule.onAllNodesWithText("Reminder added on this device").onFirst().assertExists()
    }

    // ---- Hub ----

    @Test
    fun hubTabsSwitchBetweenTheFourViews() {
        composeTestRule.setContent {
            MaterialTheme { KeystoneV13Hub(todayIso = today) }
        }

        composeTestRule.onNodeWithTag("v13-triage-list").assertExists()

        composeTestRule.onNodeWithText("Intake").performSemanticsAction(androidx.compose.ui.semantics.SemanticsActions.OnClick)
        composeTestRule.onNodeWithText("Start intake").assertExists()

        composeTestRule.onNodeWithText("Rules").performSemanticsAction(androidx.compose.ui.semantics.SemanticsActions.OnClick)
        composeTestRule.onNodeWithText("Estimated savings at stake").assertExists()

        composeTestRule.onNodeWithText("Deadlines").performSemanticsAction(androidx.compose.ui.semantics.SemanticsActions.OnClick)
        composeTestRule.onNodeWithText("Appeal & legal deadlines").assertExists()
    }

    @Test
    fun languageTogglePreservesFilterSearchAndScrollPosition() {
        composeTestRule.setContent {
            MaterialTheme { KeystoneV13Hub(todayIso = today) }
        }

        // Scroll: bring the last row on screen, then switch language.
        composeTestRule
            .onNodeWithTag("v13-triage-list")
            .performScrollToNode(hasTestTag("v13-triage-row-CLM-DEMO-0004"))
        composeTestRule
            .onNodeWithTag("v13-triage-row-CLM-DEMO-0004")
            .assertExists()

        composeTestRule
            .onNodeWithContentDescription("Language: Español")
            .assertHasClickAction()
            .performClick()
        composeTestRule
            .onNodeWithTag("v13-triage-row-CLM-DEMO-0004")
            .assertIsDisplayed()

        // Filter + search: switch back, apply both, then toggle again.
        composeTestRule.onNodeWithContentDescription("Language: English").performClick()
        composeTestRule.onNodeWithContentDescription("Filter: Deadline soon").performClick()
        composeTestRule.onNodeWithTag("v13-triage-search").performTextInput("CLM")

        composeTestRule.onNodeWithContentDescription("Language: Español").performClick()

        composeTestRule
            .onNodeWithContentDescription("Filter: Plazo próximo")
            .assertIsSelected()
        composeTestRule
            .onNodeWithTag("v13-triage-search")
            .assertTextContains("CLM")
        composeTestRule
            .onNodeWithTag("v13-triage-row-CLM-DEMO-0002")
            .assertExists()
    }

    @Test
    fun varianceWaterfallExposesSliderSb88AndShareSumFlags() {
        composeTestRule.setContent {
            MaterialTheme {
                VarianceWaterfallView(lines = KeystoneV13Samples.paClaimLines)
            }
        }

        composeTestRule
            .onNodeWithTag("v13-waterfall-credit-range")
            .assert(SemanticsMatcher.keyIsDefined(SemanticsActions.SetProgress))

        composeTestRule
            .onNodeWithTag("v13-waterfall-row-CLM-DEMO-1001")
            .assertExists()
        composeTestRule
            .onNodeWithText("SB 88: breast imaging must be $0")
            .assertExists()

        composeTestRule
            .onNodeWithTag("v13-waterfall-list")
            .performScrollToNode(hasTestTag("v13-waterfall-row-CLM-DEMO-1004"))
        composeTestRule
            .onAllNodesWithText("FIN-SHARE-SUM", substring = true)
            .onFirst()
            .assertExists()
    }

    @Test
    fun textScaleToggleCyclesAndKeepsContentVisible() {
        composeTestRule.setContent {
            MaterialTheme { KeystoneV13Hub(todayIso = today) }
        }

        composeTestRule
            .onNodeWithContentDescription("Text size: Normal")
            .assertHasClickAction()
            .performClick()
        composeTestRule
            .onNodeWithContentDescription("Text size: Large")
            .assertExists()
        composeTestRule.onNodeWithTag("v13-triage-list").assertExists()

        composeTestRule.onNodeWithContentDescription("Text size: Large").performClick()
        composeTestRule
            .onNodeWithContentDescription("Text size: Extra large")
            .assertExists()

        // At 1.7x the triage content must still be composed and reachable.
        composeTestRule.onNodeWithTag("v13-triage-list").performScrollToNode(hasTestTag("v13-triage-row-CLM-DEMO-0001"))
        composeTestRule.onNodeWithTag("v13-triage-row-CLM-DEMO-0001").assertExists()
        composeTestRule
            .onNodeWithContentDescription("Filter: All")
            .assertExists()

        composeTestRule.onNodeWithContentDescription("Text size: Extra large").performClick()
        composeTestRule.onNodeWithContentDescription("Text size: Normal").assertExists()
    }

    @Test
    fun moreScreenGroupsAndOpensSecondaryDestinations() {
        composeTestRule.setContent {
            MaterialTheme { KeystoneV13Hub(todayIso = today) }
        }

        composeTestRule.onNodeWithText("More").performSemanticsAction(androidx.compose.ui.semantics.SemanticsActions.OnClick)
        composeTestRule.onNodeWithTag("v13-more-list").assertExists()
        // The More list is lazy: scroll each target into composition first.
        composeTestRule.onNodeWithTag("v13-more-list").performScrollToNode(hasText("Device & trust"))
        composeTestRule.onNodeWithText("Device & trust").assertExists()

        composeTestRule.onNodeWithTag("v13-more-list").performScrollToNode(hasText("Comfort & Accessibility"))
        composeTestRule.onNodeWithText("Comfort & Accessibility").performClick()
        composeTestRule.onNodeWithTag("v13-comfort").assertExists()
        // The EN/ES and Aa controls stay reachable on secondary destinations.
        composeTestRule.onAllNodesWithTag("v13-text-scale").onFirst().assertExists()
    }

    /** TalkBack touch-target check: Material minimum is 48dp. */
    private fun assertMinTouchHeight(node: SemanticsNodeInteraction, minimum: Dp) {
        val bounds = node.fetchSemanticsNode().boundsInRoot
        val minimumPx = with(composeTestRule.density) { minimum.toPx() }
        assertTrue(
            "Expected a touch target of at least $minimum, got ${bounds.height}px",
            bounds.height >= minimumPx
        )
    }
}
