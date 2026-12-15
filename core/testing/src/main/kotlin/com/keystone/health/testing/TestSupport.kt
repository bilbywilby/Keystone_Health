package com.keystone.health.testing

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.TestDispatcher
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import org.junit.rules.TestWatcher
import org.junit.runner.Description
import java.time.Clock
import java.time.Instant
import java.time.ZoneId

/** Replaces Dispatchers.Main for the duration of a JVM unit test. */
@OptIn(ExperimentalCoroutinesApi::class)
class MainDispatcherRule(
    val dispatcher: TestDispatcher = UnconfinedTestDispatcher(),
) : TestWatcher() {
    override fun starting(description: Description) {
        Dispatchers.setMain(dispatcher)
    }

    override fun finished(description: Description) {
        Dispatchers.resetMain()
    }
}

/**
 * A Clock pinned to [instant]. Defaults to the PA time zone so date-based
 * rules resolve the same way they do in production.
 */
fun fixedClock(
    instant: String,
    zone: ZoneId = ZoneId.of("America/New_York"),
): Clock = Clock.fixed(Instant.parse(instant), zone)
