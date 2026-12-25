package com.keystone.health.ui.v13

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun BillImageCaptureScreen(
    language: V13Language = V13Language.EN,
    modifier: Modifier = Modifier
) {
    Column(modifier = modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(localized("Bill Image Capture", "Captura de imagen de factura", language), style = MaterialTheme.typography.titleLarge)
        Text(
            localized(
                "Capture or select a bill/EOB image for review. Images stay on your device; no personal data is uploaded by this screen.",
                "Capture o seleccione una imagen de factura/EOB para revisión. Las imágenes permanecen en su dispositivo; esta pantalla no sube datos personales.",
                language
            ),
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Card(modifier = Modifier.fillMaxWidth()) {
            Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text(localized("Tips", "Consejos", language), style = MaterialTheme.typography.titleSmall)
                Text(localized(
                    "• Use good light and a flat surface.\n• Include the full page (codes, dates, amounts).\n• Remove/cover personal identifiers before sharing.\n• Save the original file for your records.",
                    "• Use buena luz y una superficie plana.\n• Incluya la página completa (códigos, fechas, montos).\n• Quite/cubra identificadores personales antes de compartir.\n• Guarde el archivo original para sus registros.",
                    language
                ), style = MaterialTheme.typography.bodySmall)
            }
        }
        Card(modifier = Modifier.fillMaxWidth()) {
            Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text(localized("Next step", "Siguiente paso", language), style = MaterialTheme.typography.titleSmall)
                Text(localized(
                    "Use the Document Vault to attach the image to a case and verify its SHA-256 digest.",
                    "Use la Bóveda de documentos para adjuntar la imagen a un caso y verificar su SHA-256.",
                    language
                ), style = MaterialTheme.typography.bodySmall)
            }
        }
    }
}
