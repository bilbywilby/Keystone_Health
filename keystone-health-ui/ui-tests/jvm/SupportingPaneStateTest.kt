package com.keystone.health.ui.v13

// JVM unit tests for the supporting-pane reducer (#2).

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class SupportingPaneStateTest {

    @Test
    fun hiddenByDefault() {
        val state = SupportingPaneState<String>()
        assertEquals(SupportingPaneMode.HIDDEN, state.mode)
        assertFalse(state.isVisible)
        assertNull(state.payload)
    }

    @Test
    fun openContextShowsThePayload() {
        val state = SupportingPaneState<String>().openContext("45 CFR 149.110")
        assertEquals(SupportingPaneMode.CONTEXT_AUDIT, state.mode)
        assertEquals("45 CFR 149.110", state.payload)
        assertTrue(state.isVisible)
    }

    @Test
    fun pinAndUnpin() {
        val opened = SupportingPaneState<String>().openContext("citation")
        val pinned = opened.pin()
        assertEquals(SupportingPaneMode.PINNED_REFERENCE, pinned.mode)
        assertEquals("citation", pinned.payload)

        val unpinned = pinned.unpin()
        assertEquals(SupportingPaneMode.CONTEXT_AUDIT, unpinned.mode)
        assertEquals("citation", unpinned.payload)
    }

    @Test
    fun pinWithoutPayloadStaysHidden() {
        val state = SupportingPaneState<String>().pin()
        assertEquals(SupportingPaneMode.HIDDEN, state.mode)
        assertFalse(state.isVisible)
    }

    @Test
    fun selectionChangeClearsContextButKeepsPin() {
        val context = SupportingPaneState<String>().openContext("context")
        assertEquals(SupportingPaneState<String>(), context.onPrimarySelectionChanged())

        val pinned = context.pin()
        assertEquals(pinned, pinned.onPrimarySelectionChanged())
        assertEquals(SupportingPaneMode.PINNED_REFERENCE, pinned.onPrimarySelectionChanged().mode)
    }

    @Test
    fun pinningOnePayloadAndChangingPayloadKeepsThePinnedReference() {
        val pinned = SupportingPaneState<String>().openContext("first").pin()
        val afterSelection = pinned.onPrimarySelectionChanged()
        assertEquals("first", afterSelection.payload)
    }

    @Test
    fun dismissResetsEverything() {
        val state = SupportingPaneState<String>().openContext("x").pin().dismiss()
        assertEquals(SupportingPaneState<String>(), state)
    }

    @Test
    fun unpinOnNonPinnedStateIsANoOp() {
        val context = SupportingPaneState<String>().openContext("x")
        assertEquals(context, context.unpin())
    }
}
