package com.keystone.health.ui.audit

// Requires: androidx.compose.material3 (1.5.0+), androidx.compose.material3:material3-adaptive,
// androidx.window:window-core, material-icons-extended.

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Analytics
import androidx.compose.material.icons.outlined.Check
import androidx.compose.material.icons.outlined.DarkMode
import androidx.compose.material.icons.outlined.FactCheck
import androidx.compose.material.icons.outlined.LightMode
import androidx.compose.material.icons.outlined.Palette
import androidx.compose.material.icons.outlined.ReceiptLong
import androidx.compose.material.icons.rounded.Analytics
import androidx.compose.material.icons.rounded.FactCheck
import androidx.compose.material.icons.rounded.ReceiptLong
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LargeTopAppBar
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationRail
import androidx.compose.material3.NavigationRailItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.material3.adaptive.currentWindowAdaptiveInfo
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.input.nestedscroll.nestedScroll
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.window.core.layout.WindowWidthSizeClass

enum class AuditDestination(
    val title: String,
    val label: String,
    val selectedIcon: ImageVector,
    val unselectedIcon: ImageVector
) {
    RATE_EXPLORER(
        title = "PA Rate Explorer",
        label = "Rates",
        selectedIcon = Icons.Rounded.Analytics,
        unselectedIcon = Icons.Outlined.Analytics
    ),
    CLAIM_LEDGER(
        title = "Claim Ledger",
        label = "Claims",
        selectedIcon = Icons.Rounded.ReceiptLong,
        unselectedIcon = Icons.Outlined.ReceiptLong
    ),
    AUDIT_INTEGRITY(
        title = "Audit Integrity",
        label = "Integrity",
        selectedIcon = Icons.Rounded.FactCheck,
        unselectedIcon = Icons.Outlined.FactCheck
    )
}

@Immutable
data class AuditIntegritySummary(
    val manifestVerified: Boolean = true,
    val offlineRulesetVersion: String = "PA-PY2027-v2.1",
    val localClaimCount: Int = 0,
    val lastVerifiedTimestamp: String = "Not yet verified"
)

enum class ThemeModeOption(val label: String) {
    SYSTEM("Follow System"),
    LIGHT("Light Theme"),
    DARK("Dark Theme")
}

@Immutable
data class ThemePreferencesState(
    val themeMode: ThemeModeOption = ThemeModeOption.SYSTEM,
    val dynamicColor: Boolean = true
)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun KeystoneAdaptiveAuditScaffold(
    claims: List<ClaimAuditRecord>,
    integritySummary: AuditIntegritySummary,
    themePreferences: ThemePreferencesState,
    onSelectThemeMode: (ThemeModeOption) -> Unit,
    onToggleDynamicColor: (Boolean) -> Unit,
    onResetThemePreferences: () -> Unit = {
        onSelectThemeMode(ThemeModeOption.SYSTEM)
        onToggleDynamicColor(true)
    },
    onOpenStatute: (String) -> Unit,
    onStartAppealPacket: (ClaimAuditRecord) -> Unit,
    modifier: Modifier = Modifier,
    rateExplorerContent: @Composable (Modifier) -> Unit = { mod ->
        RateExplorerPlaceholder(
            ratingAreas = PennsylvaniaRatingAreas,
            modifier = mod
        )
    },
    auditIntegrityContent: @Composable (Modifier) -> Unit = { mod ->
        AuditIntegrityPlaceholder(
            summary = integritySummary,
            themePreferences = themePreferences,
            onResetThemePreferences = onResetThemePreferences,
            modifier = mod
        )
    }
) {
    var currentDestination by rememberSaveable {
        mutableStateOf(AuditDestination.CLAIM_LEDGER)
    }
    var menuExpanded by rememberSaveable { mutableStateOf(false) }

    val windowAdaptiveInfo = currentWindowAdaptiveInfo()
    val useNavigationRail = windowAdaptiveInfo.windowSizeClass.windowWidthSizeClass !=
        WindowWidthSizeClass.COMPACT

    val scrollBehavior = TopAppBarDefaults.exitUntilCollapsedScrollBehavior()

    Row(
        modifier = modifier
            .fillMaxSize()
            .windowInsetsPadding(WindowInsets.safeDrawing)
    ) {
        if (useNavigationRail) {
            NavigationRail(
                modifier = Modifier.fillMaxHeight(),
                containerColor = MaterialTheme.colorScheme.surfaceContainerLow
            ) {
                AuditDestination.entries.forEach { destination ->
                    val selected = destination == currentDestination
                    NavigationRailItem(
                        selected = selected,
                        onClick = { currentDestination = destination },
                        icon = {
                            Icon(
                                imageVector = if (selected) {
                                    destination.selectedIcon
                                } else {
                                    destination.unselectedIcon
                                },
                                contentDescription = null
                            )
                        },
                        label = {
                            Text(
                                text = destination.label,
                                maxLines = 1
                            )
                        },
                        modifier = Modifier.semantics {
                            contentDescription = "Navigate to ${destination.title}"
                        }
                    )
                }
            }
        }

        Scaffold(
            modifier = Modifier
                .weight(1f)
                .nestedScroll(scrollBehavior.nestedScrollConnection),
            topBar = {
                LargeTopAppBar(
                    title = {
                        Text(
                            text = currentDestination.title,
                            fontWeight = FontWeight.SemiBold
                        )
                    },
                    actions = {
                        Box {
                            IconButton(
                                onClick = { menuExpanded = true },
                                modifier = Modifier.semantics {
                                    contentDescription = "Theme and dynamic color options"
                                }
                            ) {
                                Icon(
                                    imageVector = Icons.Outlined.Palette,
                                    contentDescription = null
                                )
                            }

                            DropdownMenu(
                                expanded = menuExpanded,
                                onDismissRequest = { menuExpanded = false }
                            ) {
                                ThemeModeOption.entries.forEach { mode ->
                                    val selected = mode == themePreferences.themeMode
                                    DropdownMenuItem(
                                        text = { Text(mode.label) },
                                        leadingIcon = {
                                            Icon(
                                                imageVector = when (mode) {
                                                    ThemeModeOption.SYSTEM -> Icons.Outlined.Palette
                                                    ThemeModeOption.LIGHT -> Icons.Outlined.LightMode
                                                    ThemeModeOption.DARK -> Icons.Outlined.DarkMode
                                                },
                                                contentDescription = null
                                            )
                                        },
                                        trailingIcon = {
                                            if (selected) {
                                                Icon(
                                                    imageVector = Icons.Outlined.Check,
                                                    contentDescription = null
                                                )
                                            }
                                        },
                                        onClick = {
                                            onSelectThemeMode(mode)
                                            menuExpanded = false
                                        }
                                    )
                                }

                                HorizontalDivider(
                                    modifier = Modifier.padding(vertical = 4.dp)
                                )

                                DropdownMenuItem(
                                    text = { Text("Dynamic Color") },
                                    leadingIcon = {
                                        Icon(
                                            imageVector = Icons.Outlined.Palette,
                                            contentDescription = null
                                        )
                                    },
                                    trailingIcon = {
                                        if (themePreferences.dynamicColor) {
                                            Icon(
                                                imageVector = Icons.Outlined.Check,
                                                contentDescription = null
                                            )
                                        }
                                    },
                                    onClick = {
                                        onToggleDynamicColor(!themePreferences.dynamicColor)
                                        menuExpanded = false
                                    }
                                )
                            }
                        }
                    },
                    scrollBehavior = scrollBehavior
                )
            },
            bottomBar = {
                if (!useNavigationRail) {
                    NavigationBar(
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        AuditDestination.entries.forEach { destination ->
                            val selected = destination == currentDestination
                            NavigationBarItem(
                                selected = selected,
                                onClick = { currentDestination = destination },
                                icon = {
                                    Icon(
                                        imageVector = if (selected) {
                                            destination.selectedIcon
                                        } else {
                                            destination.unselectedIcon
                                        },
                                        contentDescription = null
                                    )
                                },
                                label = {
                                    Text(
                                        text = destination.label,
                                        maxLines = 1
                                    )
                                },
                                modifier = Modifier.semantics {
                                    contentDescription = "Navigate to ${destination.title}"
                                }
                            )
                        }
                    }
                }
            }
        ) { innerPadding ->
            Box(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(innerPadding)
            ) {
                when (currentDestination) {
                    AuditDestination.RATE_EXPLORER -> {
                        rateExplorerContent(Modifier.fillMaxSize())
                    }
                    AuditDestination.CLAIM_LEDGER -> {
                        FilteredClaimAuditScreen(
                            claims = claims,
                            onOpenStatute = onOpenStatute,
                            onStartAppealPacket = onStartAppealPacket,
                            modifier = Modifier.fillMaxSize()
                        )
                    }
                    AuditDestination.AUDIT_INTEGRITY -> {
                        auditIntegrityContent(Modifier.fillMaxSize())
                    }
                }
            }
        }
    }
}
