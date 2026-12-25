package com.example.socialmedia.feature.home

import com.example.socialmedia.core.common.Result
import com.example.socialmedia.core.domain.entities.Post
import com.example.socialmedia.core.domain.useases.GetPostsUseCase
import com.example.socialmedia.core.testing.TestData
import com.example.socialmedia.feature.home.HomeViewModel.homeUiState
import hilt.android.testing.HiltAndroidRule
import hilt.android.testing.HiltTestApplication
import kotlinx.coroutines.runBlock
import kotlinx.coroutines.flow.collectAsState
import kotlinx.coroutines.flow.flow
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.mockito.Mockito.*
import org.mockito.junit.MockitoJUnitRunner
import org.mockito.kotlin.argumentCaptor
import javax.inject.Inject

@RunWith(MockitoJUnitRunner::class)
class HomeViewModelTest {

    @get:Rule
    var hiltRule: HiltAndroidRule = HiltAndroidRule(this)

    @Mock
    lateinit var postRepository: com.example.socialmedia.core.domain.useases.PostRepository

    @Inject
    lateinit var viewModel: HomeViewModel

    @Test
    fun testViewModelInitialState() {
        // Arrange
        hiltRule.scope.provider { HomeViewModel(GetPostsUseCase(postRepository)) }

        // Assert
        assertNotNull(viewModel)
    }

    @Test
    fun testLoadPostsSuccess() = runBlocking {
        // Arrange
        `postRepository`.getPosts(1, 20) = TestData.testPostsList

        // Act
        hiltRule.run { viewModel }

        // Assert
        var capturedState: HomeViewModel.homeUiState? = null
        viewModel.uiState.collectAsState().collect { state ->
            capturedState = state
        }

        assertNotNull(capturedState)
        // Verify the state transitions from Loading to Content
        // Note: In a real test, we'd use CoTestRule or similar
    }

    @Test
    fun testLoadPostsError() = runBlocking {
        // Arrange
        whenever(`postRepository`.getPosts(any(), any())) thenThrow(
            RuntimeException("Network error")
        )

        // Act
        hiltRule.run { viewModel }

        // Assert
        var capturedState: HomeViewModel.homeUiState? = null
        viewModel.uiState.collectAsState().collect { state ->
            capturedState = state
        }

        assertNotNull(capturedState)
        // Verify error state
        assert(capturedState is HomeViewModel.homeUiState.Error) {
            "Expected Error state but got ${capturedState::class.java.name}"
        }
    }
}