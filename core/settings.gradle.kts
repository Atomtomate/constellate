// The core program (ADR-0006): one build with one module. Topics do not join it: each is an app in
// a repository of its own (ADR-0007).
rootProject.name = "constellate-core"

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}

include("server")
