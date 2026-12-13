package com.keystone.health

import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.widget.Button
import android.widget.EditText
import android.widget.TextView
import java.math.BigDecimal
import org.json.JSONObject

/**
 * Zero-permission launcher screen.
 *
 * Shows the offline data-handling notice, runs local digest/GFE/ingestion
 * checks, and imports or exports JSONL ledgers through the Storage Access
 * Framework (no storage permission required).
 */
class MainActivity : Activity() {

    private var importSummary = ImportSummary(0, 0)
    private var gfeStatus = ""
    private var ingestionFlags = ""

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
                gfeStatus = ""
                getString(R.string.gfe_invalid)
            } else {
                try {
                    val verdict = GfeThreshold.evaluate(gfe, billed)
                    gfeStatus = verdict.status.name
                    getString(
                        R.string.gfe_result,
                        verdict.variance.toPlainString(),
                        verdict.status.name,
                    )
                } catch (exc: IllegalArgumentException) {
                    gfeStatus = ""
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
            ingestionFlags = "vague=$vague;zeroPayment=$zeroPayment"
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
                    arrayOf("application/json", "text/plain"),
                )
            }
            startActivityForResult(intent, OPEN_REQUEST)
        }

        findViewById<Button>(R.id.export_button).setOnClickListener {
            val intent = Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
                addCategory(Intent.CATEGORY_OPENABLE)
                type = "application/json"
                putExtra(Intent.EXTRA_TITLE, "keystone-audit-report.json")
            }
            startActivityForResult(intent, CREATE_REQUEST)
        }
    }

    private fun readBoundedText(uri: Uri, maxChars: Int = 5_000_000): String {
        val builder = StringBuilder()
        contentResolver.openInputStream(uri)?.bufferedReader()?.use { reader ->
            val buffer = CharArray(8192)
            while (builder.length < maxChars) {
                val read = reader.read(buffer)
                if (read < 0) break
                builder.append(buffer, 0, minOf(read, maxChars - builder.length))
            }
        }
        return builder.toString()
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (resultCode != RESULT_OK) return
        val uri = data?.data ?: return
        val resultView = findViewById<TextView>(R.id.file_result)
        when (requestCode) {
            OPEN_REQUEST -> {
                val text = readBoundedText(uri)
                importSummary = LedgerImport.summarize(text)
                resultView.text = getString(
                    R.string.import_result,
                    importSummary.valid,
                    importSummary.invalid,
                )
            }
            CREATE_REQUEST -> {
                val report = JSONObject()
                    .put("app", "Keystone Health Audit")
                    .put("imported_valid", importSummary.valid)
                    .put("imported_invalid", importSummary.invalid)
                    .put("gfe_status", gfeStatus)
                    .put("ingestion_flags", ingestionFlags)
                contentResolver.openOutputStream(uri)?.bufferedWriter()?.use {
                    it.write(report.toString(2))
                }
                resultView.text = getString(R.string.export_result)
            }
        }
    }

    companion object {
        const val OPEN_REQUEST = 1001
        const val CREATE_REQUEST = 1002
    }
}
