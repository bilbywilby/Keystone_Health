package com.example.socialmedia.feature.home

import com.example.socialmedia.core.data.remote.PostApiService
import com.example.socialmedia.core.domain.entities.Post
import com.example.socialmedia.core.domain.useases.GetPostsUseCase
import com.example.socialmedia.core.data.remote.RemoteDataSource
import com.example.socialmedia.core.data.local.LocalDataSource
import dagger.hilt.android.lifecycle.HiltViewModel
import hilt.Module
import hilt.Provides
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.launch
import kotlinx.coroutines.stateIn
import javax.inject.Inject
import javax.inject.Scope

@HiltViewModel
class HomeViewModel @Inject constructor(
    private val getPostsUseCase: GetPostsUseCase
) : ViewModel() {

    private val _uiState = homeUiState()
    val uiState = _uiState.stateIn(
        scope = viewModelScope,
        initialValue = homeUiState.Loading,
        timeoutMs = 0
    )

    init {
        launch {
            _uiState.value = homeUiState.Loading
            flow {
                getPostsUseCase.execute(GetPostsUseCase.Params())
                    .collect { posts ->
                        _uiState.value = homeUiState.Content(posts)
                    }.catch { error ->
                        _uiState.value = homeUiState.Error(error)
                    }
        }
    }

    private fun homeUiState(): homeUiState = when {
        // State logic here
    }
}

sealed class homeUiState {
    data class Loading : homeUiState()
    data class Content(val posts: List<Post>) : homeUiState()
    data class Error(val exception: Exception) : homeUiState()
}