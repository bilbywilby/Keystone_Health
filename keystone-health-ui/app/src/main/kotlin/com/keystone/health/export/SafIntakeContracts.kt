package com.keystone.health.export

import android.net.Uri
import androidx.activity.result.contract.ActivityResultContracts

/**
 * SAF contract helpers for audit export/import.
 * - Export: CreateDocument("text/plain") for UTF-8 audit summaries.
 * - Intake: OpenDocument for reading existing EOB/claim text inputs.
 */
object SafIntakeContracts {
    fun createTextDocument(defaultName: String = "keystone-audit-summary.txt"): ActivityResultContracts.CreateDocument =
        ActivityResultContracts.CreateDocument("text/plain")

    val openDocument: ActivityResultContracts.OpenDocument =
        ActivityResultContracts.OpenDocument()

    val defaultTextMimeTypes: Array<String> = arrayOf("text/plain", "application/json", "text/csv")
}
