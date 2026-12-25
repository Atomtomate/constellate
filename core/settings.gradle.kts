// The core program (ADR-0006): one build, a module per part. Topics join as modules of their own,
// and the build refuses an import from one topic into another or into the core's insides.
rootProject.name = "constellate-core"

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}

include("server")
