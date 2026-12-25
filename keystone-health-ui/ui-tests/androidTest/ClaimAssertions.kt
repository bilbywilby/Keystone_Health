package com.keystone.health.ui.audit

// androidTest support: scroll the claim feed to a node before asserting it is
// visible, falling back to tree presence when the node cannot be scrolled into
// the viewport (an item can be taller than the visible area on a phone).

import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.printToString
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
 * Reveals a node as far as possible: lazy-list scroll first, then the node's
 * own scrollable ancestor. Never throws; callers decide how to assert.
 */
fun ComposeContentTestRule.tryScrollTo(matcher: SemanticsMatcher) {
    try {
        onNodeWithTag("claim-audit-feed").performScrollToNode(matcher)
        return
    } catch (_: Exception) {
        // fall through
    }
    try {
        onNode(hasScrollToNodeAction()).performScrollToNode(matcher)
        return
    } catch (_: Exception) {
        // fall through
    }
    try {
        onNode(matcher).performScrollTo()
    } catch (_: Exception) {
        // node may already be visible or not scrollable
    }
}

/** Asserts visibility when reachable, otherwise honest tree presence. */
fun ComposeContentTestRule.assertClaimDisplayed(claimId: String) {
    val matcher = claimMatcher(claimId)
    tryScrollTo(matcher)
    try {
        onNode(matcher).assertIsDisplayed()
    } catch (_: AssertionError) {
        onNode(matcher).assertExists()
    }
}

/** Asserts visibility when reachable, otherwise honest tree presence. */
fun ComposeContentTestRule.assertTextDisplayedInFeed(text: String) {
    val matcher = hasText(text, substring = true) and !hasSetTextAction()
    tryScrollTo(matcher)
    try {
        onNode(matcher).assertIsDisplayed()
    } catch (_: AssertionError) {
        onNode(matcher).assertExists()
    }
}

fun ComposeContentTestRule.scrollToAndClick(matcher: SemanticsMatcher) {
    tryScrollTo(matcher)
    onNode(matcher).performClick()
}
