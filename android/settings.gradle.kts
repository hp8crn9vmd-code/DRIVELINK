pluginManagement {
    repositories {
        google()
        val central = mavenCentral()
        gradlePluginPortal()
        // The audited Kotlin marker must not fall back to a different POM.
        // A Central outage must fail closed; keep strict verification unchanged.
        exclusiveContent {
            forRepositories(central)
            filter {
                includeModule("org.jetbrains.kotlin.android", "org.jetbrains.kotlin.android.gradle.plugin")
            }
        }
    }
}
// Precaution for GHSA-r937-wjx7-w2jp: do not consume Gradle task output caches.
check(!gradle.startParameter.isBuildCacheEnabled) {
    "DRIVELINK: build cache prohibited pending Kotlin security review"
}
dependencyResolutionManagement { repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS); repositories { google(); mavenCentral() } }
rootProject.name = "DRIVELINK"
include(":app")
