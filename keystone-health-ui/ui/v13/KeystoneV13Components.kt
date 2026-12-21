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
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

@Composable
fun V13StatusBadge(
    status: OverturnStatus,
    language: V13Language = V13Language.EN,
    modifier: Modifier = Modifier
) {
    val scheme = MaterialTheme.colorScheme
    val container: Color
    val content: Color
    when (status) {
        OverturnStatus.OVERTURN_ELIGIBLE -> {
            container = scheme.secondaryContainer; content = scheme.onSecondaryContainer
        }
        OverturnStatus.DEADLINE_SOON -> {
            container = scheme.errorContainer; content = scheme.onErrorContainer
        }
        OverturnStatus.PENDING_DOCS -> {
            container = scheme.tertiaryContainer; content = scheme.onTertiaryContainer
        }
        OverturnStatus.UNDER_REVIEW -> {
            container = scheme.surfaceContainerHighest; content = scheme.onSurface
        }
        OverturnStatus.UPHELD -> {
            container = scheme.surfaceContainerHighest; content = scheme.onSurfaceVariant
        }
    }
    Surface(
        modifier = modifier.semantics {
            contentDescription = "Status: ${status.label(language)}"
        },
        shape = MaterialTheme.shapes.small,
        color = container,
        contentColor = content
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
    val scheme = MaterialTheme.colorScheme
    val container: Color
    val content: Color
    when (urgency) {
        Urgency.OVERDUE -> {
            container = scheme.errorContainer; content = scheme.onErrorContainer
        }
        Urgency.DUE_SOON -> {
            container = scheme.tertiaryContainer; content = scheme.onTertiaryContainer
        }
        Urgency.UPCOMING -> {
            container = scheme.secondaryContainer; content = scheme.onSecondaryContainer
        }
        Urgency.LATER -> {
            container = scheme.surfaceContainerHighest; content = scheme.onSurface
        }
    }
    Surface(
        modifier = modifier.semantics {
            contentDescription = "Urgency: ${urgency.label(language)}"
        },
        shape = MaterialTheme.shapes.small,
        color = container,
        contentColor = content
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
    val scheme = MaterialTheme.colorScheme
    val over = cents > 0
    Surface(
        modifier = modifier.semantics {
            contentDescription = "Difference from benchmark: ${formatVarianceCents(cents)}"
        },
        shape = MaterialTheme.shapes.small,
        color = if (over) scheme.errorContainer else scheme.secondaryContainer,
        contentColor = if (over) scheme.onErrorContainer else scheme.onSecondaryContainer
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
