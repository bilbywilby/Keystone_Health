plugins {
    `kotlin-stdlib`
}

repositories {
    google()
    mavenCentral()
}

dependencies {
    // Core extensions and utilities
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-core:1.8.1")

    // Hilt shared dependencies
    implementation("com.google.dagger:hilt-android:2.51")
    kapt("com.google.dagger:hilt-android-compiler:2.51")

    // Standard library extensions
    implementation("com.google.guava:guava:32.1.1-android")
}