# The core program's container: built with the Gradle wrapper, run on a JRE alone.
FROM eclipse-temurin:21-jdk-noble AS build
WORKDIR /src
COPY . .
RUN ./gradlew :server:installDist --no-daemon -q

FROM eclipse-temurin:21-jre-noble
WORKDIR /app
COPY --from=build /src/server/build/install/server /app
ENV CONSTELLATE_CORE_PORT=8080
EXPOSE 8080
CMD ["/app/bin/server"]
