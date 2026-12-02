import org.gradle.api.artifacts.component.ModuleComponentIdentifier
import org.gradle.api.artifacts.result.ResolvedDependencyResult

plugins {
    id("com.android.application") version "8.8.2" apply false
    id("org.jetbrains.kotlin.android") version "2.1.10" apply false
}

// Root plugin classpath, separate from the app and test runtime inventories.
tasks.register("resolvedBuildToolInventory") {
    doLast {
        val graph = buildscript.configurations.getByName("classpath").incoming.resolutionResult
        val rootId = graph.root.id
        fun node(id: org.gradle.api.artifacts.component.ComponentIdentifier): String =
            if (id == rootId) "@root" else (id as? ModuleComponentIdentifier)?.let {
                "${it.group}:${it.module}:${it.version}"
            } ?: error("Unexpected build classpath component type")
        check(graph.allDependencies.all { it is ResolvedDependencyResult }) { "Unresolved build classpath" }
        val components = graph.allComponents.map { node(it.id) }.filter { it != "@root" }.distinct().sorted()
        val edges = graph.allDependencies.filterIsInstance<ResolvedDependencyResult>()
            .filterNot { it.isConstraint }
            .map { listOf(node(it.from.id), node(it.selected.id)) }.distinct()
            .sortedWith(compareBy({ it[0] }, { it[1] }))
        val destination = layout.buildDirectory.file("reports/dependencies/build-classpath.json").get().asFile
        destination.parentFile.mkdirs()
        destination.writeText(groovy.json.JsonOutput.prettyPrint(groovy.json.JsonOutput.toJson(
            mapOf("components" to components, "edges" to edges))))
    }
}
