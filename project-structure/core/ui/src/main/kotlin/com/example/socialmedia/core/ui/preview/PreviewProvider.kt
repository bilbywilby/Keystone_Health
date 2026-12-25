package com.example.socialmedia.core.ui.preview

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.runtime.Composable
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.size
import androidx.junit.runner.RunWith
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.example.socialmedia.R
import com.example.socialmedia.feature.home.HomeScreen
import com.example.socialmedia.feature.search.SearchScreen
import com.example.socialmedia.feature.detail.DetailScreen
import com.example.socialmedia.feature.profile.ProfileScreen
import com.example.socialmedia.core.ui.theme.MyAppTheme

@RunWith(AndroidJUnit4::class)
object PreviewProvider {

    @Preview(
        name = "Home Preview",
        apiLevel = 33,
        androidxTest = true
    )
    @Composable
    fun HomePreview() {
        MyAppTheme {
            HomeScreen(
                viewModel = androidx.lifecycle.viewmodel.compose.viewModel(
                    factory = androidx.lifecycle.viewmodel.named("HomeViewModelFactory")
                )
            )
        }
    }

    @Preview(
        name = "Search Preview",
        apiLevel = 33,
        androidxTest = true
    )
    @Composable
    fun SearchPreview() {
        MyAppTheme {
            androidx.compose.material3.MaterialTheme {
                SearchScreen(
                    onSearch = { query -> /* Handle search */ },
                    onBack = { /* Handle back */ }
                )
            }
        }
    }

    @Preview(
        name = "Profile Preview",
        apiLevel = 33,
        androidxTest = true
    )
    @Composable
    fun ProfilePreview() {
        MyAppTheme {
            androidx.compose.material3.MaterialTheme {
                ProfileScreen(
                    onBack = { /* Handle back */ }
                )
            }
        }
    }

    @Preview(
        name = "Detail Preview",
        apiLevel = 33,
        androidxTest = true
    )
    @Composable
    fun DetailPreview() {
        MyAppTheme {
            androidx.compose.material3.MaterialTheme {
                DetailScreen(
                    postId = "sample_post_id",
                    onBack = { /* Handle back */ }
                )
            }
        }
    }
}