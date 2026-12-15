package com.keystone.health.core.domain

import java.time.LocalDate
import java.time.YearMonth

/**
 * Contact-frequency auditing for collection contacts.
 *
 * Regulation F (12 C.F.R. § 1006.14(b)(2)) treats more than 7 calls in any
 * 7-day window for one debt as harassment, and more than 3 once a telephone
 * conversation occurred. This models the window math; it is a review
 * heuristic, not a legal determination.
 */
enum class ContactChannel { PHONE, LETTER, EMAIL, SMS, IN_PERSON, UNKNOWN }

data class ContactEvent(
    val date: LocalDate,
    val channel: ContactChannel,
    val hadConversation: Boolean = false,
    val exemptReason: String? = null,
) {
    val countable: Boolean
        get() = exemptReason == null
}

data class ContactPolicy(
    val windowDays: Int = 7,
    val maxContactsWithoutConversation: Int = 7,
    val maxContactsAfterConversation: Int = 3,
) {
    init {
        require(windowDays > 0) { "windowDays must be positive" }
        require(maxContactsWithoutConversation > 0) { "maxContactsWithoutConversation must be positive" }
        require(maxContactsAfterConversation > 0) { "maxContactsAfterConversation must be positive" }
    }
}

data class ContactWindowViolation(
    val windowEnd: LocalDate,
    val contactCount: Int,
    val limit: Int,
    val hadConversation: Boolean,
)

data class DayCell(val date: LocalDate, val count: Int)

data class ContactAudit(
    val violations: List<ContactWindowViolation>,
    val maxContactsInAnyWindow: Int,
) {
    val isOverLimit: Boolean
        get() = violations.isNotEmpty()
}

/**
 * Slides a trailing [ContactPolicy.windowDays]-day window across the contact
 * log and flags every window that exceeds the applicable limit. A window that
 * contains a conversation uses the lower limit for the whole window (a
 * conservative simplification).
 */
fun auditContactFrequency(
    events: List<ContactEvent>,
    policy: ContactPolicy = ContactPolicy(),
): ContactAudit {
    val countable = events.filter { it.countable }.sortedBy { it.date }
    if (countable.isEmpty()) {
        return ContactAudit(emptyList(), 0)
    }

    val first = countable.first().date
    val last = countable.last().date
    val violations = mutableListOf<ContactWindowViolation>()
    var maxSeen = 0

    var day = first
    while (!day.isAfter(last)) {
        val windowStart = day.minusDays((policy.windowDays - 1).toLong())
        val window = countable.filter { !it.date.isBefore(windowStart) && !it.date.isAfter(day) }
        if (window.isNotEmpty()) {
            maxSeen = maxOf(maxSeen, window.size)
            val hadConversation = window.any { it.hadConversation }
            val limit = if (hadConversation) {
                policy.maxContactsAfterConversation
            } else {
                policy.maxContactsWithoutConversation
            }
            if (window.size > limit) {
                violations += ContactWindowViolation(day, window.size, limit, hadConversation)
            }
        }
        day = day.plusDays(1)
    }

    return ContactAudit(
        violations = violations.distinctBy { it.windowEnd to it.limit },
        maxContactsInAnyWindow = maxSeen,
    )
}

/** Per-day contact counts for a calendar month, for the heat-map view. */
fun contactHeatMap(events: List<ContactEvent>, month: YearMonth): List<DayCell> =
    (1..month.lengthOfMonth()).map { dayOfMonth ->
        val date = month.atDay(dayOfMonth)
        DayCell(date, events.count { it.countable && it.date == date })
    }
