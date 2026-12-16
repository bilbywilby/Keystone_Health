plugins {
    `kotlin-android`
    id("com.android.library")
    id("org.jetbrains.kotlin.android")
}

android {
    compileSdk = 35
    defaultConfig {
        minSdk = 24
        targetSdk = 35
        versionCode = 1
        versionName = "1.0"
    }

    buildFeatures {
        compose = true
    }

    composeOptions {
        kotlinCompilerExtensionVersion = "1.7.2"
    }

    kotlinOptions {
        jvmTarget = "17"
    }
}

dependencies {
    // Core modules
    implementation(project(":core:domain"))
    implementation(project(":core:ui"))

    // App-level dependencies
    implementation("androidx.lifecycle:lifecycle-viewmodel-ktx")
    implementation("androidx.lifecycle:lifecycle-livedata-ktx")
    implementation("androidx.activity:activity-ktx")

    // Hilt for DI
    implementation("com.google.dagger:hilt-android:2.51")
    kapt("com.google.dagger:hilt-android-compiler:2.51")

    // Coil for image loading
    implementation("io.coil-3k:coil:3.0.0")

    // Material Design
    implementation("androidx.material3:material3")

    // Testing
    testImplementation("junit:junit:4.13.2")
    testImplementation("mockito-kotlin:mockito-kotlin:5.7.0")
    testImplementation("io.mockk:mockk:1.13.10")
    testImplementation("androidx.test.ext:junit:1.1.5")
    testImplementation("androidx.compose.ui:ui-test-junit4")

    // Activity/Fragment
    implementation("androidx.activity:activity-ktx")
    implementation("androidx.fragment:fragment-ktx")
}