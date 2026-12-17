package com.keystone.health.ui.audit

import androidx.lifecycle.SavedStateHandle
import java.math.BigDecimal
import java.util.stream.Stream
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runTest
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.extension.RegisterExtension
import org.junit.jupiter.params.ParameterizedTest
import org.junit.jupiter.params.provider.Arguments
import org.junit.jupiter.params.provider.MethodSource

private const val KEY_SELECTED_MODE_INDEX = "audit_selected_mode_index"
private const val KEY_SELECTED_SEVERITY = "audit_selected_severity"
private const val KEY_SELECTED_RATING_AREAS = "audit_selected_rating_areas"
private const val KEY_INSPECTED_LINE_ID = "audit_inspected_line_id"

@OptIn(ExperimentalCoroutinesApi::class)
class AuditInspectorParameterizedSavedStateTest {

    @JvmField
    @RegisterExtension
    val mainDispatcherRule = MainDispatcherRule()

    private data class OpaqueToken(val value: Int)

    private data class RestorationCase(
        val name: String,
        val initialEntries: Map<String, Any?>,
        val expectedModeIndex: Int,
        val expectedSeverity: AuditFlagSeverity,
        val expectedRatingAreas: Set<String>
    )

    private data class RepositoryUpdateCase(
        val name: String,
        val initialEntries: Map<String, Any?>,
        val expectedAreas: Set<String>,
        val expectedSeverity: AuditFlagSeverity,
        val inspectedLineId: String?,
        val mutateLines: (List<ClaimAuditLine>) -> List<ClaimAuditLine>,
        val expectInspectedLinePresentAfterMutation: Boolean
    )

    @ParameterizedTest(name = "[{index}] {0}")
    @MethodSource("restorationEdgeCases")
    fun `restoreUiState sanitizes SavedStateHandle inputs and normalizes on write-back`(
        testCase: RestorationCase
    ) = runTest {
        val fakeRepository = FakeClaimAuditRepository(
            initialLines = SamplePaClaimFixtures.allClaims
        )
        val handle = SavedStateHandle(testCase.initialEntries)
        val viewModel = AuditInspectorViewModel(
            savedStateHandle = handle,
            repository = fakeRepository
        )
        val collectJob = launch { viewModel.feedUiState.collect {} }

        val restoredUi = viewModel.feedUiState.value.uiState
        assertEquals(testCase.expectedModeIndex, restoredUi.selectedModeIndex)
        assertEquals(testCase.expectedSeverity, restoredUi.selectedSeverity)
        assertEquals(testCase.expectedRatingAreas, restoredUi.selectedRatingAreas)

        val expectedFiltered = SamplePaClaimFixtures.allClaims.filter { line ->
            line.ratingArea in testCase.expectedRatingAreas &&
                (testCase.expectedSeverity == AuditFlagSeverity.ALL || line.severity == testCase.expectedSeverity)
        }
        assertEquals(expectedFiltered, viewModel.feedUiState.value.filteredLines)

        // Trigger a subsequent state write and confirm SavedStateHandle normalizes invalid/stale values
        viewModel.toggleHighContrast()
        assertEquals(testCase.expectedModeIndex, handle.get<Int>(KEY_SELECTED_MODE_INDEX))
        assertEquals(testCase.expectedSeverity.name, handle.get<String>(KEY_SELECTED_SEVERITY))

        val persistedAreas = extractRatingAreas(handle.get<Any>(KEY_SELECTED_RATING_AREAS))
        assertEquals(testCase.expectedRatingAreas, persistedAreas)

        // Recreate ViewModel from normalized handle and verify state remains consistent
        val recreatedViewModel = AuditInspectorViewModel(
            savedStateHandle = handle,
            repository = fakeRepository
        )
        val recreateJob = launch { recreatedViewModel.feedUiState.collect {} }

        assertEquals(testCase.expectedModeIndex, recreatedViewModel.feedUiState.value.uiState.selectedModeIndex)
        assertEquals(testCase.expectedSeverity, recreatedViewModel.feedUiState.value.uiState.selectedSeverity)
        assertEquals(testCase.expectedRatingAreas, recreatedViewModel.feedUiState.value.uiState.selectedRatingAreas)
        assertEquals(expectedFiltered, recreatedViewModel.feedUiState.value.filteredLines)

        recreateJob.cancel()
        collectJob.cancel()
    }

    @ParameterizedTest(name = "[{index}] {0}")
    @MethodSource("postRestorationRepositoryCases")
    fun `filteredLines, inspectedLine, and summary stay consistent across post-restoration repository updates`(
        testCase: RepositoryUpdateCase
    ) = runTest {
        val initialLines = SamplePaClaimFixtures.allClaims
        val fakeRepository = FakeClaimAuditRepository(initialLines = initialLines)
        val handle = SavedStateHandle(testCase.initialEntries)
        val viewModel = AuditInspectorViewModel(
            savedStateHandle = handle,
            repository = fakeRepository
        )
        val collectJob = launch { viewModel.feedUiState.collect {} }

        assertFilteredSummaryAndInspected(
            lines = initialLines,
            expectedAreas = testCase.expectedAreas,
            expectedSeverity = testCase.expectedSeverity,
            inspectedLineId = testCase.inspectedLineId,
            state = viewModel.feedUiState.value,
            expectInspectedPresent = testCase.inspectedLineId != null
        )

        val mutatedLines = testCase.mutateLines(initialLines)
        fakeRepository.emitLines(mutatedLines)

        assertFilteredSummaryAndInspected(
            lines = mutatedLines,
            expectedAreas = testCase.expectedAreas,
            expectedSeverity = testCase.expectedSeverity,
            inspectedLineId = testCase.inspectedLineId,
            state = viewModel.feedUiState.value,
            expectInspectedPresent = testCase.expectInspectedLinePresentAfterMutation
        )

        collectJob.cancel()
    }

    private fun assertFilteredSummaryAndInspected(
        lines: List<ClaimAuditLine>,
        expectedAreas: Set<String>,
        expectedSeverity: AuditFlagSeverity,
        inspectedLineId: String?,
        state: AuditInspectorFeedUiState,
        expectInspectedPresent: Boolean
    ) {
        val expectedFiltered = lines.filter { line ->
            line.ratingArea in expectedAreas &&
                (expectedSeverity == AuditFlagSeverity.ALL || line.severity == expectedSeverity)
        }
        val expectedTotalBilled = expectedFiltered.fold(BigDecimal.ZERO) { acc, line ->
            acc.add(line.billedAmount)
        }

        assertEquals(expectedFiltered, state.filteredLines)
        assertEquals(expectedFiltered.size, state.summary.lineCount)
        assertEquals(0, expectedTotalBilled.compareTo(state.summary.totalBilled))

        val expectedInspected = if (expectInspectedPresent && inspectedLineId != null) {
            lines.firstOrNull { it.id == inspectedLineId }
        } else {
            null
        }
        if (expectInspectedPresent) {
            assertEquals(expectedInspected, state.inspectedLine)
        } else {
            assertNull(state.inspectedLine)
        }
    }

    private fun extractRatingAreas(raw: Any?): Set<String> {
        val validPattern = Regex("^RA[1-9]$")
        return when (raw) {
            is Set<*> -> raw.filterIsInstance<String>()
            is Collection<*> -> raw.filterIsInstance<String>()
            is Array<*> -> raw.filterIsInstance<String>()
            else -> emptyList()
        }
            .map { it.trim() }
            .filter { validPattern.matches(it) }
            .toSet()
    }

    companion object {
        private val defaultAreas = setOf("RA5", "RA7", "RA8")
        private val maxModeIndex = DiffViewMode.entries.lastIndex

        @JvmStatic
        fun restorationEdgeCases(): Stream<Arguments> = Stream.of(
            Arguments.of(
                RestorationCase(
                    name = "empty SavedStateHandle defaults",
                    initialEntries = emptyMap(),
                    expectedModeIndex = 0,
                    expectedSeverity = AuditFlagSeverity.ALL,
                    expectedRatingAreas = defaultAreas
                )
            ),
            Arguments.of(
                RestorationCase(
                    name = "negative and out-of-bounds mode index clamping (negative)",
                    initialEntries = mapOf(KEY_SELECTED_MODE_INDEX to -7),
                    expectedModeIndex = 0,
                    expectedSeverity = AuditFlagSeverity.ALL,
                    expectedRatingAreas = defaultAreas
                )
            ),
            Arguments.of(
                RestorationCase(
                    name = "negative and out-of-bounds mode index clamping (high)",
                    initialEntries = mapOf(KEY_SELECTED_MODE_INDEX to (maxModeIndex + 42)),
                    expectedModeIndex = maxModeIndex,
                    expectedSeverity = AuditFlagSeverity.ALL,
                    expectedRatingAreas = defaultAreas
                )
            ),
            Arguments.of(
                RestorationCase(
                    name = "unrecognized severity string falls back to ALL",
                    initialEntries = mapOf(KEY_SELECTED_SEVERITY to "INVALID_SEVERITY"),
                    expectedModeIndex = 0,
                    expectedSeverity = AuditFlagSeverity.ALL,
                    expectedRatingAreas = defaultAreas
                )
            ),
            Arguments.of(
                RestorationCase(
                    name = "empty and blank severity strings fall back to ALL",
                    initialEntries = mapOf(KEY_SELECTED_SEVERITY to "   \t\n "),
                    expectedModeIndex = 0,
                    expectedSeverity = AuditFlagSeverity.ALL,
                    expectedRatingAreas = defaultAreas
                )
            ),
            Arguments.of(
                RestorationCase(
                    name = "omitted rating areas restores defaults",
                    initialEntries = mapOf(
                        KEY_SELECTED_SEVERITY to AuditFlagSeverity.ALL.name,
                        KEY_SELECTED_MODE_INDEX to 0
                    ),
                    expectedModeIndex = 0,
                    expectedSeverity = AuditFlagSeverity.ALL,
                    expectedRatingAreas = defaultAreas
                )
            ),
            Arguments.of(
                RestorationCase(
                    name = "explicit empty rating area set is preserved",
                    initialEntries = mapOf(KEY_SELECTED_RATING_AREAS to emptySet<String>()),
                    expectedModeIndex = 0,
                    expectedSeverity = AuditFlagSeverity.ALL,
                    expectedRatingAreas = emptySet()
                )
            ),
            Arguments.of(
                RestorationCase(
                    name = "blank and malformed strings in rating area collection are filtered",
                    initialEntries = mapOf(
                        KEY_SELECTED_RATING_AREAS to listOf("RA5", "", "   ", "BAD", "ra8", "  RA7  ")
                    ),
                    expectedModeIndex = 0,
                    expectedSeverity = AuditFlagSeverity.ALL,
                    expectedRatingAreas = setOf("RA5", "RA7")
                )
            ),
            Arguments.of(
                RestorationCase(
                    name = "non-String items in heterogeneous rating area collection are ignored",
                    initialEntries = mapOf(
                        KEY_SELECTED_RATING_AREAS to listOf("RA5", 10, 99L, true, null, OpaqueToken(7), "RA8")
                    ),
                    expectedModeIndex = 0,
                    expectedSeverity = AuditFlagSeverity.ALL,
                    expectedRatingAreas = setOf("RA5", "RA8")
                )
            ),
            Arguments.of(
                RestorationCase(
                    name = "non-collection scalars under rating areas fall back to defaults",
                    initialEntries = mapOf(KEY_SELECTED_RATING_AREAS to 12345),
                    expectedModeIndex = 0,
                    expectedSeverity = AuditFlagSeverity.ALL,
                    expectedRatingAreas = defaultAreas
                )
            ),
            Arguments.of(
                RestorationCase(
                    name = "Map stored under rating areas falls back to defaults",
                    initialEntries = mapOf(
                        KEY_SELECTED_RATING_AREAS to mapOf("RA5" to true, "RA8" to false)
                    ),
                    expectedModeIndex = 0,
                    expectedSeverity = AuditFlagSeverity.ALL,
                    expectedRatingAreas = defaultAreas
                )
            ),
            Arguments.of(
                RestorationCase(
                    name = "Array stored under rating areas extracts valid strings",
                    initialEntries = mapOf(
                        KEY_SELECTED_RATING_AREAS to arrayOf<Any?>("RA7", 99, null, "RA5", "NOPE")
                    ),
                    expectedModeIndex = 0,
                    expectedSeverity = AuditFlagSeverity.ALL,
                    expectedRatingAreas = setOf("RA5", "RA7")
                )
            ),
            Arguments.of(
                RestorationCase(
                    name = "JSON array string under rating areas parses valid entries",
                    initialEntries = mapOf(
                        KEY_SELECTED_RATING_AREAS to """["RA5", "RA8", "INVALID", ""]"""
                    ),
                    expectedModeIndex = 0,
                    expectedSeverity = AuditFlagSeverity.ALL,
                    expectedRatingAreas = setOf("RA5", "RA8")
                )
            ),
            Arguments.of(
                RestorationCase(
                    name = "malformed JSON string under rating areas falls back to defaults",
                    initialEntries = mapOf(KEY_SELECTED_RATING_AREAS to """["RA5", RA8"""),
                    expectedModeIndex = 0,
                    expectedSeverity = AuditFlagSeverity.ALL,
                    expectedRatingAreas = defaultAreas
                )
            ),
            Arguments.of(
                RestorationCase(
                    name = "numeric string under rating areas falls back to defaults",
                    initialEntries = mapOf(KEY_SELECTED_RATING_AREAS to "3.14"),
                    expectedModeIndex = 0,
                    expectedSeverity = AuditFlagSeverity.ALL,
                    expectedRatingAreas = defaultAreas
                )
            ),
            Arguments.of(
                RestorationCase(
                    name = "boolean string under rating areas falls back to defaults",
                    initialEntries = mapOf(KEY_SELECTED_RATING_AREAS to "true"),
                    expectedModeIndex = 0,
                    expectedSeverity = AuditFlagSeverity.ALL,
                    expectedRatingAreas = defaultAreas
                )
            ),
            Arguments.of(
                RestorationCase(
                    name = "explicit null under rating areas falls back to defaults",
                    initialEntries = mapOf<String, Any?>(KEY_SELECTED_RATING_AREAS to null),
                    expectedModeIndex = 0,
                    expectedSeverity = AuditFlagSeverity.ALL,
                    expectedRatingAreas = defaultAreas
                )
            )
        )

        @JvmStatic
        fun postRestorationRepositoryCases(): Stream<Arguments> {
            val sampleLines = SamplePaClaimFixtures.allClaims
            val targetLine = sampleLines.first { it.ratingArea == "RA5" }
            val promoteCandidate = sampleLines.firstOrNull {
                it.ratingArea in setOf("RA5", "RA7", "RA8") && it.severity != AuditFlagSeverity.HIGH
            }
            val demoteCandidate = sampleLines.firstOrNull {
                it.ratingArea in setOf("RA5", "RA7", "RA8") && it.severity == AuditFlagSeverity.HIGH
            }
            val outsideAreaLine = sampleLines.firstOrNull {
                it.ratingArea !in setOf("RA5", "RA7", "RA8")
            }

            return Stream.of(
                Arguments.of(
                    RepositoryUpdateCase(
                        name = "inspected line billed amount and area update within restored areas",
                        initialEntries = mapOf(
                            KEY_SELECTED_RATING_AREAS to setOf("RA5", "RA8"),
                            KEY_SELECTED_SEVERITY to AuditFlagSeverity.ALL.name,
                            KEY_INSPECTED_LINE_ID to targetLine.id
                        ),
                        expectedAreas = setOf("RA5", "RA8"),
                        expectedSeverity = AuditFlagSeverity.ALL,
                        inspectedLineId = targetLine.id,
                        mutateLines = { lines ->
                            lines.map { line ->
                                if (line.id == targetLine.id) {
                                    line.copy(
                                        ratingArea = "RA8",
                                        billedAmount = line.billedAmount.add(BigDecimal("85.50"))
                                    )
                                } else {
                                    line
                                }
                            }
                        },
                        expectInspectedLinePresentAfterMutation = true
                    )
                ),
                Arguments.of(
                    RepositoryUpdateCase(
                        name = "inspected line deleted from repository clears inspectedLine",
                        initialEntries = mapOf(
                            KEY_SELECTED_RATING_AREAS to setOf("RA5", "RA8"),
                            KEY_SELECTED_SEVERITY to AuditFlagSeverity.ALL.name,
                            KEY_INSPECTED_LINE_ID to targetLine.id
                        ),
                        expectedAreas = setOf("RA5", "RA8"),
                        expectedSeverity = AuditFlagSeverity.ALL,
                        inspectedLineId = targetLine.id,
                        mutateLines = { lines -> lines.filterNot { it.id == targetLine.id } },
                        expectInspectedLinePresentAfterMutation = false
                    )
                ),
                Arguments.of(
                    RepositoryUpdateCase(
                        name = "inspected line severity promotion and demotion recomputes filteredLines and summary",
                        initialEntries = mapOf(
                            KEY_SELECTED_RATING_AREAS to defaultAreas,
                            KEY_SELECTED_SEVERITY to AuditFlagSeverity.HIGH.name
                        ),
                        expectedAreas = defaultAreas,
                        expectedSeverity = AuditFlagSeverity.HIGH,
                        inspectedLineId = null,
                        mutateLines = { lines ->
                            lines.map { line ->
                                when (line.id) {
                                    promoteCandidate?.id -> line.copy(severity = AuditFlagSeverity.HIGH)
                                    demoteCandidate?.id -> line.copy(severity = AuditFlagSeverity.LOW)
                                    else -> line
                                }
                            }
                        },
                        expectInspectedLinePresentAfterMutation = false
                    )
                ),
                Arguments.of(
                    RepositoryUpdateCase(
                        name = "severity change outside selected rating areas leaves filteredLines and summary unchanged",
                        initialEntries = mapOf(
                            KEY_SELECTED_RATING_AREAS to defaultAreas,
                            KEY_SELECTED_SEVERITY to AuditFlagSeverity.HIGH.name
                        ),
                        expectedAreas = defaultAreas,
                        expectedSeverity = AuditFlagSeverity.HIGH,
                        inspectedLineId = null,
                        mutateLines = { lines ->
                            lines.map { line ->
                                if (outsideAreaLine != null && line.id == outsideAreaLine.id) {
                                    val nextSeverity = if (line.severity == AuditFlagSeverity.HIGH) {
                                        AuditFlagSeverity.LOW
                                    } else {
                                        AuditFlagSeverity.HIGH
                                    }
                                    line.copy(severity = nextSeverity)
                                } else {
                                    line
                                }
                            }
                        },
                        expectInspectedLinePresentAfterMutation = false
                    )
                )
            )
        }
    }
}