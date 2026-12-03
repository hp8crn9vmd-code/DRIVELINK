// The development toolchain remains strictly pinned; no build-cache opt-in.
check(!gradle.startParameter.isBuildCacheEnabled) {
    "DRIVELINK: build cache prohibited pending Kotlin security review"
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google { metadataSources { gradleMetadata(); mavenPom() } }
        mavenCentral { metadataSources { gradleMetadata(); mavenPom() } }
    }
}
rootProject.name = "DRIVELINK"
include(":app")
