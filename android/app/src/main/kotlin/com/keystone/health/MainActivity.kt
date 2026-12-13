package com.keystone.health

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.widget.Button
import android.widget.EditText
import android.widget.TextView
import com.keystone.health.ledger.LedgerTransferResult
import com.keystone.health.ledger.SafLedgerStore
import com.keystone.health.ledger.ScrubbedLedgerEntry
import java.math.BigDecimal

/**
 * Zero-permission launcher screen.
 *
 * Shows the offline data-handling notice, runs local digest/GFE/ingestion
 * checks, and imports or exports scrubbed JSONL ledgers through the Storage
 * Access Framework (no storage permission required).
 */
class MainActivity : Activity() {

    private var importedEntries: List<ScrubbedLedgerEntry> = emptyList()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        val output = findViewById<TextView>(R.id.audit_output)
        output.text = getString(R.string.privacy_notice)

        findViewById<Button>(R.id.self_check_button).setOnClickListener {
            val digest = LocalDigest.sha256Hex("keystone-self-check").take(16)
            output.text = getString(R.string.self_check_result, digest)
        }

        val gfeInput = findViewById<EditText>(R.id.gfe_input)
        val billedInput = findViewById<EditText>(R.id.billed_input)
        val gfeResult = findViewById<TextView>(R.id.gfe_result)

        findViewById<Button>(R.id.gfe_check_button).setOnClickListener {
            val gfe = gfeInput.text.toString().toBigDecimalOrNull()
            val billed = billedInput.text.toString().toBigDecimalOrNull()
            gfeResult.text = if (gfe == null || billed == null) {
                getString(R.string.gfe_invalid)
            } else {
                try {
                    val verdict = GfeThreshold.evaluate(gfe, billed)
                    getString(
                        R.string.gfe_result,
                        verdict.variance.toPlainString(),
                        verdict.status.name,
                    ) + "\n\n" + GfeThreshold.reasoning(verdict)
                } catch (exc: IllegalArgumentException) {
                    getString(R.string.gfe_invalid)
                }
            }
        }

        val denialInput = findViewById<EditText>(R.id.denial_input)
        val allowedInput = findViewById<EditText>(R.id.allowed_input)
        val paidInput = findViewById<EditText>(R.id.paid_input)
        val denialCodeInput = findViewById<EditText>(R.id.denial_code_input)
        val ingestionResult = findViewById<TextView>(R.id.ingestion_result)

        findViewById<Button>(R.id.ingestion_check_button).setOnClickListener {
            val allowed = allowedInput.text.toString().toBigDecimalOrNull()
                ?: BigDecimal.ZERO
            val paid = paidInput.text.toString().toBigDecimalOrNull()
                ?: BigDecimal.ZERO
            val vague = IngestionChecks.isVagueDenialReason(denialInput.text.toString())
            val zeroPayment = IngestionChecks.hasZeroPaymentAnomaly(
                allowed, paid, denialCodeInput.text.toString()
            )
            ingestionResult.text = getString(
                R.string.ingestion_result, vague.toString(), zeroPayment.toString()
            )
        }

        findViewById<Button>(R.id.import_button).setOnClickListener {
            val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
                addCategory(Intent.CATEGORY_OPENABLE)
                type = "*/*"
                putExtra(
                    Intent.EXTRA_MIME_TYPES,
                    arrayOf("application/json", "application/jsonl", "text/plain"),
                )
            }
            startActivityForResult(intent, OPEN_REQUEST)
        }

        findViewById<Button>(R.id.export_button).setOnClickListener {
            val intent = Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
                addCategory(Intent.CATEGORY_OPENABLE)
                type = "application/jsonl"
                putExtra(Intent.EXTRA_TITLE, "keystone-scrubbed-ledger.jsonl")
            }
            startActivityForResult(intent, CREATE_REQUEST)
        }
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (resultCode != RESULT_OK) return
        val uri = data?.data ?: return
        val resultView = findViewById<TextView>(R.id.file_result)
        val store = SafLedgerStore(contentResolver)
        when (requestCode) {
            OPEN_REQUEST -> when (val result = store.importFromUri(uri)) {
                is LedgerTransferResult.Success -> {
                    importedEntries = result.value
                    resultView.text = getString(R.string.import_entries, result.value.size)
                }
                is LedgerTransferResult.Failure ->
                    resultView.text = getString(R.string.transfer_failed, result.code)
            }
            CREATE_REQUEST -> when (
                val result = store.exportToUri(uri, importedEntries)
            ) {
                is LedgerTransferResult.Success ->
                    resultView.text = getString(R.string.export_result)
                is LedgerTransferResult.Failure ->
                    resultView.text = getString(R.string.transfer_failed, result.code)
            }
        }
    }

    companion object {
        const val OPEN_REQUEST = 1001
        const val CREATE_REQUEST = 1002
    }
}
