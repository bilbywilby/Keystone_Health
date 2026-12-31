package com.antigem.auditutils

import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.semantics.LiveRegionMode

/**
 * Helpers to attach TalkBack semantics to composable nodes.
 */
object AccessibilitySemantics {

    fun contentDescriptionLabel(text: String): Modifier = Modifier.semantics { contentDescription = text }

    fun stateDescriptionLabel(text: String): Modifier = Modifier.semantics { stateDescription = text }

    fun headingModifier(): Modifier = Modifier.semantics { heading() }

    fun politeLiveRegion(): Modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite }
}
