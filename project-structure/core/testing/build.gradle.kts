plugins {
    `kotlin-stdlib`
}

repositories {
    google()
    mavenCentral()
}

dependencies {
    // JUnit 5
    testImplementation("junit:junit:4.13.2")

    // Mockito and MockK
    testImplementation("org.mockito.kotlin:mockito-kotlin:5.7.0")
    testImplementation("io.mockk:mockk:1.13.10")

    // AndroidX Test
    testImplementation("androidx.test.ext:junit:1.1.5")

    // Compose UI testing
    testImplementation("androidx.compose.ui:ui-test-junit4")

    // Coroutines testing
    testImplementation("org.jetbrains.kotlinx:kotlinx-coroutines-test:1.8.1")

    // Turbine for Flow testing
    testImplementation("app.cash.turbine:turbine:1.0.0")

    // Standard library extensions
    testImplementation("com.google.guava:guava:32.1.1-android")
}