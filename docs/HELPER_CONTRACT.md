# Canonical helper contract

One definition per symbol, no duplicates. Signatures use the canonical
models in `core/data/model` (`ClaimRecord`, `ClaimLineItem`,
`ProviderRecord`, `AppealRecord`, `AppealStep`, `ClaimStage`).

## Claims (`feature/claims`)

| Symbol | Canonical signature |
|---|---|
| `filterClaims` | `fun filterClaims(claims: List<ClaimRecord>, stageFilter: ClaimStage? = null, denialCodeFilter: String? = null, unresolvedOnly: Boolean = false, searchQuery: String = ""): List<ClaimRecord>` |
| `eobBalanceSummary` | `fun eobBalanceSummary(claim: ClaimRecord): EobBalanceSummary` |
| `claimCardStyle` | `fun claimCardStyle(claim: ClaimRecord): ClaimCardStyle` |
| `claimAppealReadiness` | `fun claimAppealReadiness(claim: ClaimRecord, minimumVarianceCents: Long = 2_500L, highReadinessVarianceCents: Long = 50_000L): ClaimAppealReadiness` |
| `claimVarianceMap` | `fun claimVarianceMap(claims: List<ClaimRecord>, includeNegativeVariance: Boolean = false): Map<String, Long>` |

Rules:

- `ClaimRecord.isResolved` is derived from `stage`; never passed in.
- `claimVarianceMap` keys are `claim.id`; duplicate IDs keep the largest
  absolute variance and are reported as a data error by the loader.
- `EobBalanceSummary` keeps a **signed** `unallocatedCents`
  (`allowed - (planPaid + patientResp)`); do not clamp away over-allocation.
- `ClaimCardStyle` has no `showDenialBadge`; `statusBadgeText` is the single
  representation of the denial.

## Appeals (`feature/appeals`)

| Symbol | Canonical signature |
|---|---|
| `appealStepCounts` | `fun appealStepCounts(steps: List<AppealStep>): AppealStepCounts` |
| `appealStepStatusLabel` | `fun appealStepStatusLabel(state: AppealStepState): String` and `fun appealStepStatusLabel(step: AppealStep, stepNumber: Int? = null, totalSteps: Int? = null): String` |
| `advanceAppealStep` | `fun advanceAppealStep(steps: List<AppealStep>, currentDate: LocalDate): AppealStepAdvanceResult` |
| `completeAppealStep` | `fun completeAppealStep(steps: List<AppealStep>, stepId: String, completedDate: LocalDate): AppealStepAdvanceResult` |
| `appealCompletionRatio` | `fun appealCompletionRatio(steps: List<AppealStep>): AppealCompletionProgress` |
| `appealDeadlineStatus` | `fun appealDeadlineStatus(noticeDate: LocalDate, currentDate: LocalDate, filingWindowDays: Long, dueSoonThresholdDays: Long = 14L): AppealDeadlineStatus` |
| `appealStepProgressLabel` | `fun appealStepProgressLabel(counts: AppealStepCounts): String` |
| `appealQueueSummary` | `fun appealQueueSummary(appeals: List<AppealRecord>, currentDate: LocalDate, filingWindowDays: Long, varianceByClaimId: Map<String, Long> = emptyMap(), dueSoonThresholdDays: Long = 14L): AppealQueueSummary` |
| `prioritizeAppeals` | `fun prioritizeAppeals(appeals: List<AppealRecord>, currentDate: LocalDate, filingWindowDays: Long, varianceByClaimId: Map<String, Long> = emptyMap(), includeCompleted: Boolean = false, dueSoonThresholdDays: Long = 14L): List<PrioritizedAppeal>` |

Rules:

- `AppealStepCounts(totalCount, completedCount)` only; `remainingCount` and
  `isAllCompleted` are computed (`totalCount > 0 && remainingCount == 0`).
- `AppealStepState` is exclusive (`PENDING`/`ACTIVE`/`COMPLETED`); there is no
  `active: Boolean` + `completed: Boolean` pair.
- `advanceAppealStep` advances the active step (or the first incomplete one).
  Targeted completion is `completeAppealStep(steps, stepId, completedDate)`,
  not an overloaded `completedStepId` parameter.
- Dates are explicit: `currentDate`/`completedDate` are parameters, never
  `Clock.systemUTC()` defaults, and deadlines use `America/New_York`.
- `filingWindowDays` is required: it comes from versioned
  `PaMedicaidRepository` rules, never a hardcoded 180-day default.
- `currentDate` is required everywhere; no `LocalDate.now()` defaults.
- `appealQueueSummary` counts completed appeals separately and excludes them
  from urgency buckets and variance totals; `prioritizeAppeals` filters them
  unless `includeCompleted` is true and always sorts them last.
- Variance is joined from claims (`varianceByClaimId` keyed by `claimId`),
  not stored on `AppealRecord`.

## Providers (`feature/providers`)

| Symbol | Canonical signature |
|---|---|
| `providerNetworkBadgeText` | `fun providerNetworkBadgeText(provider: ProviderRecord, includeVerificationDate: Boolean = false, asOf: LocalDate? = null): String` |
| `rankProviders` | `fun rankProviders(providers: List<ProviderRecord>, inNetworkOnly: Boolean = false, specialtyFilter: String? = null, countyFilter: String? = null, searchQuery: String = ""): List<RankedProvider>` |

Rules:

- `ProviderRecord.lastVerifiedDate` is `LocalDate?`; `asOf` enables staleness
  labelling (for example "Re-verify (last 2026-12-01)" after 365 days).
- `ProviderRecord.npi` must pass `isValidNpi` (10 digits, Luhn with the
  `80840` prefix). Existing fixtures with placeholder NPIs such as
  `1234567890` must be updated to valid ones (`1234567893`).
- `RankedProvider.matchedSpecialtyFilter` / `matchedCountyFilter` are true
  only when a filter was supplied and matched, not when no filter exists.

## Consent & clipboard (`feature/consent`)

```kotlin
interface ClipboardSink {
    fun writePlainText(text: String, sensitive: Boolean = true)
    fun clear()
}
```

Rules:

- Two operations, so this is a plain `interface`, not a `fun interface`.
- The Android implementation sets `ClipDescription.EXTRA_IS_SENSITIVE` on
  API 33+, uses `clearPrimaryClip()` on API 28+ and an empty clip on 26–27,
  and clears on `ON_STOP`.
- `ConsentRedactionUiState` has one countdown derived from an injected
  `Clock`; no `ClipboardAutoClearTick` event alongside a coroutine timer.
- SAF export is a one-shot effect carrying a URI/stream descriptor, not a
  status string.

## Test infrastructure

```kotlin
class MainDispatcherRule(
    val dispatcher: TestDispatcher = UnconfinedTestDispatcher(),
) : TestWatcher()

fun fixedClock(instant: String): Clock // Clock.fixed(Instant.parse(instant), ZoneOffset.UTC)
```

- `viewModelScope` tests use `runTest` + `runCurrent()` for intermediate
  timer states and `advanceUntilIdle()` only when completion is expected.
- Deadlines for PA users use `America/New_York`, injected as a `Clock`.
