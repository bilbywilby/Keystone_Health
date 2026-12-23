# Keystone Health v1.2.0: Release Notes and Method Notes

**Bilbywilby**
December 23, 2026

Keystone Health is an open-source, privacy-first toolkit for Pennsylvania health insurance patients (Bilbywilby, 2026). Version 1.2.0 adds ten Material 3 research and audit add-ons, completes the Gradle 9 toolchain migration, and makes the full on-device instrumentation suite pass. This document summarizes the release, states the primary sources behind each statutory rule, and derives every calculation the audit engine performs.

## 1. What Changed in v1.2.0

The v13 hub now hosts ten add-ons: Rate Filing Explorer, Hospital Price Transparency (MRF) Lookup, Findings Triage Inbox, No Surprises Act IDR Navigator, FAP Policy Atlas, Case Timeline Loom, Research Notebook, Compliance Radar, Outcome Analytics, and Payer Complaint Tracker.

The Android build was migrated from Gradle 8.9 and Android Gradle Plugin (AGP) 8.7.3 to Gradle 9.9.4 and AGP 9.5.0 (Android Developers, 2026; Gradle, 2026). Chaquopy was upgraded from 15.0.1 to 17.2.0 (Chaquopy, 2026). The app version became 1.2.0 (version code 4).

## 2. Verification Evidence

| Gate | Command | Result |
| --- | --- | --- |
| JVM unit tests | `./gradlew :app:testDebugUnitTest` | 321 tests, 0 failures |
| Instrumentation | `./gradlew :app:connectedDebugAndroidTest` | 43 tests, 0 failures |
| Python | `python3 -m pytest -q tests` | 209 passed |
| Manifest | `python3 scripts/verify_manifest.py .` | 4,249 files verified |

## 3. Statutory Foundations

The audit engine applies rules drawn from the following primary sources:

- Pennsylvania contract limitations: 42 Pa.C.S. § 5525(a) (Commonwealth of Pennsylvania, 1976).
- Financial assistance and extraordinary collection actions: 26 U.S.C. § 501(r) (Internal Revenue Service, 2026).
- Surprise billing protections: 42 U.S.C. § 300gg-111 and 45 C.F.R. § 149.410 (Centers for Medicare & Medicaid Services, 2026).
- Fair debt collection practices: 15 U.S.C. § 1692 et seq. (Consumer Financial Protection Bureau, 2026).
- Pennsylvania debt collection: 73 P.S. § 2270.4 (Pennsylvania General Assembly, 2008).

## 4. Calculations and Derivations

### 4.1 PII pseudonymization

A patient identifier `x` is normalized to NFKC form, stripped, and encoded as UTF-8. The token is

    T(x) = "hmac256:" || hex(HMAC-SHA256(K, x'))[0..24)

where `K` is a 32-byte-or-longer secret and `x'` is the normalized value (Krawczyk et al., 1997). Derivation: HMAC is

    HMAC(K, m) = H((K' ⊕ opad) || H((K' ⊕ ipad) || m))

with `K'` the key padded to the hash block size (64 bytes for SHA-256) and `H` the SHA-256 compression function (National Institute of Standards and Technology, 2015). Truncating to 24 hexadecimal characters keeps 96 bits of the digest, which preserves cross-record joinability without storing reversible identifiers. The same input, field name, and key always produce the same token.

### 4.2 Variance percentage

For a billed amount `b` and a benchmark `q` (in exact decimal units),

    v = 100 × (b − q) / q

The engine quantizes `v` to two decimal places with round-half-up:

    v̂ = ⌊100·v + 1/2⌋ / 100

Derivation: writing `v = m + r` with integer `m` and `0 ≤ r < 1` hundredths, rounding half up yields `m` when `r < 0.5` and `m + 1` otherwise, which equals `⌊v + 0.5⌋` in hundredths. Binary floating point is never used: amounts are integers in cents or decimal strings, and a value with more than two decimal places is rejected rather than silently rounded (Bilbywilby, 2026).

### 4.3 Variance tiers

The tier is a step function of `v`:

    tier(v) =
        pass                    if v < 15
        potential_audit         if 15 ≤ v ≤ 40
        critical_overcharge     if v > 40

These bands partition the real line, so every variance maps to exactly one tier. Tiers describe pricing variance only; they do not adjudicate a legal violation, and every record carries `legal_adjudication_status = "unadjudicated_variance_only"`.

### 4.3.1 Worked example

Take `b = 150.00` and `q = 100.00`. Then `v = 100 × 50 / 100 = 50.00`, so `v̂ = 50.00` and the tier is `critical_overcharge` because `50 > 40`.

### 4.4 Cost-share delta and significance

For two scenarios A and B with patient-share amounts `sA` and `sB` (integer cents),

    Δ = sB − sA

A comparison is significant when

    |Δbilled| + |Δallowed| + |Δshare| > 0   or   deadlineDelta ≠ 0

Derivation: deltas are computed line by line and summed. Since cents are integers, `Δ = 0` exactly when every line is unchanged, so no tolerance is needed. This is why the engine can state "no change" without a floating-point epsilon.

### 4.5 Federal poverty level percentage

For annual income `i` (cents) and a household of size `n`,

    fpl(i, n) = 100 × i / G(n),      G(n) = 1,565,000 + 550,000 × (n − 1) cents

The guidelines `G(n)` are illustrative placeholders, not the official HHS tables. `fpl` is rounded half-up to two decimals. Eligibility uses the thresholds `fpl ≤ 200` (likely eligible), `200 < fpl ≤ 400` (possible), and `fpl > 400` (less likely), with discount bands of 100%, 75%, and 50% respectively.

### 4.6 Small-cell suppression

Public marts suppress counts whenever the number of records `n` satisfies `n < 5`. Derivation: with a threshold `k = 5`, publishing an aggregate over fewer than `k` individuals risks re-identification when combined with auxiliary data; suppressing the cell keeps each published cell attributable to at least `k` records. When suppressed, the mart reports `small_cell_suppressed: true` and empty count maps.

## 5. Reproducibility

Every gate above runs offline on the phone. The release manifest `MANIFEST.sha256` records the SHA-256 digest of each tracked file, and the pre-push hook verifies the whole tree before anything leaves the device.

## References

Android Developers. (2026). *Android Gradle plugin release notes*. https://developer.android.com/build/releases/gradle-plugin

Bilbywilby. (2026). *Keystone Health* [Computer software]. GitHub. https://github.com/bilbywilby/Keystone_Health

Centers for Medicare & Medicaid Services. (2026). *Requirements related to surprise billing* (45 C.F.R. § 149.410). eCFR. https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-B/part-149

Chaquopy. (2026). *Chaquopy: Python for Android* (Version 17.2.0). https://chaquo.com/chaquopy/

Commonwealth of Pennsylvania. (1976). *42 Pa.C.S. § 5525: Four year limitation*. Pennsylvania General Assembly. https://www.legis.state.pa.us/cfdocs/legis/LI/uconsCheck.cfm?txtType=HTM&yr=1976&sessInd=0&smthLwInd=0

Consumer Financial Protection Bureau. (2026). *Fair Debt Collection Practices Act* (15 U.S.C. § 1692 et seq.). https://www.consumerfinance.gov/rules-policy/regulations/1006/

Gradle. (2026). *Gradle 9.9.4 release notes*. https://docs.gradle.org/9.9.4/release-notes.html

Internal Revenue Service. (2026). *Section 501(r): Requirements for 501(c)(3) hospitals*. https://www.irs.gov/charities-non-profits/charitable-organizations/requirements-for-501c3-hospitals-under-the-affordable-care-act

Krawczyk, H., Bellare, M., & Canetti, R. (1997). *HMAC: Keyed-hashing for message authentication* (RFC 2104). Internet Engineering Task Force. https://www.rfc-editor.org/rfc/rfc2104

National Institute of Standards and Technology. (2015). *Secure hash standard (SHS)* (FIPS 180-4). U.S. Department of Commerce. https://nvlpubs.nist.gov/nistpubs/FIPS/NIST.FIPS.180-4.pdf

Pennsylvania General Assembly. (2008). *Fair Credit Extension Uniformity Act* (73 P.S. § 2270.4). https://www.legis.state.pa.us/cfdocs/legis/LI/uconsCheck.cfm?txtType=HTM&yr=2008&sessInd=0&smthLwInd=0

---

*Informational only; not legal or medical advice.*
