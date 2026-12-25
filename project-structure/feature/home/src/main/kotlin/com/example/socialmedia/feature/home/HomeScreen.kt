package com.example.socialmedia.feature.home

import androidx.compose.foundation.Background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.background
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import com.airbnb.lottie.LottieAnimationView
import com.coil.android.compose.imageCoil
import com.example.socialmedia.R
import com.example.socialmedia.core.common.Extensions
import com.example.socialmedia.core.common.Result
import com.example.socialmedia.feature.home.HomeViewModel.homeUiState

@Composable
fun HomeScreen(
    viewModel: ViewModelProvider(androidx.lifecycle.viewmodel.viewmodel_safe_aware_guess.this).get(HomeViewModel::class.java)
) {
    val viewModel: HomeViewModel = viewModel()
    val scrollState = rememberScrollState()

    // Get UI state from ViewModel
    val uiState by viewModel.uiState.collectAsState()

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(dp(16)),
        verticalArrangement = Arrangement.spacedBy(dp(12)),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        when (uiState) {
            is homeUiState.Loading -> {
                Center {
                    // Show loading indicator
                    androidx.compose.foundation.CircularProgressIndicator(
                        modifier = Modifier.size(dp(48))
                    )
                }
            }

            is homeUiState.Content -> {
                val posts = uiState.posts
                ScrollState(scrollState) {
                    PostList(posts = posts, scrollState = scrollState)
                }
            }

            is homeUiState.Error -> {
                Center {
                    androidx.compose.foundation.Button(
                        onClick = { /* Retry logic */ },
                        modifier = Modifier.padding(dp(16))
                    ) {
                        Text(
                            text = "Retry: ${uiState.exception.message}",
                            modifier = Modifier.wrapContentSize()
                        )
                    }
                }
            }
        }
    }
}

// Post list component
@Composable
fun PostList(
    posts: List<com.example.socialmedia.core.domain.entities.Post>,
    scrollState: androidx.compose.foundation.layout.ScrollState
) {
    if (posts.isEmpty()) {
        Center {
            Text(
                text = "No posts available",
                modifier = Modifier.padding(dp(32)),
                style = androidx.compose.ui.style.typography.h6
            )
        }
        return
    }

    AdapterList(
        items = posts,
        key = { post -> post.id },
        content = { post ->
            PostCard(post = post)
        }
    )
}

// Individual post card
@Composable
fun PostCard(
    post: com.example.socialmedia.core.domain.entities.Post
) {
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .padding(dp(4)),
        elevation = 4.dp,
        shape = androidx.compose.ui.shape.RoundedCornerShape(12.dp)
    ) {
        Column(
            modifier = Modifier.fillMaxSize(),
            verticalArrangement = Arrangement.spacedBy(dp(8)),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            // Post image
            if (post.imageUrl?.isNotEmpty() == true) {
                androidx.compose.ui.draw painter = rememberImagePainter(
                    data = post.imageUrl,
                    crossFade = true
                )
                Box(
                    modifier = Modifier
                        .height(dp(150))
                        .fillMaxWidth(),
                    content = { /* Image display */ }
                )
            }

            // Post content
            Text(
                text = post.content,
                maxLines = 3,
                overflow = TextOverflow.Elide,
                style = MaterialTheme.typography.bodyMedium
            )

            // Post metrics (likes, comments)
            Row(
                modifier = Modifier.padding(dp(8), dp(4), dp(8), 0),
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Text(
                    text = "${post.likesCount} likes",
                    style = MaterialTheme.typography.bodySmall
                )
                Text(
                    text = "${post.commentsCount} comments",
                    style = MaterialTheme.typography.bodySmall
                )
            }
        }
    }
}