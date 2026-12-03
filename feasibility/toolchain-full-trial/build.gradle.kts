import org.gradle.api.artifacts.component.ModuleComponentIdentifier
import org.gradle.api.artifacts.result.ResolvedDependencyResult

buildscript {
    repositories {
        maven {
            url = uri(System.getenv("DRIVELINK_CANDIDATE_MAVEN") ?: error("Verified repository required"))
            metadataSources { gradleMetadata(); mavenPom() }
        }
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

tasks.register("verifyTrialClasspath") {
    doLast {
        val actual = buildscript.configurations.getByName("classpath").incoming.resolutionResult
        check(actual.allDependencies.all { it is ResolvedDependencyResult })
        val coords = actual.allComponents.mapNotNull { it.id as? ModuleComponentIdentifier }
            .map { "${it.group}:${it.module}:${it.version}" }.toSet()
        val expected = file("expected-classpath.txt").readLines().filter { it.isNotBlank() }.toSet()
        val allowed = file("allowed-coordinates.txt").readLines().filter { it.isNotBlank() }.toSet()
        val constraints = file("security-constraints.txt").readLines().associate { it.substringBeforeLast(":") to it.substringAfterLast(":") }
        val extra = coords - expected
        val missing = expected - coords
        val report = mapOf("selected" to coords.sorted(), "extraComparedWithModel" to extra.sorted(),
            "missingComparedWithModel" to missing.sorted(), "outsideReviewedPins" to (coords - allowed).sorted())
        val destination = layout.buildDirectory.file("reports/trial/classpath.json").get().asFile
        destination.parentFile.mkdirs()
        destination.writeText(groovy.json.JsonOutput.prettyPrint(groovy.json.JsonOutput.toJson(report)))
        check((coords - allowed).isEmpty()) { "Classpath outside compared pins" }
        check(setOf("com.android.tools.build:gradle:9.3.1", "org.jetbrains.kotlin:kotlin-gradle-plugin:2.4.21").all { it in coords })
        check(coords.all { constraints[it.substringBeforeLast(":")]?.let { v -> v == it.substringAfterLast(":") } ?: true }) {
            "Classpath violates reviewed security constraints"
        }
        println("Actual classpath covered by reviewed candidate pins; model differences: +${extra.size}/-${missing.size}")
    }
}

// Trial-only constraints for plugin-created and app configurations, including lint.
// Do not change release/active source configurations.
val trialConstraints = file("security-constraints.txt").readLines()
subprojects {
    configurations.configureEach {
        resolutionStrategy.force(*trialConstraints.toTypedArray())
    }
}
