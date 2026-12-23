package com.keystone.health

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class ConnectedSmokeTest {
    @Test
    fun appContextPackageMatches() {
        val appContext = InstrumentationRegistry.getInstrumentation().targetContext
        // Debug variants add the ".debug" applicationId suffix.
        assertTrue(appContext.packageName.startsWith("com.keystone.health"))
        assertEquals("ok", AuditPlaceholder.ping())
    }
}
