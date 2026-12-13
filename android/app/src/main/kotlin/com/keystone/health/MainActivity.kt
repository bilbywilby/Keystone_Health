package com.keystone.health

import android.app.Activity
import android.os.Bundle
import android.widget.Button
import android.widget.TextView
import java.security.MessageDigest

/**
 * Zero-permission launcher screen.
 *
 * Shows the offline data-handling notice and runs a deterministic local
 * SHA-256 self-check. No network, storage, or telemetry access is used.
 */
class MainActivity : Activity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        val output = findViewById<TextView>(R.id.audit_output)
        output.text = getString(R.string.privacy_notice)

        findViewById<Button>(R.id.self_check_button).setOnClickListener {
            val digest = MessageDigest.getInstance("SHA-256")
                .digest("keystone-self-check".toByteArray(Charsets.UTF_8))
                .joinToString("") { byte -> "%02x".format(byte) }
            output.text = getString(R.string.self_check_result, digest.take(16))
        }
    }
}
