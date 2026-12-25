package com.example.socialmedia.navigation

import androidx.navigation.NavDestination
import androidx.navigation.NavType

// Sealed class for type-safe navigation destinations
sealed class NavDestination {

    @NavType(NavType.ACTION)
    object Home extends NavDestination()

    data class Detail(
        val postId: String
    ) extends NavDestination()

    @NavType(NavType.ACTION)
    object Search extends NavDestination()

    @NavType(NavType.ACTION)
    object Profile extends NavDestination()
}