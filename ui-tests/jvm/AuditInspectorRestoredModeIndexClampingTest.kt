
@OptIn(ExperimentalCoroutinesApi::class)
class AuditInspectorRestoredModeIndexClampingTest {

    @JvmField
    @RegisterExtension
    val mainDispatcherRule = MainDispatcherRule()

    @Test
    fun `restoreUiState clamps negative and out-of-bounds pre-populated selectedModeIndex`() = runTest {
        val minIndex = 0
        val maxIndex = DiffViewMode.entries.lastIndex
        val fakeRepository = FakeClaimAuditRepository(
            initialLines = SamplePaClaimFixtures.allClaims
        )

        // 1. Pre-populate a negative index in SavedStateHandle before constructing ViewModel
        val negativeHandle = SavedStateHandle(
            mapOf(TEST_KEY_SELECTED_MODE_INDEX to -4)
        )
        val negativeViewModel = AuditInspectorViewModel(
            savedStateHandle = negativeHandle,
            repository = fakeRepository
        )
        val negativeJob = launch { negativeViewModel.feedUiState.collect {} }

        assertEquals(minIndex, negativeViewModel.feedUiState.value.uiState.selectedModeIndex)
        negativeJob.cancel()

        // 2. Pre-populate an above-range index in SavedStateHandle before constructing ViewModel
        val highHandle = SavedStateHandle(
            mapOf(TEST_KEY_SELECTED_MODE_INDEX to (maxIndex + 99))
        )
        val highViewModel = AuditInspectorViewModel(
            savedStateHandle = highHandle,
            repository = fakeRepository
        )
        val highJob = launch { highViewModel.feedUiState.collect {} }

        assertEquals(maxIndex, highViewModel.feedUiState.value.uiState.selectedModeIndex)

        // Confirm persisting a subsequent unrelated toggle writes the clamped index back to SavedStateHandle
        highViewModel.toggleHighContrast()
        assertEquals(maxIndex, highHandle.get<Int>(TEST_KEY_SELECTED_MODE_INDEX))
        assertEquals(maxIndex, highViewModel.feedUiState.value.uiState.selectedModeIndex)

        highJob.cancel()
    }
}
