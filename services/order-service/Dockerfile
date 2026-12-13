FROM maven:3.9.9-eclipse-temurin-17 AS build
WORKDIR /workspace
COPY pom.xml .
COPY src ./src
ARG SKIP_TESTS=true
RUN --mount=type=secret,id=maven_settings,target=/root/.m2/settings.xml \
    --mount=type=secret,id=maven_truststore \
    if [ -f /run/secrets/maven_truststore ]; then \
        export MAVEN_OPTS="${MAVEN_OPTS} -Djavax.net.ssl.trustStore=/run/secrets/maven_truststore"; \
    fi; \
    mvn -B -ntp -C "-DskipTests=${SKIP_TESTS}" package

FROM eclipse-temurin:17-jre-alpine@sha256:2b4113ae80e31f103b284dd3bc3e008add670cf8555417b5b289fa1128f2f0a3
# Pick up fixes published to the base image's Alpine stable repositories.
RUN apk --no-cache upgrade
WORKDIR /app
COPY --from=build /workspace/target/order-service-*.jar /app/order-service.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-Xms32m", "-Xmx96m", "-XX:+UseSerialGC", "-XX:ActiveProcessorCount=1", "-jar", "/app/order-service.jar"]
