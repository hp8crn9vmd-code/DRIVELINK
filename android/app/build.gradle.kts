plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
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
    kotlinOptions { jvmTarget = "17" }
}
androidComponents {
    beforeVariants(selector().withBuildType("release")) { it.enable = false }
}

dependencies { testImplementation("junit:junit:4.13.2") }
