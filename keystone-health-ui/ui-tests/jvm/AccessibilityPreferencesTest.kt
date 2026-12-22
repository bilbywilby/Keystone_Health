package com.keystone.health.ui.v13

// JVM unit tests for the hub-wide accessibility preference mapping.

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class AccessibilityPreferencesTest {

    @Test
    fun standardContentPairsEveryContainerWithItsOnRole() {
        assertEquals(V13ContainerRole.ON_PRIMARY, standardContentFor(V13ContainerRole.PRIMARY))
        assertEquals(V13ContainerRole.ON_PRIMARY_CONTAINER, standardContentFor(V13ContainerRole.PRIMARY_CONTAINER))
        assertEquals(V13ContainerRole.ON_SECONDARY_CONTAINER, standardContentFor(V13ContainerRole.SECONDARY_CONTAINER))
        assertEquals(V13ContainerRole.ON_TERTIARY_CONTAINER, standardContentFor(V13ContainerRole.TERTIARY_CONTAINER))
        assertEquals(V13ContainerRole.ON_ERROR_CONTAINER, standardContentFor(V13ContainerRole.ERROR_CONTAINER))
        assertEquals(V13ContainerRole.ON_SURFACE, standardContentFor(V13ContainerRole.SURFACE_HIGHEST))
    }

    @Test
    fun highContrastSwapsSoftContainersForSolidRoles() {
        assertEquals(
            V13ContainerPlan(V13ContainerRole.ERROR, V13ContainerRole.ON_ERROR),
            highContrastPlan(V13ContainerRole.ERROR_CONTAINER)
        )
        assertEquals(
            V13ContainerPlan(V13ContainerRole.SECONDARY, V13ContainerRole.ON_SECONDARY),
            highContrastPlan(V13ContainerRole.SECONDARY_CONTAINER)
        )
        assertEquals(
            V13ContainerPlan(V13ContainerRole.TERTIARY, V13ContainerRole.ON_TERTIARY),
            highContrastPlan(V13ContainerRole.TERTIARY_CONTAINER)
        )
        assertEquals(
            V13ContainerPlan(V13ContainerRole.SURFACE_HIGHEST, V13ContainerRole.ON_SURFACE),
            highContrastPlan(V13ContainerRole.SURFACE_HIGHEST)
        )
    }

    @Test
    fun planSelectionFollowsTheContrastFlag() {
        assertEquals(
            V13ContainerPlan(V13ContainerRole.ERROR_CONTAINER, V13ContainerRole.ON_ERROR_CONTAINER),
            v13ContainerPlan(V13ContainerRole.ERROR_CONTAINER, highContrast = false)
        )
        assertEquals(
            V13ContainerPlan(V13ContainerRole.ERROR, V13ContainerRole.ON_ERROR),
            v13ContainerPlan(V13ContainerRole.ERROR_CONTAINER, highContrast = true)
        )
    }

    @Test
    fun everyPlanHasDistinctContainerAndContentRoles() {
        val containerRoles = listOf(
            V13ContainerRole.PRIMARY,
            V13ContainerRole.PRIMARY_CONTAINER,
            V13ContainerRole.SECONDARY,
            V13ContainerRole.SECONDARY_CONTAINER,
            V13ContainerRole.TERTIARY,
            V13ContainerRole.TERTIARY_CONTAINER,
            V13ContainerRole.ERROR,
            V13ContainerRole.ERROR_CONTAINER,
            V13ContainerRole.SURFACE_HIGHEST
        )
        containerRoles.forEach { role ->
            listOf(true, false).forEach { highContrast ->
                val plan = v13ContainerPlan(role, highContrast)
                assertNotEquals(
                    "container and content must differ for $role (highContrast=$highContrast)",
                    plan.container,
                    plan.content
                )
            }
        }
    }

    @Test
    fun semanticSourcesMapToTheDocumentedContainers() {
        assertEquals(V13ContainerRole.ERROR_CONTAINER, statusContainer(OverturnStatus.DEADLINE_SOON))
        assertEquals(V13ContainerRole.SECONDARY_CONTAINER, statusContainer(OverturnStatus.OVERTURN_ELIGIBLE))
        assertEquals(V13ContainerRole.TERTIARY_CONTAINER, statusContainer(OverturnStatus.PENDING_DOCS))
        assertEquals(V13ContainerRole.SURFACE_HIGHEST, statusContainer(OverturnStatus.UPHELD))

        assertEquals(V13ContainerRole.ERROR_CONTAINER, urgencyContainer(Urgency.OVERDUE))
        assertEquals(V13ContainerRole.TERTIARY_CONTAINER, urgencyContainer(Urgency.DUE_SOON))
        assertEquals(V13ContainerRole.SECONDARY_CONTAINER, urgencyContainer(Urgency.UPCOMING))
        assertEquals(V13ContainerRole.SURFACE_HIGHEST, urgencyContainer(Urgency.LATER))

        assertEquals(V13ContainerRole.ERROR_CONTAINER, varianceContainer(1))
        assertEquals(V13ContainerRole.SECONDARY_CONTAINER, varianceContainer(0))
        assertEquals(V13ContainerRole.SECONDARY_CONTAINER, varianceContainer(-50))
    }

    @Test
    fun highContrastNeverFallsBackToTheSoftErrorContainer() {
        val plan = v13ContainerPlan(V13ContainerRole.ERROR_CONTAINER, highContrast = true)
        assertTrue(plan.container != V13ContainerRole.ERROR_CONTAINER)
        assertTrue(plan.content != V13ContainerRole.ON_ERROR_CONTAINER)
    }
}
