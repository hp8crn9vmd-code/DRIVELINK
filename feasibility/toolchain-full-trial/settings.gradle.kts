// Trial settings: never use remote repositories or task output caches.
check(gradle.startParameter.isOffline) { "Trial requires offline dependency resolution" }
check(!gradle.startParameter.isBuildCacheEnabled) { "DRIVELINK: build cache prohibited pending Kotlin security review" }
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        maven {
            url = uri(System.getenv("DRIVELINK_CANDIDATE_MAVEN") ?: error("Verified repository required"))
            metadataSources { gradleMetadata(); mavenPom() }
        }
    }
}
rootProject.name = "DRIVELINK"
include(":app")
