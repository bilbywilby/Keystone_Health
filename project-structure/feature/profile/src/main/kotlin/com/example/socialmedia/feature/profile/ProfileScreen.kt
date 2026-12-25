package com.example.socialmedia.feature.profile

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Icon
import androidx.compose.material3.TextButton
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import com.example.socialmedia.R
import com.example.socialmedia.core.common.Extensions
import com.example.socialmedia.core.domain.entities.User

@Composable
fun ProfileScreen(
    onBack: () -> Unit,
    user: User? = null
) {
    val currentUser = user ?: User(
        id = "current_user",
        username = "current_user",
        displayName = "Current User",
        avatarUrl = null,
        bio = null,
        isVerified = false
    )

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        // User avatar
        Box(
            modifier = Modifier
                .width(dp(100))
                .height(dp(100))
                .padding(dp(16), 0, dp(16), 0),
            content = {
                if (currentUser.avatarUrl?.isNotEmpty() == true) {
                    // In a real app, load from Coil or similar
                    Box(
                        modifier = Modifier.fillMaxSize(),
                        color = MaterialTheme.colors.primary
                    )
                } else {
                    Icon(
                        imageVector = androidx.compose.ui.vector Icons.Default.Person,
                        contentDescription = currentUser.displayName,
                        modifier = Modifier.fillMaxSize(),
                        tint = MaterialTheme.colors.onPrimary
                    )
                }
            }
        )

        // User info
        Column(
            modifier = Modifier.fillMaxWidth(),
            verticalArrangement = Arrangement.Center,
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Text(
                text = currentUser.displayName ?: "User",
                style = MaterialTheme.typography.h5,
                modifier = Modifier.padding(dp(8), 0)
            )

            Text(
                text = currentUser.username ?: "",
                style = MaterialTheme.typography.bodyMedium,
                modifier = Modifier.padding(dp(4), 0)
            )

            if (currentUser.bio?.isNotEmpty() == true) {
                Text(
                    text = currentUser.bio,
                    style = MaterialTheme.typography.bodySmall,
                    maxLines = 2,
                    overflow = TextOverflow.Elide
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

                // Edit profile button
                if (currentUser.isVerified) {
                    Text(
                        text = "Verified",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colors.secondary
                    )
                }
            }
        }
    }
}