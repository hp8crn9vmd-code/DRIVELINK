import org.gradle.api.artifacts.component.ModuleComponentIdentifier
import org.gradle.api.artifacts.result.ResolvedDependencyResult

plugins {
    id("com.android.application")
}
android {
    namespace = "com.drivelink.foundation"
    compileSdk = 35
    defaultConfig {
        applicationId = "com.drivelink.foundation"
        minSdk = 29
        targetSdk = 35
        versionCode = 1
        versionName = "0.0.1"
    }
    buildTypes {
        getByName("debug") {
            isMinifyEnabled = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "foundation-rules.pro")
        }
    }
    flavorDimensions += "environment"
    productFlavors {
        create("lab") { dimension = "environment"; applicationIdSuffix = ".lab" }
        create("road") { dimension = "environment"; applicationIdSuffix = ".road" }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}
kotlin {
    compilerOptions { jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17) }
}
androidComponents {
    beforeVariants(selector().withBuildType("release")) { it.enable = false }
}

dependencies { testImplementation("junit:junit:4.13.2") }

// Build-only inventory; no runtime dependency or Android permission added.
tasks.register("resolvedDependencyInventory") {
    doLast {
        val scopes = listOf("labDebugRuntimeClasspath", "roadDebugRuntimeClasspath",
            "labDebugUnitTestRuntimeClasspath", "roadDebugUnitTestRuntimeClasspath")
        fun coordinate(id: ModuleComponentIdentifier) = "${id.group}:${id.module}:${id.version}"
        val graphs = scopes.associateWith { name ->
            val graph = configurations.getByName(name).incoming.resolutionResult
            check(graph.allDependencies.all { it is ResolvedDependencyResult }) { "Unresolved dependency in $name" }
            val modules = graph.allComponents.mapNotNull { it.id as? ModuleComponentIdentifier }
                .map { coordinate(it) }.distinct().sorted()
            val direct = graph.root.dependencies.filterIsInstance<ResolvedDependencyResult>()
                .filterNot { it.isConstraint }.mapNotNull { it.selected.id as? ModuleComponentIdentifier }
                .map { coordinate(it) }.distinct().sorted()
            mapOf("components" to modules, "direct" to direct)
        }
        val destination = layout.buildDirectory.file("reports/dependencies/resolved.json").get().asFile
        destination.parentFile.mkdirs()
        destination.writeText(groovy.json.JsonOutput.prettyPrint(groovy.json.JsonOutput.toJson(graphs)))
    }
}
