package com.keystone.health.ui.v13

// Add-on #13 privacy shield models: local-only protection state for shared
// phones (screenshot/Recents blocking, clipboard auto-clear, masked HMAC salt).
// Pure Kotlin/JDK: the Android helpers live in PrivacyShieldView.kt.

const val MIN_HMAC_SALT_CHARS: Int = 32

/** Shown instead of dollar amounts when the app is in Recents. */
const val RECENTS_AMOUNT_MASK: String = "•••"

data class PrivacyShieldUiState(
    val blockScreenshotsAndRecents: Boolean = true,
    val hideAmountsInRecents: Boolean = true,
    val autoClearClipboard60s: Boolean = true,
    val hmacSaltPreview: String? = null,
    val clipboardClearScheduled: Boolean = false
) {
    val hmacSaltConfigured: Boolean get() = !hmacSaltPreview.isNullOrBlank()
}

/** Masks a salt for display: first/last two characters, at most 12 dots. */
fun maskSalt(salt: String): String {
    val trimmed = salt.trim()
    if (trimmed.isEmpty()) return ""
    if (trimmed.length <= 4) return "•".repeat(trimmed.length)
    val hidden = (trimmed.length - 4).coerceAtMost(12)
    return trimmed.take(2) + "•".repeat(hidden) + trimmed.takeLast(2)
}

/** A salt must be at least [MIN_HMAC_SALT_CHARS] non-blank characters. */
fun isAcceptableHmacSalt(salt: String): Boolean =
    salt.trim().length >= MIN_HMAC_SALT_CHARS
