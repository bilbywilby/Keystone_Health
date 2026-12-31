package com.keystone.health.ui.audit

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.nio.file.Files
import java.nio.file.Path

class KeystoneCriticalFilesContractTest {
    @Test
    fun criticalOriginFilesRemainPresent() {
        val base = Path.of("../ui")
        assertTrue(Files.isRegularFile(base.resolve("MainActivity.kt")))
        assertTrue(Files.isRegularFile(base.resolve("theme/KeystoneTheme.kt")))
        assertTrue(Files.isRegularFile(base.resolve("audit/ClaimAuditModels.kt")))
        assertTrue(Files.isRegularFile(base.resolve("audit/KeystoneAdaptiveAuditScaffold.kt")))
    }

    @Test
    fun manifestAndThemeRemainOfflineSafe() {
        val theme = Files.readString(Path.of("../ui/theme/KeystoneTheme.kt"))
        val scaffold = Files.readString(Path.of("../ui/audit/KeystoneAdaptiveAuditScaffold.kt"))
        assertTrue(theme.contains("dynamicColor"))
        assertTrue(theme.contains("KeystoneDarkColorScheme"))
        assertTrue(scaffold.contains("DIRECT_BILL"))
        assertTrue(scaffold.contains("ADD_ONS"))
    }

    @Test
    fun claimSchemaRemainsAtExpectedVersion() {
        val models = Files.readString(Path.of("../ui/audit/ClaimAuditModels.kt"))
        assertTrue(models.contains("SCHEMA_VERSION: String = \"1.3\""))
    }
}
