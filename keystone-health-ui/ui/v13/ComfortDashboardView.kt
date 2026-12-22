package com.keystone.health.ui.v13

// Add-on #10 UI: Comfort & Accessibility dashboard. Reuses BillTtsController
// from #4 for the live voice preview, drives the hub's language and text
// scale, and keeps contrast / reduced-motion preferences in local state.

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.VolumeUp
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Slider
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import java.util.Locale
import kotlin.math.roundToInt

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ComfortDashboardView(
    state: ComfortPreferencesState,
    language: V13Language = V13Language.EN,
    textScale: ComfortTextScale = ComfortTextScale.NORMAL,
    onTextScaleChange: (ComfortTextScale) -> Unit = {},
    onLanguageChange: (V13Language) -> Unit = {},
    onStateChange: (ComfortPreferencesState) -> Unit = {},
    modifier: Modifier = Modifier,
    ttsController: BillTtsController = rememberBillTtsController(
        locale = if (language == V13Language.ES) {
            Locale.forLanguageTag("es-US")
        } else {
            Locale.US
        }
    )
) {
    LaunchedEffect(state.speechRate, ttsController.isReady) {
        if (ttsController.isReady) {
            ttsController.setSpeechRate(state.speechRate)
        }
    }

    Column(
        modifier = modifier
            .verticalScroll(rememberScrollState())
            .padding(16.dp)
            .testTag("v13-comfort"),
        verticalArrangement = Arrangement.spacedBy(14.dp)
    ) {
        ComfortLivePreviewCard(
            state = state,
            language = language,
            isSpeaking = ttsController.isSpeaking,
            onPreviewSpeak = {
                ttsController.setSpeechRate(state.speechRate)
                ttsController.speak(spokenSample(language))
            }
        )

        Card(
            colors = CardDefaults.cardColors(
                containerColor = MaterialTheme.colorScheme.surfaceContainerLow
            )
        ) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(14.dp)
            ) {
                Text(
                    text = localized(
                        "Text scale (${(textScale.fontScale * 100f).roundToInt()}%)",
                        "Tamaño del texto (${(textScale.fontScale * 100f).roundToInt()}%)",
                        language
                    ),
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold
                )
                SingleChoiceSegmentedButtonRow(modifier = Modifier.fillMaxWidth()) {
                    ComfortTextScale.entries.forEachIndexed { index, scale ->
                        SegmentedButton(
                            selected = textScale == scale,
                            onClick = { onTextScaleChange(scale) },
                            shape = SegmentedButtonDefaults.itemShape(
                                index = index,
                                count = ComfortTextScale.entries.size
                            )
                        ) {
                            Text(scale.label(language))
                        }
                    }
                }

                HorizontalDivider()

                Text(
                    text = localized("Contrast", "Contraste", language),
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold
                )
                SingleChoiceSegmentedButtonRow(modifier = Modifier.fillMaxWidth()) {
                    ContrastMode.entries.forEachIndexed { index, mode ->
                        SegmentedButton(
                            selected = state.contrastMode == mode,
                            onClick = { onStateChange(state.copy(contrastMode = mode)) },
                            shape = SegmentedButtonDefaults.itemShape(
                                index = index,
                                count = ContrastMode.entries.size
                            )
                        ) {
                            Text(mode.shortLabel(language))
                        }
                    }
                }
                Text(
                    text = state.contrastMode.description(language),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )

                HorizontalDivider()

                Text(
                    text = localized("Language", "Idioma", language),
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold
                )
                SingleChoiceSegmentedButtonRow(modifier = Modifier.fillMaxWidth()) {
                    V13Language.entries.forEachIndexed { index, option ->
                        SegmentedButton(
                            selected = language == option,
                            onClick = { onLanguageChange(option) },
                            shape = SegmentedButtonDefaults.itemShape(
                                index = index,
                                count = V13Language.entries.size
                            )
                        ) {
                            Text(option.label)
                        }
                    }
                }

                HorizontalDivider()

                ComfortSwitchRow(
                    title = localized("Reduced motion", "Movimiento reducido", language),
                    subtitle = localized(
                        "Minimizes pane transitions and decorative movement",
                        "Minimiza las transiciones y el movimiento decorativo",
                        language
                    ),
                    checked = state.reducedMotion,
                    onCheckedChange = { onStateChange(state.copy(reducedMotion = it)) }
                )

                HorizontalDivider()

                ComfortSwitchRow(
                    title = localized("Read screen aloud", "Leer la pantalla en voz alta", language),
                    subtitle = localized(
                        "Enables voice playback controls on bills and glossaries",
                        "Activa los controles de voz en facturas y glosarios",
                        language
                    ),
                    checked = state.readScreenAloudEnabled,
                    onCheckedChange = { enabled ->
                        if (!enabled) ttsController.stop()
                        onStateChange(state.copy(readScreenAloudEnabled = enabled))
                    }
                )

                if (state.readScreenAloudEnabled) {
                    Text(
                        text = localized(
                            "Voice speed (${"%.2f".format(state.speechRate)}x)",
                            "Velocidad de voz (${"%.2f".format(state.speechRate)}x)",
                            language
                        ),
                        style = MaterialTheme.typography.titleSmall,
                        fontWeight = FontWeight.SemiBold
                    )
                    Slider(
                        value = state.speechRate,
                        onValueChange = {
                            onStateChange(state.copy(speechRate = snapSpeechRate(it)))
                        },
                        valueRange = MIN_SPEECH_RATE..MAX_SPEECH_RATE,
                        steps = 19
                    )
                }
            }
        }

        ttsController.errorMessage?.let { error ->
            Surface(
                color = MaterialTheme.colorScheme.errorContainer,
                shape = MaterialTheme.shapes.small,
                modifier = Modifier.fillMaxWidth()
            ) {
                Text(
                    text = error,
                    color = MaterialTheme.colorScheme.onErrorContainer,
                    style = MaterialTheme.typography.bodySmall,
                    modifier = Modifier.padding(12.dp)
                )
            }
        }

        V13Disclaimer(language)
        Spacer(Modifier.heightIn(min = 12.dp))
    }
}

@Composable
private fun ComfortLivePreviewCard(
    state: ComfortPreferencesState,
    language: V13Language,
    isSpeaking: Boolean,
    onPreviewSpeak: () -> Unit
) {
    val baseDensity = LocalDensity.current
    val previewDensity = Density(density = baseDensity.density, fontScale = state.textScale)
    val highContrast = state.contrastMode == ContrastMode.HIGH
    val containerColor = if (highContrast) {
        MaterialTheme.colorScheme.secondaryContainer
    } else {
        MaterialTheme.colorScheme.surfaceContainerHigh
    }
    val border = if (highContrast) {
        BorderStroke(1.5.dp, MaterialTheme.colorScheme.outline)
    } else {
        null
    }

    CompositionLocalProvider(LocalDensity provides previewDensity) {
        Card(
            colors = CardDefaults.cardColors(containerColor = containerColor),
            border = border,
            modifier = Modifier
                .fillMaxWidth()
                .testTag("v13-comfort-preview")
        ) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Text(
                    text = localized(
                        "Live preview · ${if (state.reducedMotion) "Motion off" else "Motion on"}",
                        "Vista previa · ${if (state.reducedMotion) "Movimiento desactivado" else "Movimiento activado"}",
                        language
                    ),
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = previewHeadline(language),
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold
                )
                Text(
                    text = previewBody(language),
                    style = MaterialTheme.typography.bodyMedium
                )
                if (state.readScreenAloudEnabled) {
                    Button(
                        onClick = onPreviewSpeak,
                        modifier = Modifier
                            .fillMaxWidth()
                            .heightIn(min = 52.dp)
                    ) {
                        Icon(Icons.Outlined.VolumeUp, contentDescription = null)
                        Spacer(Modifier.width(8.dp))
                        Text(
                            if (isSpeaking) {
                                localized("Playing preview…", "Reproduciendo…", language)
                            } else {
                                localized("Preview voice", "Escuchar vista previa", language)
                            }
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun ComfortSwitchRow(
    title: String,
    subtitle: String,
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Column(
            modifier = Modifier
                .weight(1f)
                .padding(end = 12.dp),
            verticalArrangement = Arrangement.spacedBy(2.dp)
        ) {
            Text(
                text = title,
                style = MaterialTheme.typography.bodyLarge,
                fontWeight = FontWeight.Medium
            )
            Text(
                text = subtitle,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
        Switch(checked = checked, onCheckedChange = onCheckedChange)
    }
}
