pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
    }
}

rootProject.name = "social-media-app"

include(":app")
include(":core:common")
include(":core:ui")
include(":core:domain")
include(":core:data")
include(":core:testing")
include(":feature:home")
include(":feature:detail")
include(":feature:search")
include(":feature:profile")
