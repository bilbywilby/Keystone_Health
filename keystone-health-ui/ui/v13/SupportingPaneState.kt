package com.keystone.health.ui.v13

// Supporting pane state for add-on #2. Kept separate from the primary detail
// selection so switching the selected case cannot silently corrupt the
// supporting context, while the user can still open, pin or dismiss it.

enum class SupportingPaneMode {
    HIDDEN,
    CONTEXT_AUDIT,
    PINNED_REFERENCE
}

data class SupportingPaneState<T>(
    val mode: SupportingPaneMode = SupportingPaneMode.HIDDEN,
    val payload: T? = null
) {
    val isVisible: Boolean
        get() = mode != SupportingPaneMode.HIDDEN && payload != null

    fun openContext(payload: T): SupportingPaneState<T> =
        copy(mode = SupportingPaneMode.CONTEXT_AUDIT, payload = payload)

    /** Pins the current payload; a pane with nothing to show stays hidden. */
    fun pin(): SupportingPaneState<T> =
        if (payload == null) this else copy(mode = SupportingPaneMode.PINNED_REFERENCE)

    /** Removes the pin, keeping the payload as plain context. */
    fun unpin(): SupportingPaneState<T> =
        if (mode == SupportingPaneMode.PINNED_REFERENCE) {
            copy(mode = SupportingPaneMode.CONTEXT_AUDIT)
        } else {
            this
        }

    fun dismiss(): SupportingPaneState<T> = SupportingPaneState()

    /**
     * Call when the primary selection changes: context-only panes are cleared,
     * but a pane the user pinned stays pinned on purpose.
     */
    fun onPrimarySelectionChanged(): SupportingPaneState<T> = when (mode) {
        SupportingPaneMode.PINNED_REFERENCE -> this
        SupportingPaneMode.CONTEXT_AUDIT -> SupportingPaneState()
        SupportingPaneMode.HIDDEN -> this
    }
}
