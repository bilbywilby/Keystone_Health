package com.keystone.health.ui.v13

// Adaptive scaffolds for add-on #2. The supporting pane lives in the
// scaffold's own supporting/extra slot, separate from the primary detail
// selection, and its state is owned by SupportingPaneState.
//
// adaptive-layout 1.0.0 naming: ListDetailPaneScaffold uses the Extra role;
// SupportingPaneScaffold has a dedicated Main/Supporting role pair.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material.icons.outlined.Star
import androidx.compose.material.icons.outlined.StarBorder
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.adaptive.ExperimentalMaterial3AdaptiveApi
import androidx.compose.material3.adaptive.layout.ListDetailPaneScaffold
import androidx.compose.material3.adaptive.layout.ListDetailPaneScaffoldRole
import androidx.compose.material3.adaptive.layout.PaneAdaptedValue
import androidx.compose.material3.adaptive.layout.SupportingPaneScaffold
import androidx.compose.material3.adaptive.layout.SupportingPaneScaffoldRole
import androidx.compose.material3.adaptive.navigation.ThreePaneScaffoldNavigator
import androidx.compose.runtime.Composable
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3AdaptiveApi::class)
@Composable
fun <K, P> KeystoneV13ListDetailScaffold(
    navigator: ThreePaneScaffoldNavigator<K>,
    supportingState: SupportingPaneState<P>,
    language: V13Language,
    onTogglePinSupporting: () -> Unit,
    onDismissSupporting: () -> Unit,
    listContent: @Composable () -> Unit,
    detailContent: @Composable (onOpenSupporting: () -> Unit) -> Unit,
    supportingContent: @Composable (P) -> Unit,
    modifier: Modifier = Modifier
) {
    val supportingAdapted = navigator.scaffoldValue[ListDetailPaneScaffoldRole.Extra]
    val showSupportingSlot = supportingState.isVisible &&
        supportingAdapted != PaneAdaptedValue.Hidden
    val scope = rememberCoroutineScope()

    ListDetailPaneScaffold(
        directive = navigator.scaffoldDirective,
        value = navigator.scaffoldValue,
        listPane = {
            listContent()
        },
        detailPane = {
            detailContent {
                scope.launch {
                    navigator.navigateTo(ListDetailPaneScaffoldRole.Extra)
                }
            }
        },
        extraPane = {
            val payload = supportingState.payload
            if (showSupportingSlot && payload != null) {
                SupportingPaneFrame(
                    language = language,
                    isPinned = supportingState.mode == SupportingPaneMode.PINNED_REFERENCE,
                    onTogglePin = onTogglePinSupporting,
                    onDismiss = {
                        onDismissSupporting()
                        scope.launch { navigator.navigateBack() }
                    }
                ) {
                    supportingContent(payload)
                }
            }
        },
        modifier = modifier
    )
}

@OptIn(ExperimentalMaterial3AdaptiveApi::class)
@Composable
fun <P> KeystoneV13SupportingScaffold(
    navigator: ThreePaneScaffoldNavigator<P>,
    supportingState: SupportingPaneState<P>,
    language: V13Language,
    onTogglePinSupporting: () -> Unit,
    onDismissSupporting: () -> Unit,
    mainContent: @Composable (onOpenSupporting: () -> Unit) -> Unit,
    supportingContent: @Composable (P) -> Unit,
    modifier: Modifier = Modifier
) {
    val supportingAdapted = navigator.scaffoldValue[SupportingPaneScaffoldRole.Supporting]
    val showSupporting = supportingState.isVisible &&
        supportingAdapted != PaneAdaptedValue.Hidden
    val scope = rememberCoroutineScope()

    SupportingPaneScaffold(
        directive = navigator.scaffoldDirective,
        value = navigator.scaffoldValue,
        mainPane = {
            mainContent {
                scope.launch {
                    navigator.navigateTo(SupportingPaneScaffoldRole.Supporting)
                }
            }
        },
        supportingPane = {
            val payload = supportingState.payload
            if (showSupporting && payload != null) {
                SupportingPaneFrame(
                    language = language,
                    isPinned = supportingState.mode == SupportingPaneMode.PINNED_REFERENCE,
                    onTogglePin = onTogglePinSupporting,
                    onDismiss = {
                        onDismissSupporting()
                        scope.launch { navigator.navigateBack() }
                    }
                ) {
                    supportingContent(payload)
                }
            }
        },
        modifier = modifier
    )
}

@Composable
private fun SupportingPaneFrame(
    language: V13Language,
    isPinned: Boolean,
    onTogglePin: () -> Unit,
    onDismiss: () -> Unit,
    content: @Composable () -> Unit
) {
    Surface(
        tonalElevation = 1.dp,
        modifier = Modifier.fillMaxSize()
    ) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = localized("Supporting Pane", "Panel de apoyo", language),
                    style = MaterialTheme.typography.titleMedium,
                    modifier = Modifier.semantics { heading() }
                )
                Row {
                    IconButton(onClick = onTogglePin) {
                        Icon(
                            imageVector = if (isPinned) Icons.Outlined.Star else Icons.Outlined.StarBorder,
                            contentDescription = if (isPinned) {
                                localized("Unpin reference", "Desfijar referencia", language)
                            } else {
                                localized("Pin reference", "Fijar referencia", language)
                            }
                        )
                    }
                    IconButton(onClick = onDismiss) {
                        Icon(
                            Icons.Outlined.Close,
                            contentDescription = localized(
                                "Close supporting pane",
                                "Cerrar panel de apoyo",
                                language
                            )
                        )
                    }
                }
            }
            content()
        }
    }
}
