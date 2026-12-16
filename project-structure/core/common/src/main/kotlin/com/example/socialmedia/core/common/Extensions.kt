package com.example.socialmedia.core.common

import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

// String extensions
val String.isNotBlank: Boolean
    get() = this.trim().isNotEmpty()

val String.capitalizeFirstLetter: String
    get() = this.substring(0, 1).toUpperCase(Locale.getDefault()) + this.substring(1)

// List extensions
fun <T> List<T>.safeGet(index: Int): T?
    get() = if (index in indices) get(index) else null

fun <T> List<T>.distinctByProperty(propertySelector: (T) -> Any): List<T>
    get() = distinctBy { propertySelector(it) }

// Flow extensions
suspend fun <T> Flow<T>.firstOrNull(timeoutMs: Long = 5000): T?
    cancelable(timeoutMs = timeoutMs) { this@firstOrNull.cancel() }

fun <T> Flow<T>.asChannel(): Channel<T> = channel {
    collect { send(it) }
}

// Date utilities
val SimpleDateFormat.ddMMyyyy: SimpleDateFormat
    get() = SimpleDateFormat("dd/MM/yyyy", Locale.getDefault())

fun Date.format-ddMMyyyy(): String = format-ddMmyyyy().format(this)

// Result type helper
sealed class Result<out T> {
    data class Success<out T>(val value: T) : Result<T>()
    data class Error(val exception: Exception) : Result<Nothing>()
}

// Coroutine scope extension
fun CoroutineScope.delaySafe(millis: Long) = delay(millis)

// Flow collection helper
fun <T> Iterable<T>.asFlow(): Flow<T> = flow {
    for (element in this) {
        emit(element)
    }
}