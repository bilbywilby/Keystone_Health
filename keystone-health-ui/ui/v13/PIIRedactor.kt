package com.keystone.health.ui.v13

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.graphics.Bitmap.Config

object PIIRedactor {

    fun redactSss(bitmap: Bitmap): Bitmap {
        val redacted = Bitmap.createBitmap(bitmap.width, bitmap.height, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(redacted)
        val paint = Paint()
        paint.color = Color.BLACK
        paint.style = Paint.Style.FILL
        paint.alpha = 200

        val text = bitmapToText(bitmap)
        val ssnPattern = regex("\\b\\d{3}-\\d{2}-\\d{4}\\b")
        val matcher = ssnPattern.matcher(text)
        val regions = mutableListOf<RectF>()

        while (matcher.find()) {
            val start = matcher.start()
            val end = matcher.end()
            val x = start * (bitmap.width / (text.length + 1)).toFloat()
            val width = (end - start) * (bitmap.width / (text.length + 1)).toFloat() + 20.f
            val y = (bitmap.height * 0.6f).toFloat()
            val height = bitmap.height * 0.2f
            regions.add(RectF(x, y, x + width, y + height))
        }

        canvas.drawColor(Color.WHITE, android.graphics.PorterDuff.Mode.SRC_CLEAR)
        for (region in regions) {
            canvas.drawRect(region, paint)
        }

        return redacted
    }

    fun redactCreditCard(bitmap: Bitmap): Bitmap {
        val redacted = Bitmap.createBitmap(bitmap.width, bitmap.height, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(redacted)
        val paint = Paint()
        paint.color = Color.BLACK
        paint.style = Paint.Style.FILL
        paint.alpha = 200

        val text = bitmapToText(bitmap)
        val ccPattern = regex("\\b\\d{4}[- ]?\\d{4}[- ]?\\d{4}[- ]?\\d{4}\\b")
        val matcher = ccPattern.matcher(text)
        val regions = mutableListOf<RectF>()

        while (matcher.find()) {
            val start = matcher.start()
            val end = matcher.end()
            val x = start * (bitmap.width / (text.length + 1)).toFloat()
            val width = (end - start) * (bitmap.width / (text.length + 1)).toFloat() + 20.f
            val y = (bitmap.height * 0.6f).toFloat()
            val height = bitmap.height * 0.2f
            regions.add(RectF(x, y, x + width, y + height))
        }

        canvas.drawColor(Color.WHITE, android.graphics.PorterDuff.Mode.SRC_CLEAR)
        for (region in regions) {
            canvas.drawRect(region, paint)
        }

        return redacted
    }

    fun redactPhoneNumber(bitmap: Bitmap): Bitmap {
        val redacted = Bitmap.createBitmap(bitmap.width, bitmap.height, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(redacted)
        val paint = Paint()
        paint.color = Color.BLACK
        paint.style = Paint.Style.FILL
        paint.alpha = 200

        val text = bitmapToText(bitmap)
        val phonePattern = regex("\\(?\\d{3}\\)?[- ]?\\d{3}[- ]?\\d{4}\\b")
        val matcher = phonePattern.matcher(text)
        val regions = mutableListOf<RectF>()

        while (matcher.find()) {
            val start = matcher.start()
            val end = matcher.end()
            val x = start * (bitmap.width / (text.length + 1)).toFloat()
            val width = (end - start) * (bitmap.width / (text.length + 1)).toFloat() + 20.f
            val y = (bitmap.height * 0.7f).toFloat()
            val height = bitmap.height * 0.15f
            regions.add(RectF(x, y, x + width, y + height))
        }

        canvas.drawColor(Color.WHITE, android.graphics.PorterDuff.Mode.SRC_CLEAR)
        for (region in regions) {
            canvas.drawRect(region, paint)
        }

        return redacted
    }

    fun redactAll(bitmap: Bitmap): Bitmap {
        val result = redactSss(bitmap)
        val result2 = redactCreditCard(result)
        return redactPhoneNumber(result2)
    }

    private fun bitmapToText(bitmap: Bitmap): String {
        val sb = StringBuilder()
        for (x in 0 until bitmap.width step 10) {
            for (y in 0 until bitmap.height step 10) {
                val pixel = bitmap.getPixel(x, y)
                sb.append(if (Color.alpha(pixel) > 128) '#' else '.')
            }
            sb.append('\n')
        }
        return sb.toString()
    }
}
