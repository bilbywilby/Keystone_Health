package com.keystone.health.ui.audit

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.ColorScheme
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Typography
import androidx.compose.runtime.Composable
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.keystone.health.ui.theme.KeystoneClinicalTheme

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ClaimAuditScreenWithReadingModes(
    viewModel: AuditInspectorViewModel,
    darkTheme: Boolean,
    modifier: Modifier = Modifier,
    onThemeObserved: ((ColorScheme, Typography) -> Unit)? = null
) {
    val feedState = viewModel.feedUiState.collectAsStateWithLifecycle()
    val highContrast = feedState.uiState.highContrast
    val largeText = feedState.uiState.largeText

    KeystoneClinicalTheme(
        darkTheme = darkTheme,
        highContrast = highContrast,
        largeText = largeText
    ) {
        if (onThemeObserved != null) {
            val activeScheme = MaterialTheme.colorScheme
            val activeTypography = MaterialTheme.typography
            SideEffect {
                onThemeObserved(activeScheme, activeTypography)
            }
        }

        Surface(
            modifier = modifier,
            color = MaterialTheme.colorScheme.background
        ) {
            Column(modifier = Modifier.fillMaxWidth()) {
                ClinicalReadingModeBar(
                    highContrast = highContrast,
                    largeText = largeText,
                    onToggleHighContrast = viewModel::toggleHighContrast,
                    onToggleLargeText = viewModel::toggleLargeText
                )
                ClaimAndRatingAreaInspectorRoute(
                    viewModel = viewModel,
                    modifier = Modifier.weight(1f)
                )
            }
        }
    }
}