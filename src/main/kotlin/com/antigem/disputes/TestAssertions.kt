package com.antigem.disputes

class ExportAssertionFailure(message: String) : RuntimeException(message)

fun assertTrue(
    condition: Boolean,
    message: String,
) {
    if (!condition) throw ExportAssertionFailure("assertTrue failed: $message")
}

fun assertEquals(
    expected: Any?,
    actual: Any?,
    label: String = "",
) {
    if (expected != actual) {
        throw ExportAssertionFailure(
            "assertEquals failed ($label): expected <$expected> but got <$actual>"
        )
    }
}

fun assertThrowsIllegalArgument(
    label: String,
    block: () -> Unit,
): IllegalArgumentException {
    try {
        block()
    } catch (e: IllegalArgumentException) {
        return e
    } catch (e: Throwable) {
        throw ExportAssertionFailure(
            "assertThrowsIllegalArgument failed ($label): expected IllegalArgumentException but got ${e::class.simpleName}: ${e.message}"
        )
    }
    throw ExportAssertionFailure("assertThrowsIllegalArgument failed ($label): nothing was thrown")
}

fun assertThrowsIllegalState(
    label: String,
    block: () -> Unit,
): IllegalStateException {
    try {
        block()
    } catch (e: IllegalStateException) {
        return e
    } catch (e: Throwable) {
        throw ExportAssertionFailure(
            "assertThrowsIllegalState failed ($label): expected IllegalStateException but got ${e::class.simpleName}: ${e.message}"
        )
    }
    throw ExportAssertionFailure("assertThrowsIllegalState failed ($label): nothing was thrown")
}
