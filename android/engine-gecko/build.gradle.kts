plugins {
    alias(libs.plugins.android.library)
}

// -PforComputer builds the app for the test phone on GitHub's machines.
val forComputer = providers.gradleProperty("forComputer").isPresent

android {
    namespace = "local.universal.builder.engine.gecko"
    compileSdk {
        version = release(37) { minorApiLevel = 2 }
    }

    defaultConfig {
        minSdk = 28
        ndk {
            abiFilters += if (forComputer) "x86_64" else "arm64-v8a"
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

}

dependencies {
    implementation(project(":core"))
    implementation(libs.kotlinx.coroutines.core)
    implementation(libs.kotlinx.coroutines.android)
    implementation(libs.androidx.core.ktx)
    api(if (forComputer) libs.mozilla.geckoview.x64 else libs.mozilla.geckoview.arm64)
}
