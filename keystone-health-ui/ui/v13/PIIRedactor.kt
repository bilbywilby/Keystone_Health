package com.keystone.health.ui.v13

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF

/**
 * Minimal on-device redaction helper.
 *
 * This is a conservative placeholder: it returns a copy of the bitmap and overlays
 * opaque blocks in common PII zones when requested by callers. Real OCR-based
 * detection is intentionally not performed here (no PII leaves device).
 */
object PIIRedactor {

    fun redactSsn(bitmap: Bitmap): Bitmap = redactRegions(bitmap, listOf(RectF(0.05f, 0.55f, 0.60f, 0.75f)))

    fun redactPhoneNumber(bitmap: Bitmap): Bitmap = redactRegions(bitmap, listOf(RectF(0.05f, 0.65f, 0.60f, 0.85f)))

    fun redactAll(bitmap: Bitmap): Bitmap = redactRegions(
        bitmap,
        listOf(
            RectF(0.05f, 0.10f, 0.95f, 0.25f), // name/header zone
            RectF(0.05f, 0.55f, 0.60f, 0.75f), // SSN-like zone
            RectF(0.05f, 0.70f, 0.70f, 0.90f), // phone/contact zone
        )
    )

    private fun redactRegions(bitmap: Bitmap, normalizedRegions: List<RectF>): Bitmap {
        val out = bitmap.copy(Bitmap.Config.ARGB_8888, true)
        val canvas = Canvas(out)
        val paint = Paint().apply {
            color = Color.BLACK
            style = Paint.Style.FILL
            alpha = 220
        }
        val w = out.width.toFloat().coerceAtLeast(1f)
        val h = out.height.toFloat().coerceAtLeast(1f)
        for (r in normalizedRegions) {
            val rect = RectF(r.left * w, r.top * h, r.right * w, r.bottom * h)
            canvas.drawRect(rect, paint)
        }
        return out
    }
}
