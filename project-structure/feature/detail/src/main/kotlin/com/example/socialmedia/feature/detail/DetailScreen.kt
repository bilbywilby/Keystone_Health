package com.example.socialmedia.feature.detail

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.example.socialmedia.R
import com.example.socialmedia.core.common.Extensions
import com.example.socialmedia.core.domain.entities.Post

@Composable
fun DetailScreen(
    postId: String,
    onBack: () -> Unit
) {
    // In a real app, this would receive a Post via viewModel or arguments
    // For now, show a placeholder with the post ID
    var post by remember { mutableStateOf<com.example.socialmedia.core.domain.entities.Post?>(null) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        // Post placeholder
        Card(
            modifier = Modifier.fillMaxWidth(),
            elevation = 8.dp,
            shape = MaterialTheme.shapes.large
        ) {
            Column(
                modifier = Modifier.fillMaxSize(),
                verticalArrangement = Arrangement.Center,
                horizontalAlignment = Alignment.CenterHorizontally
            ) {
                Text(
                    text = "Post ID: $postId",
                    style = MaterialTheme.typography.h6,
                    modifier = Modifier.padding(dp(24))
                )

                if (post != null) {
                    Text(
                        text = "Content: ${post.content}",
                        modifier = Modifier.padding(dp(16))
                    )

                    // Post image if available
                    if (post.imageUrl?.isNotEmpty() == true) {
                        Box(
                            modifier = Modifier
                                .width(dp(200))
                                .height(dp(200))
                                .padding(dp(8)),
                            content = {
                                // Image placeholder
                                Box(
                                    modifier = Modifier.fillMaxSize(),
                                    color = MaterialTheme.colors.primary
                                )
                            }
                        )
                    }

                    // Action buttons
                    Row(
                        modifier = Modifier.padding(dp(16)),
                        horizontalArrangement = Arrangement.SpaceBetween,
                    ) {
                        MaterialTheme.button(onClick = onBack) {
                            Text("Back")
                        }

                        // Like/Comment actions would go here
                    }
                }
            }
        }
    }
}