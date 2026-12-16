plugins {
    id("com.android.application") version "9.1.0" apply true
    id("org.jetbrains.kotlin.android") version "2.3.20" apply true
    id("org.jetbrains.kotlin.kapt") version "2.3.20"
    id("com.google.d.gms") version "4.4.1" apply false
    id("com.google.firebase.crashlytics") version "3.0.1" apply false
}

android {
    namespace "com.example.socialmedia"
    compileSdk = 35
    defaultConfig {
        applicationId = "com.example.socialmedia"
        minSdk = 24
        targetSdk = 35
        versionCode = 1
        versionName = "1.0"
        // Enable Jetpack Compose compiler optimization
        vectorDrawables {
            useSupportLibrary = true
        }
    }

    buildFeatures {
        compose = true
    }

    composeOptions {
        kotlinCompilerExtensionVersion = "1.7.2"
    }

    kotlinOptions {
        jvmTarget = "17"
        freeCompilerOptions {
            // Incremental annotation processing
            emitUsed = true
        }
    }

    sourceSets {
        main {
            // Compose source sets are automatically added by the BOM
        }

        // Add unit test source set
        test {
            // Unit test configuration
        }
    }
}

dependencies {
    // Material 3 UI components
    implementation("androidx.material3:material3")
    // Compose BOM managed by platform
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.ui:ui-unit-test")
    implementation("androidx.compose.ui:ui-test-junit4")
    implementation("androidx.compose.foundation:foundation")
    implementation("androidx.compose.foundation:foundation-layout")
    implementation("androidx.compose.material3:material3-windowsizeclass")
    implementation("androidx.compose.runtime:runtime-livedata")
    implementation("androidx.compose.runtime:runtime-rxjava2")
    implementation("androidx.compose.runtime:runtime-rxjava3")
    implementation("androidx.compose.ui:ui-tooling-preview")

    // AndroidX lifecycle and runtime
    implementation("androidx.lifecycle:lifecycle-runtime-ktx")
    implementation("androidx.lifecycle:lifecycle-viewmodel-ktx")
    implementation("androidx.lifecycle:lifecycle-livedata-ktx")
    implementation("androidx.activity:activity-ktx")
    implementation("androidx.fragment:fragment-ktx")

    // Retrofit and OkHttp for networking
    implementation("com.squareup.retrofit2:retrofit:2.11.0")
    implementation("com.squareup.retrofit2:converter-moshi:2.11.0")
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    implementation("com.squareup.okhttp3:logging-interceptor:4.12.0")

    // Coil for image loading
    implementation("io.coil-3k:coil:3.0.0")
    implementation("io.coil-3k:coil-gif:3.0.0")

    // Hilt for dependency injection
    implementation("com.google.dagger:hilt-android:2.51")
    kapt("com.google.dagger:hilt-android-compiler:2.51")

    // WorkManager for background tasks
    implementation("androidx.work:work-runtime-ktx:2.9.0")

    // Room database with KSP
    ksp("androidx.room:room-ktx:2.6.1")
    implementation("androidx.room:room-rxjava2:2.6.1")
    implementation("androidx.room:room-rxjava3:2.6.1")

    // Coroutines and flow
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1")
    implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.4.0")

    // Testing dependencies
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.mockito.kotlin:mockito-kotlin:5.7.0")
    testImplementation("io.mockk:mockk:1.13.10")
    testImplementation("androidx.test.ext:junit:1.1.5")
    testImplementation("androidx.compose.ui:ui-test-junit4")

    // AndroidX UI testing
    androidTestImplementation("androidx.test.ext:junit:1.1.5")
    androidTestImplementation("androidx.test.espresso:espresso-core:3.5.1")
    androidTestImplementation("androidx.compose.ui:ui-test-manifest")

    // Firebase
    implementation("com.google.firebase:firebase-analytics-ktx")
    implementation("com.google.firebase:firebase-crashlytics-ktx")

    // Added after sync
    addAfterLink { config -> config.withDependency("com.google.gms:google-services:4.4.1") }
}