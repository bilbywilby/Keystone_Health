package com.keystone.health.ui.v13

// Statute Radar UI: TextFieldState-backed search over the citation registry,
// topic suggestion chips and scored result cards.

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.input.TextFieldLineLimits
import androidx.compose.foundation.text.input.rememberTextFieldState
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material3.AssistChip
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
fun StatuteRadarView(
    language: V13Language = V13Language.EN,
    modifier: Modifier = Modifier
) {
    val queryState = rememberTextFieldState()
    val query = queryState.text.toString()
    val results = remember(query) { StatuteCatalog.search(query) }
    val topics = remember(query) { StatuteCatalog.suggestTopics(query).take(8) }
    var selectedTopic by rememberSaveable { mutableStateOf<String?>(null) }

    val filtered = if (selectedTopic == null) {
        results
    } else {
        results.filter { selectedTopic in it.entry.topics }
    }

    Column(
        modifier = modifier
            .fillMaxSize()
            .testTag("v13-statute-radar")
    ) {
        OutlinedTextField(
            state = queryState,
            label = {
                Text(localized("Search laws and protections", "Busca leyes y protecciones", language))
            },
            leadingIcon = { Icon(Icons.Outlined.Search, contentDescription = null) },
            lineLimits = TextFieldLineLimits.SingleLine,
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp)
                .testTag("v13-statute-query")
        )

        if (topics.isNotEmpty()) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .horizontalScroll(rememberScrollState())
                    .padding(horizontal = 16.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                topics.forEach { topic ->
                    FilterChip(
                        selected = selectedTopic == topic,
                        onClick = {
                            selectedTopic = if (selectedTopic == topic) null else topic
                        },
                        label = { Text(topic) }
                    )
                }
            }
        }

        Text(
            text = localized(
                "${filtered.size} match(es)",
                "${filtered.size} coincidencia(s)",
                language
            ),
            style = MaterialTheme.typography.labelMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(horizontal = 16.dp, vertical = 8.dp)
        )

        LazyColumn(
            modifier = Modifier.fillMaxSize(),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            items(filtered, key = { it.entry.id }) { result ->
                ElevatedCard(Modifier.fillMaxWidth()) {
                    Column(
                        modifier = Modifier.padding(14.dp),
                        verticalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        Text(
                            text = result.entry.title(language),
                            style = MaterialTheme.typography.titleSmall,
                            fontWeight = FontWeight.SemiBold
                        )
                        Text(
                            text = result.entry.citation,
                            style = MaterialTheme.typography.labelSmall,
                            fontFamily = FontFamily.Monospace,
                            color = MaterialTheme.colorScheme.primary
                        )
                        Text(
                            text = result.entry.summary(language),
                            style = MaterialTheme.typography.bodyMedium
                        )
                        FlowRow(
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                            verticalArrangement = Arrangement.spacedBy(6.dp)
                        ) {
                            result.entry.topics.forEach { topic ->
                                AssistChip(
                                    onClick = { selectedTopic = topic },
                                    label = { Text(topic) }
                                )
                            }
                        }
                    }
                }
            }
            if (filtered.isEmpty()) {
                item(key = "empty") {
                    Text(
                        text = localized(
                            "No matching protection. Try a shorter word like \"collection\" or \"breast\".",
                            "Ninguna protección coincide. Prueba una palabra más corta como \"cobro\" o \"mamaria\".",
                            language
                        ),
                        style = MaterialTheme.typography.bodyMedium,
                        modifier = Modifier.padding(vertical = 12.dp)
                    )
                }
            }
            item(key = "radar-disclaimer") { V13Disclaimer(language) }
        }
    }
}
