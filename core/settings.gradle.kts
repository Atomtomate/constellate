// The core program (ADR-0006): one build, with one module today. Topics join as modules of their
// own, and the check between them comes with the first (ADR-0006, point 12).
rootProject.name = "constellate-core"

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}

include("server")
