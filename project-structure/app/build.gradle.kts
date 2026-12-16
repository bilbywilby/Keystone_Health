plugins {
    `kotlin-android`
    id("com.android.application")
}

android {
    compileSdk = 35
    defaultConfig {
        applicationId = "com.example.socialmedia"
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
    implementation(project(":core:ui"))
    implementation(project(":feature:home"))
    implementation(project(":feature:detail"))
    implementation(project(":feature:search"))
    implementation(project(":feature:profile"))

    // Hilt for application-level DI
    implementation("com.google.dagger:hilt-android:2.51")
    kapt("com.google.dagger:hilt-android-compiler:2.51")

    // Material Design
    implementation("androidx.material3:material3")

    // Crashlytics
    implementation("com.google.firebase:firebase-crashlytics-ktx")

    // Testing
    testImplementation("junit:junit:4.13.2")
    testImplementation("mockito-kotlin:mockito-kotlin:5.7.0")
    testImplementation("io.mockk:mockk:1.13.10")
    androidTestImplementation("androidx.test.ext:junit:1.1.5")
    androidTestImplementation("androidx.test.espresso:espresso-core:3.5.1")
    androidTestImplementation("androidx.compose.ui:ui-test-manifest")
}

apply from: "../../../../../../../../../Keystone_Health/project-structure/../../../../../../../../Keystone_Health/project-structure/local.properties"