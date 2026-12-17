package com.keystone.health.ui.audit

// androidTest support: scroll the claim feed to a node before asserting it is
// visible, so assertions don't depend on how many cards fit on screen.

import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.hasScrollToNodeAction
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.ComposeContentTestRule
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performScrollToNode

// Claims are matched by text but never the editable search field, which also
// contains the typed query.
private fun claimMatcher(claimId: String): SemanticsMatcher =
    hasText(claimId, substring = true) and !hasSetTextAction()

/**
 * Reveals a node: prefers scrolling the lazy feed by item, and falls back to
 * scrolling the node's own scrollable ancestor when it is already composed.
 */
fun ComposeContentTestRule.scrollTo(matcher: SemanticsMatcher) {
    try {
        onNode(hasScrollToNodeAction()).performScrollToNode(matcher)
    } catch (_: AssertionError) {
        onNode(matcher).performScrollTo()
    }
}

fun ComposeContentTestRule.assertClaimDisplayed(claimId: String) {
    val matcher = claimMatcher(claimId)
    scrollTo(matcher)
    onNode(matcher).assertIsDisplayed()
}

fun ComposeContentTestRule.assertTextDisplayedInFeed(text: String) {
    val matcher = hasText(text, substring = true) and !hasSetTextAction()
    scrollTo(matcher)
    onNode(matcher).assertIsDisplayed()
}

fun ComposeContentTestRule.scrollToAndClick(matcher: SemanticsMatcher) {
    scrollTo(matcher)
    onNode(matcher).performClick()
}
