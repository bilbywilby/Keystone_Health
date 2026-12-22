package com.keystone.health.ui.v13

import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter
import kotlin.random.Random

/** A reminder item for the Reminder Center. */
data class ReminderItem(
    val id: String,
    val titleEn: String,
    val titleEs: String,
    val descriptionEn: String,
    val descriptionEs: String,
    val dueEpochDay: Long,
    val kind: ReminderKind,
    val createdAtEpochSec: Long = Instant.now().toEpochMilli() / 1000,
    val isCompleted: Boolean = false,
  val metadata: String? = null
)

/** Kinds of reminders. */
enum class ReminderKind(
  val labelEn: String,
  val labelEs: String
) {
  APPEAL_DEADLINE("Appeal deadline", "Plazo de apelación"),
  DOCUMENT_DUE("Document due", "Documento vencido"),
  PAYMENT_DUE("Payment due", "Pago vencido"),
  APPOINTMENT("Appointment", "Cita medica"),
  OTHER("Other", "Otro");

  fun label(language: V13Language): String = localized(labelEn, labelEs, language)

  abstract val labelEn: String
  abstract val labelEs: String
}

/** Companion for ReminderKind with an entries property. */
object ReminderKind {
    val entries = listOf(APPEAL_DEADLINE, DOCUMENT_DUE, PAYMENT_DUE, APPOINTMENT, OTHER)
}

/** Format an epoch day as ISO_LOCAL_DATE in UTC. */
fun formatReminderDate(day: Long): String {
    return Instant.ofEpochMilli(dayToMillis(day))
        .atZone(ZoneOffset.UTC)
        .toLocalDate()
        .format(DateTimeFormatter.ISO_LOCAL_DATE)
}

/** Convert an epoch day to milliseconds. */
private fun dayToMillis(day: Long): Long {
    return day * 86_400_000L
}

/** Toggle the completion status of a reminder. */
fun toggleReminderStatus(reminder: ReminderItem): ReminderItem {
    return reminder.copy(isCompleted = !reminder.isCompleted,
        updatedAtEpochSec = Instant.now().toEpochMilli() / 1000)
}

/** Generate a unique ID for a new reminder. */
fun generateReminderId(): String {
    val prefix = "rem_"
    val suffix = Random.nextString(12)
    return "$prefix$suffix"
}

/** Check if a reminder is overdue (due date has passed). */
fun isReminderOverdue(dueEpochDay: Long, todayEpochDay: Long): Boolean {
    return dueEpochDay < todayEpochDay
}