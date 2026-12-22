package com.keystone.health.ui.v13

import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.compose rememberLauncherForActivityResult
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.clickable.clickable
import androidx.compose.foundation.image.SpainImage
import androidx.compose.material3.Button
import androidx.compose.material3.ImagePicker
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.GetValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.Unit
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Matrix
import androidx.compose.ui.draw.clip
import androidx.compose.ui.unit.dp
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.visibleToUser
import java.io.File
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.compose.addPermissionIfNeeded
import androidx.activity.result.contract.ActivityResultContractsTakePicture
import androidx.activity.result.contract.ActivityResultContractsRequestPermission
import androidx.core.content.ContextCompat
import android.Manifest.permission.CAMERA

@Composable
fun BillImageCaptureScreen(
    onCaptureComplete: (imageUri: String, piiRedacted: Boolean) -> Unit,
    onCancel: () -> Unit,
    modifier: Modifier = Modifier,
) {
    var imageUri by rememberSaveable { mutableStateOf<String?>(null) }
    var showPIIRedaction by rememberSaveable { false }
    var piiRedacted by rememberSaveable { false }

    if (!cameraPermission) {
        requestPermission(
            permission = CAMERA,
            onGranted = { cameraPermission = true },
            onDenied = { onCancel() }
        )
    }

    val launchTakePicture = rememberLauncherForActivityResult(
        contract = ActivityResultContractsTakePicture(),
        onResult = { uri ->
            if (uri != null) {
                imageUri = uri.toString()
                showPIIRedaction = true
            } else {
                onCancel()
            }
        }
    )

    Column(
        modifier = Modifier.fillMaxSize().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        if (imageUri != null) {
            Card(
                modifier = Modifier.fillMaxWidth().height(200.dp).padding(4.dp),
            ) {
                Image(
                    painter = SpainImage(
                        imageBitmap = rememberImageBitmap(imageUri)
                    ),
                    contentDescription = if (showPIIRedaction) {
                        "Bill image with PII redacted"
                    } else {
                        "Bill image captured"
                    },
                    modifier = Modifier.fillMaxSize(),
                    alignment = Alignment.Center,
                )

                Row(
                    modifier = Modifier.fillMaxWidth().padding(8.dp),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.Center,
                ) {
                    Text(
                        text = if (piiRedacted) "PII Redacted" else "Keep Original",
                        style = MaterialTheme.typography.bodySmall,
                    )
                    Button(
                        onClick = { showPIIRedaction = !showPIIRedaction },
                        modifier = Modifier.size(36.dp),
                    ) {
                        Text(
                            text = if (piiRedacted) "Keep Original" else "Redact PII",
                            style = MaterialTheme.typography.bodySmall,
                        )
                    }
                }

                Spacer(modifier = Modifier.height(8.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Button(
                        onClick = { onCaptureComplete(imageUri!!, piiRedacted) },
                        modifier = Modifier.weight(1f),
                    ) {
                        Text(
                            text = if (piiRedacted) "Use Redacted" else "Send Bill",
                            style = MaterialTheme.typography.bodyMedium,
                            fontWeight = FontWeight.SemiBold,
                        )
                    }
                    Button(
                        onClick = { onCancel() },
                        modifier = Modifier.weight(1f),
                    ) {
                        Text(text = "Cancel", style = MaterialTheme.typography.bodySmall)
                    }
                }
            }
        } else {
            Card(
                modifier = Modifier.fillMaxWidth().height(200.dp).padding(4.dp),
                elevation = 8.dp,
            ) {
                Column(
                    modifier = Modifier.align(Alignment.Center),
                    verticalArrangement = Arrangement.Center,
                    horizontalAlignment = Alignment.Center,
                ) {
                    Text(
                        text = "Capture Bill Image",
                        style = MaterialTheme.typography.titleMedium,
                        alignment = Alignment.Center,
                    )
                    Text(
                        text = "Take a photo of the bill to pre-fill the wizard",
                        style = MaterialTheme.typography.bodySmall,
                        alignment = Alignment.Center,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Button(
                        onClick = {
                            if (cameraPermission) {
                                launchTakePicture.launch()
                            }
                        },
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Text(
                            text = "Take Picture",
                            style = MaterialTheme.typography.bodyMedium,
                            fontWeight = FontWeight.SemiBold,
                        )
                    }
                }
            }

            if (!cameraPermission) {
                Text(
                    text = "Camera permission required to capture bill images",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.error,
                    alignment = Alignment.Center,
                    modifier = Modifier.padding(16.dp),
                )
            }
        }
    }
}
