package com.keystone.health.ui.v13

// Add-on #10: GitHub release & data-pack integrity verifier. Shows the active
// rule-pack provenance (version, tag, commit, signature state, manifest digest)
// and lets the user paste a SHA-256 digest to verify it. Pure checks live in
// V13AddOnModels.kt.

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.input.TextFieldLineLimits
import androidx.compose.foundation.text.input.rememberTextFieldState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.Shield
import androidx.compose.material.icons.outlined.Warning
import androidx.compose.material3.Button
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ReleaseIntegrityVerifier(
    packs: List<ReleasePackInfo> = KeystoneV13Samples.releasePacks,
    language: V13Language = V13Language.EN,
    modifier: Modifier = Modifier
) {
    var selectedIndex by rememberSaveable { mutableIntStateOf(0) }
    var showIntegritySheet by rememberSaveable { mutableStateOf(false) }
    val selected = packs.getOrNull(selectedIndex)
    val digestState = rememberTextFieldState()
    var check by remember { mutableStateOf<DigestCheck?>(null) }

    Column(
        modifier = modifier
            .fillMaxWidth()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        ElevatedCard(Modifier.fillMaxWidth()) {
            Column(
                modifier = Modifier.padding(14.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                Row(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Icon(Icons.Outlined.Shield, contentDescription = null)
                    V13SectionTitle(
                        localized(
                            "Release & data-pack integrity",
                            "Integridad de versión y paquete de datos",
                            language
                        )
                    )
                }
                Text(
                    text = localized(
                        "Inspect the active rule pack and verify its manifest digest before trusting an audit calculation.",
                        "Inspecciona el paquete de reglas activo y verifica su digest del manifiesto antes de confiar en un cálculo de auditoría.",
                        language
                    ),
                    style = MaterialTheme.typography.bodySmall
                )
            }
        }

        SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth()) {
            packs.forEachIndexed { index, _ ->
                SegmentedButton(
                    selected = index == selectedIndex,
                    onClick = {
                        selectedIndex = index
                        check = null
                    },
                    shape = SegmentedButtonDefaults.itemShape(index, packs.size)
                ) {
                    Text(
                        if (index == 0) {
                            localized("Local pack", "Paquete local", language)
                        } else {
                            localized("GitHub release", "Versión de GitHub", language)
                        }
                    )
                }
            }
        }

        selected?.let { pack ->
            ElevatedCard(
                Modifier
                    .fillMaxWidth()
                    .testTag("v13-release-pack")
            ) {
                Column(
                    modifier = Modifier.padding(14.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(
                            imageVector = if (pack.signatureState == SignatureState.VERIFIED) {
                                Icons.Outlined.CheckCircle
                            } else {
                                Icons.Outlined.Warning
                            },
                            contentDescription = null,
                            modifier = Modifier.size(18.dp)
                        )
                        Spacer(Modifier.width(8.dp))
                        Text(
                            text = "${pack.rulePackVersion} · ${pack.releaseTag}",
                            style = MaterialTheme.typography.titleSmall,
                            fontWeight = FontWeight.SemiBold,
                            modifier = Modifier.weight(1f)
                        )
                    }
                    ReleaseLine(localized("Commit", "Commit", language), pack.commitSha)
                    ReleaseLine(
                        localized("Signature", "Firma", language),
                        pack.signatureState.label(language)
                    )
                    ReleaseLine(localized("Source", "Origen", language), pack.sourceLabel)
                    Text("MANIFEST.sha256", style = MaterialTheme.typography.labelSmall)
                    Text(
                        text = pack.manifestDigestHex,
                        style = MaterialTheme.typography.bodySmall,
                        fontFamily = FontFamily.Monospace
                    )
                }
            }
        }

        OutlinedTextField(
            state = digestState,
            label = { Text(localized("Paste SHA-256 digest", "Pega el digest SHA-256", language)) },
            lineLimits = TextFieldLineLimits.SingleLine,
            modifier = Modifier
                .fillMaxWidth()
                .testTag("v13-release-digest")
        )

        Button(
            onClick = {
                check = selected?.let {
                    verifyManifestDigest(digestState.text.toString(), it.manifestDigestHex)
                }
            },
            enabled = selected != null,
            modifier = Modifier.fillMaxWidth()
        ) {
            Text(localized("Verify digest", "Verificar digest", language))
        }

        check?.let { result ->
            val ok = result.matches
            Surface(
                modifier = Modifier.fillMaxWidth(),
                shape = MaterialTheme.shapes.medium,
                color = if (ok) {
                    MaterialTheme.colorScheme.primaryContainer
                } else {
                    MaterialTheme.colorScheme.errorContainer
                },
                contentColor = if (ok) {
                    MaterialTheme.colorScheme.onPrimaryContainer
                } else {
                    MaterialTheme.colorScheme.onErrorContainer
                }
            ) {
                Row(
                    modifier = Modifier.padding(12.dp),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Icon(
                        imageVector = if (ok) Icons.Outlined.CheckCircle else Icons.Outlined.Warning,
                        contentDescription = null,
                        modifier = Modifier.size(18.dp)
                    )
                    Text(
                        text = when {
                            !result.validFormat -> localized(
                                "Enter a 64-character hex digest.",
                                "Ingresa un digest hexadecimal de 64 caracteres.",
                                language
                            )
                            ok -> localized(
                                "Digest matches the selected pack.",
                                "El digest coincide con el paquete seleccionado.",
                                language
                            )
                            else -> localized(
                                "Digest does NOT match the selected pack.",
                                "El digest NO coincide con el paquete seleccionado.",
                                language
                            )
                        },
                        style = MaterialTheme.typography.bodySmall
                    )
                }
            }
        }

        V13Disclaimer(language)

        OutlinedButton(
            onClick = { showIntegritySheet = true },
            modifier = Modifier
                .fillMaxWidth()
                .testTag("v13-integrity-open")
        ) {
            Text(localized("Integrity & FOSS details", "Detalles de integridad y FOSS", language))
        }
    }

    if (showIntegritySheet) {
        IntegrityFossSheet(
            language = language,
            onDismiss = { showIntegritySheet = false }
        )
    }
}

@Composable
private fun ReleaseLine(label: String, value: String) {
    Row(Modifier.fillMaxWidth()) {
        Text(
            text = label,
            style = MaterialTheme.typography.bodySmall,
            modifier = Modifier.weight(1f)
        )
        Text(
            text = value,
            style = MaterialTheme.typography.bodySmall,
            fontFamily = FontFamily.Monospace
        )
    }
}
