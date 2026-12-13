plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.keystone.health"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.keystone.health"
        minSdk = 26
        targetSdk = 35
        versionCode = 4
        versionName = "0.2.0-beta.1"
    }

    buildTypes {
        release {
            isMinifyEnabled = false
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlinOptions {
        jvmTarget = "17"
    }
}

dependencies {
    implementation("org.jetbrains.kotlin:kotlin-stdlib:2.0.21")
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20240303")
}
