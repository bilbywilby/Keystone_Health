package com.example.socialmedia.core.testing

import com.example.socialmedia.core.domain.entities.Post
import com.example.socialmedia.core.domain.entities.User

// Test data fixtures
object TestData {
    // Sample user
    val testUser: User = User(
        id = "user_1",
        username = "testuser",
        email = "test@example.com",
        displayName = "Test User",
        avatarUrl = "https://example.com/avatar.jpg",
        bio = "Just a test user",
        isVerified = true
    )

    // Sample posts
    val testPost1: Post = Post(
        id = "post_1",
        authorId = "user_1",
        content = "Hello, this is my first post!",
        imageUrl = "https://example.com/post1.jpg",
        createdAt = System.currentTimeMillis() / 1000,
        likesCount = 15,
        commentsCount = 3,
        isLikedByUser = true
    )

    val testPost2: Post = Post(
        id = "post_2",
        authorId = "user_1",
        content = "Another great post about testing!",
        imageUrl = null,
        createdAt = System.currentTimeMillis() / 1000 - 3600,
        likesCount = 8,
        commentsCount = 1,
        isLikedByUser = false
    )

    // Sample list of posts
    val testPostsList: List<Post> = listOf(testPost1, testPost2)

    // Fake repository
    val fakePostRepository = object : com.example.socialmedia.core.domain.useases.PostRepository {
        override suspend fun getPosts(page: Int, pageSize: Int): List<Post> = testPostsList

        override suspend fun likePost(postId: String) {}

        override suspend fun unlikePost(postId: String) {}

        override suspend fun addComment(postId: String, comment: String) {}
    }
}