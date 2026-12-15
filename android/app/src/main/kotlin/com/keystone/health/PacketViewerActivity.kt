package com.keystone.health

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.widget.Button
import android.widget.TextView
import org.json.JSONObject

/**
 * Read-only dispute packet viewer (SAF). Opens a packet summary.json and renders
 * key fields. No network, no permissions, no PII generation.
 */
class PacketViewerActivity : Activity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_packet_viewer)

        findViewById<Button>(R.id.open_packet_button).setOnClickListener {
            val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
                addCategory(Intent.CATEGORY_OPENABLE)
                type = "application/json"
                putExtra(Intent.EXTRA_MIME_TYPES, arrayOf("application/json", "text/plain"))
            }
            startActivityForResult(intent, OPEN_PACKET_REQUEST)
        }
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (resultCode != RESULT_OK || requestCode != OPEN_PACKET_REQUEST) return
        val uri = data?.data ?: return
        val view = findViewById<TextView>(R.id.packet_content)
        try {
            val text = contentResolver.openInputStream(uri)?.bufferedReader(Charsets.UTF_8)?.use { it.readText() }
                ?: throw IllegalArgumentException("empty stream")
            val obj = JSONObject(text)
            view.text = renderPacket(obj)
        } catch (e: Exception) {
            view.text = getString(R.string.packet_viewer_load_failed, e.javaClass.simpleName)
        }
    }

    private fun renderPacket(obj: JSONObject): String {
        val sb = StringBuilder()
        sb.appendLine("Packet type: ${obj.optString("packet_type", "?")}")
        sb.appendLine("Packet kind: ${obj.optString("packet_kind", "?")}")
        sb.appendLine("Engine: ${obj.optString("engine", "?")}")
        sb.appendLine("Schema: ${obj.optString("schema_version", "?")} / spec ${obj.optString("packet_spec_version", "?")}")
        sb.appendLine("As of: ${obj.optString("as_of", obj.optString("generated_at", "?"))}")
        sb.appendLine("Claim ID: ${obj.optString("claim_id", "?")}")
        sb.appendLine("Status: ${obj.optString("status", "?")}")
        sb.appendLine("Findings: ${obj.optInt("finding_count", obj.optJSONArray("findings")?.length() ?: 0)}")
        sb.appendLine()
        val findings = obj.optJSONArray("findings")
        if (findings != null && findings.length() > 0) {
            sb.appendLine("Findings:")
            for (i in 0 until findings.length()) {
                val f = findings.optJSONObject(i) ?: continue
                val sev = f.optString("severity", "INFO")
                val rule = f.optString("rule_id", "RULE")
                val msg = f.optString("message", f.optString("summary", ""))
                sb.appendLine("- [$sev] $rule: $msg")
            }
            sb.appendLine()
        }
        val fields = obj.optJSONObject("fields")
        if (fields != null && fields.length() > 0) {
            sb.appendLine("Fields:")
            val keys = fields.keys()
            while (keys.hasNext()) {
                val k = keys.next()
                sb.appendLine("- $k: ${fields.optString(k, "")}")
            }
            sb.appendLine()
        }
        sb.appendLine("Disclaimer:")
        sb.appendLine(obj.optString("disclaimer", "Informational only. Not legal advice."))
        return sb.toString()
    }

    companion object {
        const val OPEN_PACKET_REQUEST = 2001
    }
}
