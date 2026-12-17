package com.keystone.health.ui.audit

// Requires: androidx.compose.material3 (1.5.0+), material-icons-extended,
// androidx.compose.foundation:foundation (TextFieldState APIs).

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.text.input.TextFieldState
import androidx.compose.foundation.text.input.clearText
import androidx.compose.foundation.text.input.setTextAndPlaceCursorAtEnd
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Business
import androidx.compose.material.icons.outlined.Clear
import androidx.compose.material.icons.outlined.History
import androidx.compose.material.icons.outlined.MedicalInformation
import androidx.compose.material.icons.outlined.NorthWest
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ListItem
import androidx.compose.material3.ListItemDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.SearchBar
import androidx.compose.material3.SearchBarDefaults
import androidx.compose.material3.SearchBarValue
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Text
import androidx.compose.material3.rememberSearchBarState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch

enum class ClaimSortOption(val label: String) {
    DEADLINE("Deadline"),
    BILLED_AMOUNT("Billed Amount")
}

@Immutable
data class ClaimAuditQueryState(
    val searchQuery: String = "",
    val sortOption: ClaimSortOption = ClaimSortOption.DEADLINE
) {
    fun matches(claim: ClaimAuditRecord): Boolean {
        val needle = searchQuery.trim()
        if (needle.isEmpty()) return true

        val inHeader = claim.providerName.contains(needle, ignoreCase = true) ||
            claim.carrierName.contains(needle, ignoreCase = true) ||
            claim.claimId.contains(needle, ignoreCase = true)

        val inLineItems = claim.lineItems.any { line ->
            line.cptCode.contains(needle, ignoreCase = true) ||
                line.description.contains(needle, ignoreCase = true)
        }

        return inHeader || inLineItems
    }
}

fun List<ClaimAuditRecord>.sortedForAudit(sortOption: ClaimSortOption): List<ClaimAuditRecord> =
    when (sortOption) {
        ClaimSortOption.DEADLINE -> sortedWith(
            compareBy<ClaimAuditRecord> { it.appealDeadline }
                .thenByDescending { it.totalBilledCents }
                .thenBy { it.claimId }
        )
        ClaimSortOption.BILLED_AMOUNT -> sortedWith(
            compareByDescending<ClaimAuditRecord> { it.totalBilledCents }
                .thenBy { it.appealDeadline }
                .thenBy { it.claimId }
        )
    }

enum class SearchSuggestionKind(val label: String) {
    CPT_CODE("CPT"),
    PROVIDER("Provider")
}

@Immutable
data class RecentAuditSuggestion(
    val value: String,
    val kind: SearchSuggestionKind,
    val subtitle: String? = null
)

fun TextFieldState.applyQuery(query: String) {
    setTextAndPlaceCursorAtEnd(query)
}

fun List<String>.recordRecentQuery(
    rawQuery: String,
    maxItems: Int = 6
): List<String> {
    val cleaned = rawQuery.trim()
    if (cleaned.isEmpty()) return this
    return (listOf(cleaned) + filterNot { it.equals(cleaned, ignoreCase = true) })
        .take(maxItems)
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ClaimAuditSearchAndSortHeader(
    textFieldState: TextFieldState,
    recentSuggestions: List<RecentAuditSuggestion>,
    selectedSort: ClaimSortOption,
    onSelectSort: (ClaimSortOption) -> Unit,
    onCommitQuery: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    val searchBarState = rememberSearchBarState()
    val scope = rememberCoroutineScope()

    val activeQuery = textFieldState.text.toString().trim()
    val filteredSuggestions = remember(recentSuggestions, activeQuery) {
        if (activeQuery.isEmpty()) {
            recentSuggestions
        } else {
            recentSuggestions.filter { suggestion ->
                suggestion.value.contains(activeQuery, ignoreCase = true) ||
                    suggestion.subtitle?.contains(activeQuery, ignoreCase = true) == true ||
                    suggestion.kind.label.contains(activeQuery, ignoreCase = true)
            }
        }
    }

    fun selectSuggestion(queryValue: String) {
        textFieldState.applyQuery(queryValue)
        onCommitQuery(queryValue)
        scope.launch {
            searchBarState.animateTo(SearchBarValue.Collapsed)
        }
    }

    Column(
        modifier = modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp, vertical = 8.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp)
    ) {
        SearchBar(
            state = searchBarState,
            inputField = {
                SearchBarDefaults.InputField(
                    textFieldState = textFieldState,
                    searchBarState = searchBarState,
                    modifier = Modifier.semantics {
                        contentDescription = "Search claims by CPT code, provider, or claim ID"
                    },
                    onSearch = { submitted ->
                        onCommitQuery(submitted)
                        scope.launch {
                            searchBarState.animateTo(SearchBarValue.Collapsed)
                        }
                    },
                    placeholder = {
                        Text("Search CPT code, provider, or carrier")
                    },
                    leadingIcon = {
                        Icon(
                            imageVector = Icons.Outlined.Search,
                            contentDescription = null
                        )
                    },
                    trailingIcon = {
                        if (textFieldState.text.isNotEmpty()) {
                            IconButton(
                                onClick = { textFieldState.clearText() },
                                modifier = Modifier.semantics {
                                    contentDescription = "Clear search query"
                                }
                            ) {
                                Icon(
                                    imageVector = Icons.Outlined.Clear,
                                    contentDescription = null
                                )
                            }
                        }
                    }
                )
            },
            content = {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(vertical = 8.dp),
                    verticalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(horizontal = 16.dp, vertical = 4.dp),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Row(
                            horizontalArrangement = Arrangement.spacedBy(6.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Icon(
                                imageVector = Icons.Outlined.History,
                                contentDescription = null,
                                modifier = Modifier.size(16.dp),
                                tint = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                            Text(
                                text = if (activeQuery.isEmpty()) {
                                    "Recent CPT Codes & Providers"
                                } else {
                                    "Matching Recent Codes & Providers"
                                },
                                style = MaterialTheme.typography.labelLarge,
                                fontWeight = FontWeight.SemiBold,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }

                    if (filteredSuggestions.isEmpty()) {
                        Text(
                            text = "No matching recent CPT codes or providers for \"$activeQuery\". Press search to filter all claims.",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(horizontal = 16.dp, vertical = 12.dp)
                        )
                    } else {
                        filteredSuggestions.forEachIndexed { index, suggestion ->
                            if (index > 0) {
                                HorizontalDivider(
                                    color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f),
                                    modifier = Modifier.padding(horizontal = 16.dp)
                                )
                            }

                            ListItem(
                                headlineContent = {
                                    Text(
                                        text = suggestion.value,
                                        fontWeight = FontWeight.Medium,
                                        maxLines = 1,
                                        overflow = TextOverflow.Ellipsis
                                    )
                                },
                                supportingContent = suggestion.subtitle?.let { sub ->
                                    {
                                        Text(
                                            text = "${suggestion.kind.label} • $sub",
                                            maxLines = 1,
                                            overflow = TextOverflow.Ellipsis
                                        )
                                    }
                                } ?: {
                                    Text(
                                        text = suggestion.kind.label,
                                        maxLines = 1,
                                        overflow = TextOverflow.Ellipsis
                                    )
                                },
                                leadingContent = {
                                    Icon(
                                        imageVector = when (suggestion.kind) {
                                            SearchSuggestionKind.CPT_CODE -> Icons.Outlined.MedicalInformation
                                            SearchSuggestionKind.PROVIDER -> Icons.Outlined.Business
                                        },
                                        contentDescription = null,
                                        tint = MaterialTheme.colorScheme.primary
                                    )
                                },
                                trailingContent = {
                                    IconButton(
                                        onClick = {
                                            textFieldState.applyQuery(suggestion.value)
                                        },
                                        modifier = Modifier.semantics {
                                            contentDescription = "Insert ${suggestion.value} into search field"
                                        }
                                    ) {
                                        Icon(
                                            imageVector = Icons.Outlined.NorthWest,
                                            contentDescription = null
                                        )
                                    }
                                },
                                colors = ListItemDefaults.colors(
                                    containerColor = Color.Transparent
                                ),
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clickable { selectSuggestion(suggestion.value) }
                                    .semantics {
                                        contentDescription = "Apply ${suggestion.kind.label.lowercase()} filter ${suggestion.value}"
                                    }
                            )
                        }
                    }
                }
            },
            modifier = Modifier.fillMaxWidth()
        )

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                text = "Sort by",
                style = MaterialTheme.typography.labelLarge,
                fontWeight = FontWeight.SemiBold,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(end = 12.dp)
            )

            SingleChoiceSegmentedButtonRow(
                modifier = Modifier.weight(1f)
            ) {
                ClaimSortOption.entries.forEachIndexed { index, option ->
                    val isSelected = option == selectedSort
                    SegmentedButton(
                        selected = isSelected,
                        onClick = { onSelectSort(option) },
                        shape = SegmentedButtonDefaults.itemShape(
                            index = index,
                            count = ClaimSortOption.entries.size
                        ),
                        label = {
                            Text(
                                text = option.label,
                                maxLines = 1
                            )
                        },
                        modifier = Modifier.semantics {
                            contentDescription = "Sort claims by ${option.label}"
                        }
                    )
                }
            }
        }
    }
}
