package com.keystone.health.ui.v13

import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter

/** A contact entry in the offline help directory. */
data class ContactEntry(
    val contactId: String,
    val nameEn: String,
    val nameEs: String,
    val organization: String,
    val role: String,
    val phone: String?,
    val email: String?,
    val languagePreference: V13Language,
    val lastContactEpochSec: Long,
  val notes: String? = null
)

/** A help resource entry. */
data class HelpResource(
    val resourceId: String,
    val titleEn: String,
    val titleEs: String,
    val descriptionEn: String,
    val descriptionEs: String,
    val resourceType: ResourceType,
    val contactPhone: String?,
    val contactEmail: String?,
    val website: String?,
  val notes: String? = null
)

/** Types of help resources. */
enum class ResourceType(
    val labelEn: String,
    val labelEs: String
) {
    LEGAL_AID("Legal aid", "Asistencia legal"),
    PA_Agency("Pennsylvania agency", "Agencia de Pennsylvania"),
    INSURANCE_COMPANY("Insurance company", "Compañía de seguros"),
    NONPROFIT("Non-profit organization", "Organización sin fines de lucro"),
    ONLINE_PORTAL("Online portal", "Portal en línea"),
    OTHER("Other", "Otro");

  fun label(language: V13Language): String = localized(labelEn, labelEs, language)

  abstract val labelEn: String
  abstract val labelEs: String
}

/** Companion for ResourceType with an entries property. */
object ResourceType {
    val entries = listOf(LEGAL_AID, PA_Agency, INSURANCE_COMPANY, NONPROFIT, ONLINE_PORTAL, OTHER)
}

/** Format a date as ISO_LOCAL_DATE in UTC. */
fun formatDateUTC(day: Long): String {
    return Instant.ofEpochMilli(day * 86_400_000L)
        .atZone(ZoneOffset.UTC)
        .toLocalDate()
        .format(DateTimeFormatter.ISO_LOCAL_DATE)
}

/** Check if a contact is recent (within the last 30 days). */
fun isRecentContact(lastContactEpochSec: Long, todaySec: Long): Boolean {
    val thirtyDaysSec = 30L * 24 * 60 * 60
    return (todaySec - lastContactEpochSec) <= thirtyDaysSec
}