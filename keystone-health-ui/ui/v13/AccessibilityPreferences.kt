package com.keystone.health.ui.v13

// Hub-wide accessibility preferences: maps a semantic container role onto the
// Material 3 color roles to use, in standard or high-contrast mode, and the
// reduced-motion flag. Pure Kotlin/JDK - the CompositionLocals that carry the
// values live in KeystoneV13Components.kt.

enum class V13ContainerRole {
    PRIMARY,
    ON_PRIMARY,
    PRIMARY_CONTAINER,
    ON_PRIMARY_CONTAINER,
    SECONDARY,
    ON_SECONDARY,
    SECONDARY_CONTAINER,
    ON_SECONDARY_CONTAINER,
    TERTIARY,
    ON_TERTIARY,
    TERTIARY_CONTAINER,
    ON_TERTIARY_CONTAINER,
    ERROR,
    ON_ERROR,
    ERROR_CONTAINER,
    ON_ERROR_CONTAINER,
    SURFACE_HIGHEST,
    ON_SURFACE,
    ON_SURFACE_VARIANT
}

data class V13ContainerPlan(
    val container: V13ContainerRole,
    val content: V13ContainerRole
)

/** The "on" role paired with a standard container role. */
fun standardContentFor(container: V13ContainerRole): V13ContainerRole = when (container) {
    V13ContainerRole.PRIMARY -> V13ContainerRole.ON_PRIMARY
    V13ContainerRole.PRIMARY_CONTAINER -> V13ContainerRole.ON_PRIMARY_CONTAINER
    V13ContainerRole.SECONDARY -> V13ContainerRole.ON_SECONDARY
    V13ContainerRole.SECONDARY_CONTAINER -> V13ContainerRole.ON_SECONDARY_CONTAINER
    V13ContainerRole.TERTIARY -> V13ContainerRole.ON_TERTIARY
    V13ContainerRole.TERTIARY_CONTAINER -> V13ContainerRole.ON_TERTIARY_CONTAINER
    V13ContainerRole.ERROR -> V13ContainerRole.ON_ERROR
    V13ContainerRole.ERROR_CONTAINER -> V13ContainerRole.ON_ERROR_CONTAINER
    else -> V13ContainerRole.ON_SURFACE
}

/**
 * High-contrast mode swaps soft containers for their solid roles (or the
 * strongest surface) so text/background contrast stops depending on tonal
 * container steps.
 */
fun highContrastPlan(container: V13ContainerRole): V13ContainerPlan = when (container) {
    V13ContainerRole.PRIMARY_CONTAINER -> V13ContainerPlan(V13ContainerRole.PRIMARY, V13ContainerRole.ON_PRIMARY)
    V13ContainerRole.SECONDARY_CONTAINER -> V13ContainerPlan(V13ContainerRole.SECONDARY, V13ContainerRole.ON_SECONDARY)
    V13ContainerRole.TERTIARY_CONTAINER -> V13ContainerPlan(V13ContainerRole.TERTIARY, V13ContainerRole.ON_TERTIARY)
    V13ContainerRole.ERROR_CONTAINER -> V13ContainerPlan(V13ContainerRole.ERROR, V13ContainerRole.ON_ERROR)
    else -> V13ContainerPlan(V13ContainerRole.SURFACE_HIGHEST, V13ContainerRole.ON_SURFACE)
}

fun v13ContainerPlan(
    container: V13ContainerRole,
    highContrast: Boolean
): V13ContainerPlan = if (highContrast) {
    highContrastPlan(container)
} else {
    V13ContainerPlan(container, standardContentFor(container))
}

fun statusContainer(status: OverturnStatus): V13ContainerRole = when (status) {
    OverturnStatus.OVERTURN_ELIGIBLE -> V13ContainerRole.SECONDARY_CONTAINER
    OverturnStatus.DEADLINE_SOON -> V13ContainerRole.ERROR_CONTAINER
    OverturnStatus.PENDING_DOCS -> V13ContainerRole.TERTIARY_CONTAINER
    OverturnStatus.UNDER_REVIEW, OverturnStatus.UPHELD -> V13ContainerRole.SURFACE_HIGHEST
}

fun urgencyContainer(urgency: Urgency): V13ContainerRole = when (urgency) {
    Urgency.OVERDUE -> V13ContainerRole.ERROR_CONTAINER
    Urgency.DUE_SOON -> V13ContainerRole.TERTIARY_CONTAINER
    Urgency.UPCOMING -> V13ContainerRole.SECONDARY_CONTAINER
    Urgency.LATER -> V13ContainerRole.SURFACE_HIGHEST
}

fun varianceContainer(cents: Long): V13ContainerRole =
    if (cents > 0) V13ContainerRole.ERROR_CONTAINER else V13ContainerRole.SECONDARY_CONTAINER
