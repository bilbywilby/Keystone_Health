package com.keystone.health.ui.audit

// Requires: androidx.compose.material3 (1.5.0+), material-icons-extended.

import android.os.Build
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.DarkMode
import androidx.compose.material.icons.outlined.LightMode
import androidx.compose.material.icons.outlined.Palette
import androidx.compose.material.icons.outlined.RestartAlt
import androidx.compose.material3.AssistChip
import androidx.compose.material3.AssistChipDefaults
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

@Composable
fun RateExplorerPlaceholder(
    ratingAreas: List<String>,
    rateFilings: List<PaRateFiling> = PaRateFilings.samples,
    modifier: Modifier = Modifier
) {
    val visibleFilings = remember(rateFilings, ratingAreas) {
        PaRateFilings.forRatingAreas(rateFilings, ratingAreas)
    }
    Column(
        modifier = modifier
            .padding(16.dp)
            .verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        ElevatedCard(modifier = Modifier.fillMaxWidth()) {
            Column(
                modifier = Modifier.padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                Text(
                    text = "Pennsylvania Rating Area Rate Filings",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold
                )
                Text(
                    text = "Coverage areas indexed: ${ratingAreas.joinToString(", ")}.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = "${visibleFilings.size} placeholder filing(s) · average approved increase " +
                        "${PaRateFilings.averageApprovedPct(visibleFilings).toPlainString()}%",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }
        visibleFilings.forEach { filing ->
            RateFilingCard(filing)
        }
    }
}

@Composable
private fun RateFilingCard(filing: PaRateFiling) {
    ElevatedCard(modifier = Modifier.fillMaxWidth()) {
        Column(
            modifier = Modifier.padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            Row(modifier = Modifier.fillMaxWidth()) {
                Text(
                    text = filing.carrierName,
                    modifier = Modifier.weight(1f),
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold
                )
                Text(
                    text = filing.ratingArea,
                    style = MaterialTheme.typography.labelMedium,
                    fontFamily = androidx.compose.ui.text.font.FontFamily.Monospace
                )
            }
            Text(
                text = "${filing.metalTier.label} · plan year ${filing.planYear}",
                style = MaterialTheme.typography.bodySmall
            )
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Text(
                    text = "Requested ${filing.requestedIncreasePct.toPlainString()}%",
                    style = MaterialTheme.typography.bodySmall
                )
                Text(
                    text = "Approved ${filing.approvedIncreasePct.toPlainString()}%",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.primary
                )
            }
            Text(
                text = "Effective ${filing.effectiveDateIso} · ${filing.sourceLabel}",
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Text(
                text = "Last updated ${filing.lastUpdatedIso}",
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun AuditIntegrityPlaceholder(
    summary: AuditIntegritySummary,
    themePreferences: ThemePreferencesState,
    onResetThemePreferences: () -> Unit = {},
    modifier: Modifier = Modifier
) {
    val dynamicColorActive = themePreferences.dynamicColor && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S
    val dynamicColorStatusText = when {
        !themePreferences.dynamicColor -> "Disabled"
        Build.VERSION.SDK_INT < Build.VERSION_CODES.S -> "Requested (Android 12+ required)"
        else -> "Enabled"
    }
    val hasNonDefaultTheme = themePreferences.themeMode != ThemeModeOption.SYSTEM || !themePreferences.dynamicColor

    Column(
        modifier = modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        ElevatedCard(modifier = Modifier.fillMaxWidth()) {
            Column(
                modifier = Modifier.padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Text(
                    text = "Local Ledger & Manifest Verification",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold
                )
                Text(
                    text = "Manifest Status: ${if (summary.manifestVerified) "Verified" else "Attention Needed"}",
                    style = MaterialTheme.typography.bodyMedium,
                    color = if (summary.manifestVerified) {
                        MaterialTheme.colorScheme.primary
                    } else {
                        MaterialTheme.colorScheme.error
                    }
                )
                Text(
                    text = "Ruleset: ${summary.offlineRulesetVersion} • Claims in Ledger: ${summary.localClaimCount}",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = "Last Check: ${summary.lastVerifiedTimestamp}",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )

                HorizontalDivider(
                    color = MaterialTheme.colorScheme.outlineVariant,
                    modifier = Modifier.padding(vertical = 4.dp)
                )

                Text(
                    text = "Active Theme Configuration",
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold
                )

                Text(
                    text = "Theme Mode: ${themePreferences.themeMode.label} • Dynamic Color: $dynamicColorStatusText",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )

                FlowRow(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    AssistChip(
                        onClick = {},
                        enabled = false,
                        label = {
                            Text(
                                text = "Mode: ${themePreferences.themeMode.name}",
                                style = MaterialTheme.typography.labelMedium
                            )
                        },
                        leadingIcon = {
                            Icon(
                                imageVector = when (themePreferences.themeMode) {
                                    ThemeModeOption.SYSTEM -> Icons.Outlined.Palette
                                    ThemeModeOption.LIGHT -> Icons.Outlined.LightMode
                                    ThemeModeOption.DARK -> Icons.Outlined.DarkMode
                                },
                                contentDescription = null,
                                modifier = Modifier.size(AssistChipDefaults.IconSize)
                            )
                        },
                        modifier = Modifier.semantics {
                            contentDescription = "Active theme mode ${themePreferences.themeMode.label}"
                        }
                    )

                    AssistChip(
                        onClick = {},
                        enabled = false,
                        label = {
                            Text(
                                text = "Dynamic Color: ${if (themePreferences.dynamicColor) "ON" else "OFF"}",
                                style = MaterialTheme.typography.labelMedium
                            )
                        },
                        leadingIcon = {
                            Icon(
                                imageVector = Icons.Outlined.Palette,
                                contentDescription = null,
                                modifier = Modifier.size(AssistChipDefaults.IconSize)
                            )
                        },
                        modifier = Modifier.semantics {
                            contentDescription = "Dynamic color setting is $dynamicColorStatusText, currently ${if (dynamicColorActive) "active" else "inactive"}"
                        }
                    )
                }

                OutlinedButton(
                    onClick = onResetThemePreferences,
                    enabled = hasNonDefaultTheme,
                    modifier = Modifier
                        .padding(top = 4.dp)
                        .semantics {
                            contentDescription = "Reset theme mode to Follow System and enable Dynamic Color"
                        }
                ) {
                    Icon(
                        imageVector = Icons.Outlined.RestartAlt,
                        contentDescription = null,
                        modifier = Modifier.size(18.dp)
                    )
                    Spacer(modifier = Modifier.width(6.dp))
                    Text("Reset Theme Defaults")
                }
            }
        }
    }
}
