package com.keystone.health.ui.v13

// Add-on #11 UI: "Explain this bill" glossary mode. Every term is an
// AssistChip with a persistent RichTooltip (speak / close actions) and each
// line has a large, TalkBack-labelled speaker button backed by the
// lifecycle-scoped BillTtsController.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.VolumeUp
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.RichTooltip
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TooltipBox
import androidx.compose.material3.TooltipDefaults
import androidx.compose.material3.rememberTooltipState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import java.util.Locale
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun GlossaryView(
    language: V13Language = V13Language.EN,
    lines: List<BillGlossaryLine> = DefaultBillGlossary.sampleLines,
    modifier: Modifier = Modifier,
    ttsController: BillTtsController = rememberBillTtsController(
        locale = if (language == V13Language.ES) Locale.forLanguageTag("es-US") else Locale.US
    )
) {
    LazyColumn(
        modifier = modifier
            .fillMaxSize()
            .testTag("v13-glossary"),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        item(key = "intro") {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    text = localized(
                        "Tap any highlighted term for a plain-language explanation, or use the speaker button to hear the line read aloud.",
                        "Toca cualquier término resaltado para una explicación simple, o usa el altavoz para escuchar la línea.",
                        language
                    ),
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.weight(1f)
                )
                if (ttsController.isSpeaking) {
                    TextButton(onClick = { ttsController.stop() }) {
                        Text(localized("Stop", "Detener", language))
                    }
                }
            }
        }

        ttsController.errorMessage?.let { error ->
            item(key = "tts-error") {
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
        }

        items(lines, key = { it.lineId }) { line ->
            GlossaryBillLineCard(
                line = line,
                language = language,
                ttsController = ttsController
            )
        }

        item(key = "glossary-disclaimer") { V13Disclaimer(language) }
    }
}

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
private fun GlossaryBillLineCard(
    line: BillGlossaryLine,
    language: V13Language,
    ttsController: BillTtsController
) {
    Card(
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surfaceContainerLow
        ),
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = line.rawLabel,
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold,
                    modifier = Modifier.weight(1f)
                )
                Text(
                    text = line.amountFormatted,
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold
                )
            }

            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                line.terms.forEach { term ->
                    GlossaryTermTooltipChip(
                        term = term,
                        language = language,
                        onReadTerm = {
                            ttsController.speak(spokenTermText(term, language))
                        }
                    )
                }
            }

            Button(
                onClick = { ttsController.speak(line.spokenSummary(language)) },
                modifier = Modifier
                    .fillMaxWidth()
                    .heightIn(min = 52.dp)
                    .semantics {
                        contentDescription =
                            "Read bill line aloud: ${line.rawLabel}"
                    }
            ) {
                Icon(Icons.Outlined.VolumeUp, contentDescription = null)
                Spacer(Modifier.width(8.dp))
                Text(localized("Read line aloud", "Leer la línea en voz alta", language))
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun GlossaryTermTooltipChip(
    term: GlossaryTerm,
    language: V13Language,
    onReadTerm: () -> Unit
) {
    val tooltipState = rememberTooltipState(isPersistent = true)
    val scope = rememberCoroutineScope()

    TooltipBox(
        positionProvider = TooltipDefaults.rememberRichTooltipPositionProvider(),
        state = tooltipState,
        tooltip = {
            RichTooltip(
                title = { Text(term.term) },
                action = {
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        TextButton(onClick = onReadTerm) {
                            Text(localized("Speak", "Escuchar", language))
                        }
                        TextButton(onClick = { scope.launch { tooltipState.dismiss() } }) {
                            Text(localized("Close", "Cerrar", language))
                        }
                    }
                }
            ) {
                Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text(term.explanation(language))
                    term.statutoryNote?.let { note ->
                        Text(
                            text = note,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            }
        }
    ) {
        AssistChip(
            onClick = { scope.launch { tooltipState.show() } },
            label = { Text(term.term) }
        )
    }
}
