package com.keystone.health.ui.v13

// Integrity & FOSS sheet models: offline verification status of the local
// database and manifest, bundle/dataset version dates, and FOSS build/license
// metadata. Pure Kotlin/JDK - no Compose, Android or SQLite handles.

enum class IntegrityStatus(val labelEn: String, val labelEs: String) {
    VERIFIED("Verified", "Verificado"),
    STALE("Stale", "Desactualizado"),
    UNKNOWN("Unknown", "Desconocido");

    fun label(language: V13Language): String = localized(labelEn, labelEs, language)
}

data class FossBuildMetadata(
    val appName: String,
    val versionName: String,
    val buildType: String,
    val commitLabel: String,
    val licenseName: String,
    val licenseUrl: String,
    val repositoryUrl: String
) {
    init {
        require(appName.isNotBlank()) { "appName must not be blank" }
        require(versionName.isNotBlank()) { "versionName must not be blank" }
        require(licenseName.isNotBlank()) { "licenseName must not be blank" }
        require(licenseUrl.startsWith("https://")) { "licenseUrl must be https" }
        require(repositoryUrl.startsWith("https://")) { "repositoryUrl must be https" }
    }
}

data class BundleVersionInfo(
    val rulePackVersion: String,
    val datasetDateIso: String,
    val bundleBuiltIso: String,
    val manifestVerifiedIso: String?
) {
    init {
        require(rulePackVersion.isNotBlank()) { "rulePackVersion must not be blank" }
        require(validIsoDate(datasetDateIso)) { "datasetDateIso must be yyyy-MM-dd" }
        require(validIsoDate(bundleBuiltIso)) { "bundleBuiltIso must be yyyy-MM-dd" }
        require(manifestVerifiedIso == null || validIsoDate(manifestVerifiedIso)) {
            "manifestVerifiedIso must be yyyy-MM-dd when present"
        }
    }
}

data class IntegrityFossState(
    val manifestStatus: IntegrityStatus,
    val manifestDigestHex: String,
    val databaseStatus: IntegrityStatus,
    val databaseClaimCount: Int,
    val bundle: BundleVersionInfo,
    val foss: FossBuildMetadata
) {
    init {
        require(manifestDigestHex.matches(Regex("^[0-9a-f]{64}$"))) {
            "manifestDigestHex must be lowercase SHA-256 hex"
        }
        require(databaseClaimCount >= 0) { "databaseClaimCount must be non-negative" }
    }
}

const val DATASET_STALE_AFTER_DAYS: Long = 180

/**
 * Age-based freshness of the dataset as of a chosen date: unknown when the
 * date is invalid or before the dataset, stale past [staleAfterDays], else
 * verified.
 */
fun freshnessStatus(
    asOfIso: String,
    datasetIso: String,
    staleAfterDays: Long = DATASET_STALE_AFTER_DAYS
): IntegrityStatus {
    if (!validIsoDate(asOfIso) || !validIsoDate(datasetIso)) return IntegrityStatus.UNKNOWN
    val age = daysUntil(asOfIso, datasetIso)
    return when {
        age < 0 -> IntegrityStatus.UNKNOWN
        age > staleAfterDays -> IntegrityStatus.STALE
        else -> IntegrityStatus.VERIFIED
    }
}

/** Maps a manifest check to the pill shown in the sheet. */
fun manifestStatus(check: ManifestCheck?): IntegrityStatus = when {
    check == null -> IntegrityStatus.UNKNOWN
    check.matches -> IntegrityStatus.VERIFIED
    else -> IntegrityStatus.STALE
}
