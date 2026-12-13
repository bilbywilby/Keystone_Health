package com.keystone.health

import com.keystone.health.ledger.LedgerTransferResult
import com.keystone.health.ledger.SafLedgerStore
import com.keystone.health.ledger.StreamOpener
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.InputStream
import java.io.OutputStream
import java.math.BigDecimal
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

private class SessionOpener : StreamOpener {
    val blobs = mutableMapOf<String, ByteArray>()
    var failOnOutput = false

    override fun openInputStream(locator: String): InputStream? =
        blobs[locator]?.let { ByteArrayInputStream(it) }

    override fun openOutputStream(locator: String): OutputStream {
        if (failOnOutput) throw java.io.IOException("output unavailable")
        return object : ByteArrayOutputStream() {
            override fun close() {
                super.close()
                blobs[locator] = toByteArray()
            }
        }
    }
}

class LedgerSessionTest {

    private val entry = com.keystone.health.ledger.ScrubbedLedgerEntry(
        claimId = "CLM-1",
        serviceCode = "99213",
        allowedAmount = BigDecimal("100.00"),
        paidAmount = BigDecimal("0.00"),
        denialCode = null,
        denialReason = null,
        scrubbed = true,
    )

    @Test
    fun successfulImportCommitsEntriesAndClearsBusy() {
        val opener = SessionOpener()
        val store = SafLedgerStore(opener, maxBytes = 10_000)
        store.exportTo("ledger://seed", listOf(entry))
        val session = LedgerSession(store)

        val state = session.importFrom("ledger://seed")
        assertEquals(listOf(entry), state.entries)
        assertFalse(state.busy)
        assertTrue(state.status.startsWith("Imported 1"))
    }

    @Test
    fun failedImportKeepsPreviousEntries() {
        val opener = SessionOpener()
        val store = SafLedgerStore(opener, maxBytes = 10_000)
        store.exportTo("ledger://seed", listOf(entry))
        val session = LedgerSession(store)
        session.importFrom("ledger://seed")

        val state = session.importFrom("ledger://missing")
        assertEquals(listOf(entry), state.entries)
        assertFalse(state.busy)
        assertEquals("Import rejected: STREAM_UNAVAILABLE", state.status)
    }

    @Test
    fun exportWritesCommittedEntries() {
        val opener = SessionOpener()
        val store = SafLedgerStore(opener, maxBytes = 10_000)
        store.exportTo("ledger://seed", listOf(entry))
        val session = LedgerSession(store)
        session.importFrom("ledger://seed")

        val state = session.exportTo("ledger://out")
        assertTrue(state.status.startsWith("Exported 1"))
        val roundTrip = store.importFrom("ledger://out") as LedgerTransferResult.Success
        assertEquals(listOf(entry), roundTrip.value)
    }

    @Test
    fun exportFailureDoesNotClearEntries() {
        val opener = SessionOpener()
        val store = SafLedgerStore(opener, maxBytes = 10_000)
        store.exportTo("ledger://seed", listOf(entry))
        val session = LedgerSession(store)
        session.importFrom("ledger://seed")

        opener.failOnOutput = true
        val state = session.exportTo("ledger://out2")
        assertTrue(state.status.startsWith("Export failed:"))
        assertFalse(state.busy)
        assertEquals(listOf(entry), state.entries)
    }
}
