package com.example.socialmedia.core.domain.entities

import kotlinx.serialization.Serializable

@Serializable
data class Post(
    val id: String,
    val authorId: String,
    val content: String,
    val imageUrl: String?,
    val createdAt: Long,
    val likesCount: Int,
    val commentsCount: Int,
    val isLikedByUser: Boolean = false
) : Serializable