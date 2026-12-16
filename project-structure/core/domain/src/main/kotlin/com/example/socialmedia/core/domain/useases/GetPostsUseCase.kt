package com.example.socialmedia.core.domain.useases

import com.example.socialmedia.core.domain.entities.Post
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow

class GetPostsUseCase(
    private val repository: PostRepository
) : UseCaseFlow<GetPostsParams, List<Post>> {

    data class GetPostsParams(
        val page: Int = 1,
        val pageSize: Int = Constants.DEFAULT_PAGE_SIZE
)

    suspend fun execute(params: GetPostsParams): Flow<List<Post>> = flow {
        emit(repository.getPosts(params.page, params.pageSize))
    }
}

// Repository interface
interface PostRepository {
    suspend fun getPosts(page: Int, pageSize: Int): List<Post>
    suspend fun likePost(postId: String)
    suspend fun unlikePost(postId: String)
    suspend fun addComment(postId: String, comment: String)
}