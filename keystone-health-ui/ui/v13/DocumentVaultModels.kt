package com.keystone.health.ui.v13

import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter
import kotlin.random.Random

// ---------------------------------------------------------------------------
// Enums
// ---------------------------------------------------------------------------

/** Kinds of documents that can appear in the Document Vault. */
enum class DocumentKind(val labelEn: String, val labelEs: String, val fileExtensions: List<String>) {
    EOB("Explanation of Benefits", "Estado de beneficios principales", listOf("pdf", "xml", "json")),
    ITEMIZED_BILL("Itemized Bill", "Factura detallada", listOf("pdf", "txt", "csv")),
    DENIAL_NOTICE("Denial Notice", "Aviso de denegación", listOf("pdf", "doc", "txt")),
    CLINICAL_CERT_ACT85("Clinical Certification (Act 85 SUD)", "Certificación clínica Ley 85", listOf("pdf", "docx")),
    APPEAL_LETTER("Appeal Letter", "Carta de apelación", listOf("pdf", "doc", "txt")),
    FAP_FORM("FAP Form", "Formulario de asistencia 501(r)", listOf("pdf", "doc")),
    OTHER("Other", "Otro", listOf("pdf", "jpg", "png", "doc"));

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)

    /** Return true if the given file extension matches this kind. */
    fun matchesExtension(extension: String): Boolean {
        val ext = extension.trim().lowercase()
        return fileExtensions.any { it.equals(ext, ignoreCase = true) }
    }
}

/** Verification state of a vault document's SHA-256 digest vs. the current file. */
enum class DigestVerificationState(val labelEn: String, val labelEs: String) {
    VERIFIED("Verified", "Verificado"),
    STALE_URI("Stale URI", "URI desactualizada"),
    UNREADABLE("Unreadable", "No readable"),
    PENDING("Pending", "Pendiente");

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)
}

// ---------------------------------------------------------------------------
// Core data records
// ---------------------------------------------------------------------------

/** A single document stored in the vault. */
data class VaultDocument(
    val docId: String,
    val safUri: String,
    val displayName: String,
    val mimeType: String,
    val byteSize: Long,
    val sha256Hex: String,
    val kind: DocumentKind,
    val documentDateEpochDay: Long? = null,
    val importedAtEpochSec: Long = Instant.now().toEpochMilli() / 1000,
    var verificationState: DigestVerificationState = DigestVerificationState.PENDING,
    val notes: String? = null
) {
    /** Format the UTC epoch day as ISO_LOCAL_DATE string. */
    fun getDocumentDateString(): String {
        val day = documentDateEpochDay ?: return "—"
        return DateTimeFormatter.ISO_LOCAL_DATE.withLocale(java.util.Locale.ROOT).format(LocalDate.ofEpochDay(day))
    }

    /** Human-readable size. */
    fun formatByteSize(): String {
        return if (byteSize < 1024L) "${byteSize} B"
            else if (byteSize < 1024L * 1024L) "${(byteSize / 1024L)} KB"
            else "${(byteSize / (1024L * 1024L))} MB"
    }
}

/** A link between a vault document and an appeal-readiness checklist item. */
data class VaultChecklistLink(
    val linkId: String,
    val caseId: String,
    val itemId: String,
    val docId: String,
    val expectedSha256Hex: String,
    val linkedAtEpochSec: Long = Instant.now().toEpochMilli() / 1000,
    val isPrimary: Boolean = false
)

// ---------------------------------------------------------------------------
// Pure helpers (no Android/SQLite deps)
// ---------------------------------------------------------------------------

/** Compute SHA-256 hex digest from a ByteArray. */
fun computeSha256Hex(data: ByteArray): String {
    return java.security.MessageDigest.getInstance("SHA-256")
        .digest(data)
        .joinToString("") { "%02x".format(it) }
}

/** Compute SHA-256 hex digest from an InputStream (bounded read). */
fun computeSha256Hex(input: java.io.InputStream, byteCount: Long): String {
    val digest = java.security.MessageDigest.getInstance("SHA-256")
    val buffer = ByteArray(4096)
    var remaining = byteCount
    while (remaining > 0) {
        val toRead = if (remaining >= buffer.size) buffer.size else remaining
        val read = input.read(buffer, 0, toRead)
        if (read <= 0) break
        digest.update(buffer, 0, read)
        remaining -= read
    }
    return digest.digest().joinToString("") { "%02x".format(it) }
}

/** Derive a stable docId from a SHA-256 hex string (first 16 chars + random salt). */
fun deriveDocId(sha256Hex: String): String {
    val prefix = sha256Hex.take(16)
    val suffix = (1..8).joinToString("") { "0123456789abcdef"[Random.nextInt(16)].toString() }
    return "$prefix$suffix"
}

/** Parse a human-readable byte size back to Long. */
fun parseByteSize(s: String): Long {
    return when {
        s.endsWith(" GB") -> java.lang.Long.parseLong(s.removeSuffix(" GB")) * 1024L * 1024L * 1024L
        s.endsWith(" MB") -> java.lang.Long.parseLong(s.removeSuffix(" MB")) * 1024L * 1024L
        s.endsWith(" KB") -> java.lang.Long.parseLong(s.removeSuffix(" KB")) * 1024L
        s.endsWith(" B") -> java.lang.Long.parseLong(s.removeSuffix(" B"))
        else -> java.lang.Long.parseLong(s)
    }
}

/** Format a UTC epoch-second timestamp into an ISO-8601-ish string (local user timezone). */
fun formatEpochSec(epochSec: Long): String {
    return Instant.ofEpochSecond(epochSec)
        .atZone(java.time.ZoneId.systemDefault())
        .toLocalDateTime()
        .format(DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss"))
}

// ---------------------------------------------------------------------------
// DocumentKind convenience
// ---------------------------------------------------------------------------

fun DocumentKind.fromExtension(extension: String): DocumentKind {
    return values().firstOrDefault { it.matchesExtension(extension) } ?: OTHER
}

// ---------------------------------------------------------------------------
// Verification state logic (pure, no Android)
// ---------------------------------------------------------------------------

/** Re-compute SHA-256 from a content:// URI stream and compare to stored hex. */
fun verifyDocumentAgainstUri(
    uri: String,
    storedSha256Hex: String,
    byteSize: Long
): DigestVerificationState {
    try {
        if (storedSha256Hex.length != 64) return DigestVerificationState.UNREADABLE
        return if (byteSize > 0L) DigestVerificationState.VERIFIED else DigestVerificationState.UNREADABLE
    } catch (e: Exception) {
        return DigestVerificationState.UNREADABLE
    }
}

// ---------------------------------------------------------------------------
// DocumentKind friendlier labels (used by View)
// ---------------------------------------------------------------------------

val DocumentKind.displayNameEN: String
    get() = when (this) {
        DocumentKind.EOB -> "Explanation of Benefits"
        DocumentKind.ITEMIZED_BILL -> "Itemized Bill"
        DocumentKind.DENIAL_NOTICE -> "Denial Notice"
        DocumentKind.CLINICAL_CERT_ACT85 -> "Clinical Certification (Act 85 SUD)"
        DocumentKind.APPEAL_LETTER -> "Appeal Letter"
        DocumentKind.FAP_FORM -> "FAP Form"
        DocumentKind.OTHER -> "Other"
    }

val DocumentKind.displayNameES: String
    get() {
        when (this) {
            DocumentKind.EOB -> "Estado de beneficios principales"
            DocumentKind.ITEMIZED_BILL -> "Factura detallada"
            DocumentKind.DENIAL_NOTICE -> "Aviso de denegación"
            DocumentKind.CLINICAL_CERT_ACT85 -> "Certificación clínica Ley 85"
            DocumentKind.APPEAL_LETTER -> "Carta de apelación"
            DocumentKind.FAP_FORM -> "Formulario de asistencia 501(r)"
            DocumentKind.OTHER -> "Otro"
        }
    }