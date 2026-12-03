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
        constraints {
            listOf("com.google.guava:guava:33.7.2-jre",
                "org.apache.commons:commons-lang3:3.18.0",
                "org.bitbucket.b_c:jose4j:0.9.6",
                "org.bouncycastle:bcpkix-jdk18on:1.85",
                "org.bouncycastle:bcprov-jdk18on:1.85",
                "org.bouncycastle:bcutil-jdk18on:1.85",
                "org.jdom:jdom2:2.0.6.1").forEach { item ->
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
        check(coords == expected) { "Classpath differs: missing=${expected-coords}; extra=${coords-expected}" }
        println("Trial root classpath exactly matches reviewed candidate components")
    }
}
