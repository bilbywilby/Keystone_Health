package com.keystone.health

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class ConnectedSmokeTest {
    @Test
    fun appContextPackageMatches() {
        val appContext = InstrumentationRegistry.getInstrumentation().targetContext
        assertEquals("com.keystone.health", appContext.packageName)
        assertEquals("ok", AuditPlaceholder.ping())
    }
}
