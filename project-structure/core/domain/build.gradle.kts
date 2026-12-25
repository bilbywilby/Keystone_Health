plugins {
    `kotlin-stdlib`
}

repositories {
    google()
    mavenCentral()
}

dependencies {
    // Core utilites
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-core:1.8.1")

    // Standard library
    implementation("com.google.guava:guava:32.1.1-android")
}