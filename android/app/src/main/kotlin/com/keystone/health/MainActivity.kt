package com.keystone.health

import android.app.Activity
import android.os.Bundle
import android.widget.Button
import android.widget.EditText
import android.widget.TextView

/**
 * Zero-permission launcher screen.
 *
 * Shows the offline data-handling notice, runs a deterministic local SHA-256
 * self-check, and evaluates the $400 GFE/PPDR threshold with exact BigDecimal
 * arithmetic. No network, storage, or telemetry access is used.
 */
class MainActivity : Activity() {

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
                    )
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
                ?: java.math.BigDecimal.ZERO
            val paid = paidInput.text.toString().toBigDecimalOrNull()
                ?: java.math.BigDecimal.ZERO
            val vague = IngestionChecks.isVagueDenialReason(denialInput.text.toString())
            val zeroPayment = IngestionChecks.hasZeroPaymentAnomaly(
                allowed, paid, denialCodeInput.text.toString()
            )
            ingestionResult.text = getString(
                R.string.ingestion_result, vague.toString(), zeroPayment.toString()
            )
        }
    }
}
