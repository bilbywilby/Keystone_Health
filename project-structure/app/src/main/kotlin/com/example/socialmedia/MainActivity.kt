package com.example.socialmedia

import androidx.activity.OnBackPressedCallback
import androidx.appcompat.app.AppCompatActivity
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.platform.setContent
import androidx.navigation.NavController
import androidx.navigation.compose.ComposeNavigator
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.lifecycle.viewmodel.compose.viewModelStoreOwner
import com.example.socialmedia.feature.home.HomeScreen
import com.example.socialmedia.feature.detail.DetailScreen
import com.example.socialmedia.feature.search.SearchScreen
import com.example.socialmedia.feature.profile.ProfileScreen
import dagger.hilt.android.AndroidEntryPoint
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.launchIn
import kotlinx.coroutines.lifecyclecopei

@AndroidEntryPoint
class MainActivity : AppCompatActivity() {

    private lateinit var navController: NavController

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        // Add back pressed callback
        val onBackPressedCallback = object : OnBackPressedCallback(true) {
            handle {
                // Handle back press - navigate up or exit
                if (!navController.popBackStack()) {
                    finish()
                }
            }
        }
        addOnBackPressedCallback(onBackPressedCallback)

        setContent {
            SocialMediaApp()
        }

        // Initialize nav controller after setContent
        navController = rememberNavController(
            startDestination = "home"
        )
    }
}

// App composable with Navigation
@Composable
fun SocialMediaApp() {
    val navController = rememberNavController(
        startDestination = "home"
    )

    NavHost(
        navController = navController,
        startDestination = "home",
        modifier = Modifier.fillMaxSize()
    ) {
        // Home destination
        composable("home") {
            HomeScreen(
                viewModel = hiltViewModel()
            )
        }

        // Detail destination
        composable("detail/{postId}") { backStackEntry ->
            val postId = backStackEntry.arguments?.getString("postId") ?: ""
            DetailScreen(
                postId = postId,
                onBack = { navController.popBackStack() }
            )
        }

        // Search destination
        composable("search") {
            SearchScreen(
                onSearch = { query ->
                    // Handle search navigation
                },
                onBack = { navController.popBack_stack() }
            )
        }

        // Profile destination
        composable("profile") {
            ProfileScreen(
                onBack = { navController.popBack_stack() }
            )
        }
    }
}