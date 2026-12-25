package com.example.socialmedia.core.domain.useases

import kotlinx.coroutines.flow.Flow

// Base use case class
abstract class UseCase<In, Out> {
    abstract suspend fun execute(params: In): Out
}

// Use case with Flow output
abstract class UseCaseFlow<In, Out> {
    abstract suspend fun execute(params: In): Flow<Out>
}