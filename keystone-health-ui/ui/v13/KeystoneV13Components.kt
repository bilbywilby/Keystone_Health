package com.keystone.health.ui.v13

// Shared small components for the v1.3 views: status, urgency and variance
// chips always pair color with text and an icon, never color alone.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.Event
import androidx.compose.material.icons.outlined.Gavel
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material.icons.outlined.Schedule
import androidx.compose.material.icons.outlined.Warning
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

val LocalV13HighContrast = compositionLocalOf { false }
val LocalV13ReducedMotion = compositionLocalOf { false }

/** Resolves a semantic role to the active Material 3 color scheme. */
@Composable
fun V13ContainerRole.resolveColor(): Color = when (this) {
    V13ContainerRole.PRIMARY -> MaterialTheme.colorScheme.primary
    V13ContainerRole.ON_PRIMARY -> MaterialTheme.colorScheme.onPrimary
    V13ContainerRole.PRIMARY_CONTAINER -> MaterialTheme.colorScheme.primaryContainer
    V13ContainerRole.ON_PRIMARY_CONTAINER -> MaterialTheme.colorScheme.onPrimaryContainer
    V13ContainerRole.SECONDARY -> MaterialTheme.colorScheme.secondary
    V13ContainerRole.ON_SECONDARY -> MaterialTheme.colorScheme.onSecondary
    V13ContainerRole.SECONDARY_CONTAINER -> MaterialTheme.colorScheme.secondaryContainer
    V13ContainerRole.ON_SECONDARY_CONTAINER -> MaterialTheme.colorScheme.onSecondaryContainer
    V13ContainerRole.TERTIARY -> MaterialTheme.colorScheme.tertiary
    V13ContainerRole.ON_TERTIARY -> MaterialTheme.colorScheme.onTertiary
    V13ContainerRole.TERTIARY_CONTAINER -> MaterialTheme.colorScheme.tertiaryContainer
    V13ContainerRole.ON_TERTIARY_CONTAINER -> MaterialTheme.colorScheme.onTertiaryContainer
    V13ContainerRole.ERROR -> MaterialTheme.colorScheme.error
    V13ContainerRole.ON_ERROR -> MaterialTheme.colorScheme.onError
    V13ContainerRole.ERROR_CONTAINER -> MaterialTheme.colorScheme.errorContainer
    V13ContainerRole.ON_ERROR_CONTAINER -> MaterialTheme.colorScheme.onErrorContainer
    V13ContainerRole.SURFACE_HIGHEST -> MaterialTheme.colorScheme.surfaceContainerHighest
    V13ContainerRole.ON_SURFACE -> MaterialTheme.colorScheme.onSurface
    V13ContainerRole.ON_SURFACE_VARIANT -> MaterialTheme.colorScheme.onSurfaceVariant
}

@Composable
fun V13StatusBadge(
    status: OverturnStatus,
    language: V13Language = V13Language.EN,
    modifier: Modifier = Modifier
) {
    val plan = v13ContainerPlan(statusContainer(status), LocalV13HighContrast.current)
    Surface(
        modifier = modifier.semantics {
            contentDescription = "Status: ${status.label(language)}"
        },
        shape = MaterialTheme.shapes.small,
        color = plan.container.resolveColor(),
        contentColor = plan.content.resolveColor()
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Icon(
                imageVector = when (status) {
                    OverturnStatus.OVERTURN_ELIGIBLE -> Icons.Outlined.Gavel
                    OverturnStatus.DEADLINE_SOON -> Icons.Outlined.Warning
                    OverturnStatus.PENDING_DOCS -> Icons.Outlined.Schedule
                    OverturnStatus.UNDER_REVIEW -> Icons.Outlined.Info
                    OverturnStatus.UPHELD -> Icons.Outlined.CheckCircle
                },
                contentDescription = null,
                modifier = Modifier.size(16.dp)
            )
            Text(
                text = status.label(language),
                style = MaterialTheme.typography.labelMedium
            )
        }
    }
}

@Composable
fun V13UrgencyBadge(
    urgency: Urgency,
    language: V13Language = V13Language.EN,
    modifier: Modifier = Modifier
) {
    val plan = v13ContainerPlan(urgencyContainer(urgency), LocalV13HighContrast.current)
    Surface(
        modifier = modifier.semantics {
            contentDescription = "Urgency: ${urgency.label(language)}"
        },
        shape = MaterialTheme.shapes.small,
        color = plan.container.resolveColor(),
        contentColor = plan.content.resolveColor()
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Icon(
                imageVector = when (urgency) {
                    Urgency.OVERDUE -> Icons.Outlined.Warning
                    Urgency.DUE_SOON -> Icons.Outlined.Schedule
                    Urgency.UPCOMING -> Icons.Outlined.Event
                    Urgency.LATER -> Icons.Outlined.CheckCircle
                },
                contentDescription = null,
                modifier = Modifier.size(14.dp)
            )
            Text(
                text = urgency.label(language),
                style = MaterialTheme.typography.labelSmall
            )
        }
    }
}

@Composable
fun V13VarianceChip(cents: Long, modifier: Modifier = Modifier) {
    val plan = v13ContainerPlan(varianceContainer(cents), LocalV13HighContrast.current)
    Surface(
        modifier = modifier.semantics {
            contentDescription = "Difference from benchmark: ${formatVarianceCents(cents)}"
        },
        shape = MaterialTheme.shapes.small,
        color = plan.container.resolveColor(),
        contentColor = plan.content.resolveColor()
    ) {
        Text(
            text = formatVarianceCents(cents),
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
            fontFamily = FontFamily.Monospace,
            fontWeight = FontWeight.SemiBold,
            style = MaterialTheme.typography.labelMedium
        )
    }
}

@Composable
fun V13SectionTitle(text: String, modifier: Modifier = Modifier) {
    Text(
        text = text,
        modifier = modifier,
        style = MaterialTheme.typography.titleSmall,
        fontWeight = FontWeight.SemiBold
    )
}

@Composable
fun V13MoneyRow(
    label: String,
    cents: Long,
    modifier: Modifier = Modifier,
    icon: ImageVector? = null
) {
    Row(
        modifier = modifier,
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        if (icon != null) {
            Icon(icon, contentDescription = null, modifier = Modifier.size(16.dp))
        }
        Text(
            text = label,
            modifier = Modifier.weight(1f),
            style = MaterialTheme.typography.bodyMedium
        )
        Text(
            text = formatUsdCents(cents),
            fontFamily = FontFamily.Monospace,
            style = MaterialTheme.typography.bodyMedium
        )
    }
}

@Composable
fun V13Disclaimer(language: V13Language = V13Language.EN, modifier: Modifier = Modifier) {
    Text(
        text = localized(
            "Informational only. This is not legal advice. Verify dates, amounts and eligibility before sending any dispute.",
            "Solo informativo. Esto no es asesoría legal. Verifica fechas, montos y elegibilidad antes de enviar cualquier disputa.",
            language
        ),
        modifier = modifier,
        style = MaterialTheme.typography.bodySmall,
        color = MaterialTheme.colorScheme.onSurfaceVariant
    )
}
