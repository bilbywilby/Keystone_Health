package com.example.socialmedia.core.domain.entities

import kotlinx.serialization.Serializable

@Serializable
data class User(
    val id: String,
    val username: String,
    val email: String?,
    val displayName: String?,
    val avatarUrl: String?,
    val bio: String?,
    val isVerified: Boolean = false,
    val followerCount: Int = 0,
    val followingCount: Int = 0
) : Serializable