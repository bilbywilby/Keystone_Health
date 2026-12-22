package com.keystone.health.ui.v13

// Add-on #8 UI: Privacy Shield. Switch rows for FLAG_SECURE and Recents
// masking, a 60-second clipboard guard for copied PHI, and a masked local
// HMAC salt field. Local-only: no telemetry leaves the device.

import android.app.Activity
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.ContextWrapper
import android.os.Build
import android.view.WindowManager
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.text.input.TextFieldLineLimits
import androidx.compose.foundation.text.input.TextObfuscationMode
import androidx.compose.foundation.text.input.rememberTextFieldState
import androidx.compose.foundation.text.input.setTextAndPlaceCursorAtEnd
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedSecureTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

tailrec fun Context.findActivity(): Activity? = when (this) {
    is Activity -> this
    is ContextWrapper -> baseContext.findActivity()
    else -> null
}

fun Activity.applyFlagSecure(enabled: Boolean) {
    if (enabled) {
        window.setFlags(
            WindowManager.LayoutParams.FLAG_SECURE,
            WindowManager.LayoutParams.FLAG_SECURE
        )
    } else {
        window.clearFlags(WindowManager.LayoutParams.FLAG_SECURE)
    }
}

/**
 * Copies sensitive values and wipes them after [clearDelayMs]. The timer only
 * runs while the process lives; a guaranteed post-kill wipe would need a
 * one-shot WorkManager task.
 */
class EphemeralClipboardGuard(
    context: Context,
    private val scope: CoroutineScope,
    private val clearDelayMs: Long = 60_000L
) {
    private val clipboard =
        context.applicationContext.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
    private var clearJob: Job? = null

    fun copySensitive(
        label: String,
        value: String,
        autoClearEnabled: Boolean,
        onScheduledChanged: (Boolean) -> Unit = {}
    ) {
        clipboard.setPrimaryClip(ClipData.newPlainText(label, value))
        clearJob?.cancel()

        if (!autoClearEnabled) {
            onScheduledChanged(false)
            return
        }

        onScheduledChanged(true)
        clearJob = scope.launch {
            delay(clearDelayMs)
            clearNow()
            onScheduledChanged(false)
        }
    }

    fun clearNow() {
        clearJob?.cancel()
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
            clipboard.clearPrimaryClip()
        } else {
            clipboard.setPrimaryClip(ClipData.newPlainText("", ""))
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PrivacyShieldView(
    state: PrivacyShieldUiState,
    language: V13Language = V13Language.EN,
    onStateChange: (PrivacyShieldUiState) -> Unit = {},
    onSaveHmacSalt: (String) -> Unit = {},
    modifier: Modifier = Modifier
) {
    val context = LocalContext.current
    val activity = remember(context) { context.findActivity() }
    val scope = rememberCoroutineScope()
    val clipboardGuard = remember(context, scope) { EphemeralClipboardGuard(context, scope) }

    val saltState = rememberTextFieldState()
    var revealSalt by remember { mutableStateOf(false) }
    var clipboardScheduled by remember { mutableStateOf(false) }

    // Applies FLAG_SECURE to the host window immediately, without recreation.
    DisposableEffect(activity, state.blockScreenshotsAndRecents) {
        activity?.applyFlagSecure(state.blockScreenshotsAndRecents)
        onDispose { }
    }

    Column(
        modifier = modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Surface(
            color = MaterialTheme.colorScheme.secondaryContainer,
            shape = MaterialTheme.shapes.medium,
            modifier = Modifier.fillMaxWidth()
        ) {
            Text(
                text = localized(
                    "Local-only protection for shared phones. No telemetry leaves this device.",
                    "Protección local para teléfonos compartidos. Ninguna telemetría sale de este dispositivo.",
                    language
                ),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSecondaryContainer,
                modifier = Modifier.padding(12.dp)
            )
        }

        Card(
            colors = CardDefaults.cardColors(
                containerColor = MaterialTheme.colorScheme.surfaceContainerLow
            )
        ) {
            Column(modifier = Modifier.padding(horizontal = 16.dp, vertical = 8.dp)) {
                PrivacySwitchRow(
                    title = localized("Block screenshots & screen recording", "Bloquear capturas y grabación de pantalla", language),
                    subtitle = localized("Sets Window FLAG_SECURE across the app", "Activa FLAG_SECURE en la ventana de la app", language),
                    checked = state.blockScreenshotsAndRecents,
                    onCheckedChange = { enabled ->
                        activity?.applyFlagSecure(enabled)
                        onStateChange(state.copy(blockScreenshotsAndRecents = enabled))
                    }
                )
                HorizontalDivider()
                PrivacySwitchRow(
                    title = localized("Hide dollar amounts in Recents", "Ocultar montos en Recientes", language),
                    subtitle = localized("Masks balances when the app is backgrounded", "Enmascara saldos al pasar la app a segundo plano", language),
                    checked = state.hideAmountsInRecents,
                    onCheckedChange = { enabled ->
                        onStateChange(state.copy(hideAmountsInRecents = enabled))
                    }
                )
                HorizontalDivider()
                PrivacySwitchRow(
                    title = localized("Auto-clear copied PHI after 60s", "Borrar PHI copiada tras 60 s", language),
                    subtitle = if (clipboardScheduled) {
                        localized("Clear timer active", "Temporizador activo", language)
                    } else {
                        localized("Wipes sensitive values copied from bills or letters", "Borra valores sensibles copiados de facturas o cartas", language)
                    },
                    checked = state.autoClearClipboard60s,
                    onCheckedChange = { enabled ->
                        onStateChange(state.copy(autoClearClipboard60s = enabled))
                    }
                )
            }
        }

        OutlinedButton(
            onClick = {
                clipboardGuard.clearNow()
                clipboardScheduled = false
            },
            modifier = Modifier.fillMaxWidth()
        ) {
            Text(localized("Clear clipboard now", "Borrar portapapeles ahora", language))
        }

        Card(
            colors = CardDefaults.cardColors(
                containerColor = MaterialTheme.colorScheme.surfaceContainerLow
            )
        ) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                Text(
                    text = localized("Local HMAC salt", "Sal HMAC local", language),
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold
                )
                Text(
                    text = if (state.hmacSaltConfigured) {
                        localized(
                            "Configured (${state.hmacSaltPreview}). Used locally to pseudonymize exported claim identifiers.",
                            "Configurada (${state.hmacSaltPreview}). Se usa localmente para seudonimizar identificadores exportados.",
                            language
                        )
                    } else {
                        localized(
                            "Not configured yet. Set a local salt before exporting de-identified packets.",
                            "Aún no configurada. Define una sal local antes de exportar paquetes seudonimizados.",
                            language
                        )
                    },
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )

                OutlinedSecureTextField(
                    state = saltState,
                    label = { Text(localized("New HMAC salt", "Nueva sal HMAC", language)) },
                    textObfuscationMode = if (revealSalt) {
                        TextObfuscationMode.Visible
                    } else {
                        TextObfuscationMode.Hidden
                    },
                    trailingIcon = {
                        TextButton(onClick = { revealSalt = !revealSalt }) {
                            Text(
                                if (revealSalt) {
                                    localized("Hide", "Ocultar", language)
                                } else {
                                    localized("Show", "Mostrar", language)
                                }
                            )
                        }
                    },
                    supportingText = {
                        Text(
                            localized(
                                "At least $MIN_HMAC_SALT_CHARS characters. It is never shown again in full.",
                                "Al menos $MIN_HMAC_SALT_CHARS caracteres. Nunca se vuelve a mostrar completa.",
                                language
                            )
                        )
                    },
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
                    lineLimits = TextFieldLineLimits.SingleLine,
                    modifier = Modifier.fillMaxWidth()
                )

                val acceptable = isAcceptableHmacSalt(saltState.text.toString())
                Button(
                    onClick = {
                        onSaveHmacSalt(saltState.text.toString())
                        saltState.setTextAndPlaceCursorAtEnd("")
                        revealSalt = false
                    },
                    enabled = acceptable,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(localized("Update local salt", "Actualizar sal local", language))
                }
            }
        }

        V13Disclaimer(language)
        Spacer(Modifier.height(12.dp))
    }
}

@Composable
private fun PrivacySwitchRow(
    title: String,
    subtitle: String,
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 10.dp),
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
        Switch(
            checked = checked,
            onCheckedChange = onCheckedChange
        )
    }
}
