import org.gradle.api.artifacts.component.ModuleComponentIdentifier
import org.gradle.api.artifacts.result.ResolvedDependencyResult

buildscript {
    repositories {
        google { metadataSources { gradleMetadata(); mavenPom() } }
        mavenCentral { metadataSources { gradleMetadata(); mavenPom() } }
    }
    dependencies {
        classpath("com.android.tools.build:gradle:9.3.1")
        classpath("org.jetbrains.kotlin:kotlin-gradle-plugin:2.4.21")
        classpath("org.jetbrains.kotlin:kotlin-stdlib:2.3.20")
        classpath("org.jetbrains.kotlin:kotlin-reflect:2.3.20")
        classpath("org.jetbrains:annotations:13.0")
        constraints {
            listOf("com.google.guava:guava:33.7.2-jre",
                "org.apache.commons:commons-lang3:3.18.0",
                "org.bitbucket.b_c:jose4j:0.9.6",
                "org.bouncycastle:bcpkix-jdk18on:1.85",
                "org.bouncycastle:bcprov-jdk18on:1.85",
                "org.bouncycastle:bcutil-jdk18on:1.85",
                "org.jdom:jdom2:2.0.6.1",
                "org.apache.httpcomponents:httpclient:4.5.14",
                "org.apache.httpcomponents:httpmime:4.5.14").forEach { item ->
                    add("classpath",item) { version { strictly(item.substringAfterLast(":")) } }
                }
        }
    }
}

tasks.register("verifyActiveClasspath") {
    doLast {
        val actual = buildscript.configurations.getByName("classpath").incoming.resolutionResult
        check(actual.allDependencies.all { it is ResolvedDependencyResult })
        val coords = actual.allComponents.mapNotNull { it.id as? ModuleComponentIdentifier }
            .map { "${it.group}:${it.module}:${it.version}" }.toSet()
        val allowed = file("allowed-coordinates.txt").readLines().filter { it.isNotBlank() }.toSet()
        val constraints = file("security-constraints.txt").readLines().associate { it.substringBeforeLast(":") to it.substringAfterLast(":") }
        check((coords - allowed).isEmpty()) { "Classpath outside reviewed pins" }
        check(setOf("com.android.tools.build:gradle:9.3.1", "org.jetbrains.kotlin:kotlin-gradle-plugin:2.4.21").all { it in coords })
        check(coords.all { constraints[it.substringBeforeLast(":")]?.let { v -> v == it.substringAfterLast(":") } ?: true }) {
            "Classpath violates reviewed security constraints"
        }
        println("Active classpath covered by reviewed pins: ${coords.size}")
    }
}

// Reviewed security constraints for plugin-created and app configurations, including lint.
val activeConstraints = file("security-constraints.txt").readLines()
subprojects {
    configurations.configureEach {
        resolutionStrategy.force(*activeConstraints.toTypedArray())
    }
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
