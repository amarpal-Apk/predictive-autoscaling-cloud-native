# M.Tech Order Service

A small Java 17 and Spring Boot REST API backed by PostgreSQL. The first increment is intentionally a single service that runs locally or with Docker Compose.

## Requirements

- Java 17
- Maven 3.9+
- Docker Engine or Docker Desktop with Docker Compose v2 (for the containerized run)

## Build and test

From the repository root, run:

```powershell
Set-Location services\order-service
mvn clean test
mvn clean package
```

The business tests use mocked repositories. The demo-profile test starts a real HTTP server and verifies that no database beans are loaded. Neither test suite requires a running PostgreSQL server.

## Run locally

Set `DB_PASSWORD` in each terminal that starts PostgreSQL or Order Service. Use a locally chosen password for a fresh database and the original password for an existing volume. Changing the variable alone does not rotate an initialized database password. From the repository root, start PostgreSQL in Docker:

```powershell
docker compose -f infrastructure\docker\compose.yaml up -d postgres
```

Start the API in another PowerShell window, from `services\order-service`:

```powershell
mvn spring-boot:run
```

Stop the API with `Ctrl+C`, then stop PostgreSQL from the repository root:

```powershell
docker compose -f infrastructure\docker\compose.yaml down
```

## Run the API and PostgreSQL in Docker

From the repository root:

```powershell
docker compose -f infrastructure\docker\compose.yaml up --build -d
docker compose -f infrastructure\docker\compose.yaml ps
docker compose -f infrastructure\docker\compose.yaml logs -f order-service
```

Stop the containers while preserving the local database volume:

```powershell
docker compose -f infrastructure\docker\compose.yaml down
```

To also remove the local database data, run `docker compose down -v`. This deletes the PostgreSQL data volume.

Both Compose variants declare a 0.20 CPU limit and 256 MiB memory limit for Order Service, with 0.05 CPU and 128 MiB reservations. Compose reservations are not Kubernetes scheduling guarantees. PostgreSQL keeps its separate 256 MiB cap, 64 MB shared buffer and 30 maximum connections. Compose binds PostgreSQL and HTTP to IPv4 loopback and uses the supplied `DB_PASSWORD`. The demo profile runs without database credentials.

## Run the database-free demo

```bash
docker compose -f infrastructure/docker/compose.demo.yaml up --build -d --wait
curl -fsS http://127.0.0.1:8080/api/hello
curl -fsS http://127.0.0.1:8080/actuator/health/readiness
curl -fsS http://127.0.0.1:8080/actuator/prometheus
docker compose -f infrastructure/docker/compose.demo.yaml down
```

Use the demo Compose file by itself. Set `ORDER_SERVICE_HOST_PORT` to change the published port. The `demo` Spring profile provides `/api/hello`, `/api/test` and Actuator endpoints. It excludes database auto-configuration and the order CRUD controller and service. The default profile retains the existing PostgreSQL-backed API and includes database health in readiness.

Both images use `-Xms32m -Xmx96m -XX:+UseSerialGC -XX:ActiveProcessorCount=1`. For a local JAR launch, pass those same flags before `-jar` and select `--spring.profiles.active=demo` when needed. Tomcat uses 10 maximum and 2 minimum spare threads in both modes. For a proxied build, the Dockerfile accepts Maven settings and a Java trust store as optional BuildKit secrets named `maven_settings` and `maven_truststore`.

After a hello request, the Prometheus scrape exposes `http_server_requests_seconds_count` and `http_server_requests_seconds_bucket` with `uri="/api/hello"`, as well as `jvm_memory_used_bytes` and `process_cpu_usage`.

## API

The API listens on `http://localhost:8080`.

| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/api/orders` | Create an order |
| `GET` | `/api/orders/{id}` | Get an order by ID |
| `GET` | `/api/orders` | List orders |
| `GET` | `/api/hello` | Plain text `Hello World!` |
| `GET` | `/api/test` | Basic service test endpoint |
| `GET` | `/actuator/health` | Health status |
| `GET` | `/actuator/info` | Application information |
| `GET` | `/actuator/metrics` | Available application metrics |
| `GET` | `/actuator/prometheus` | Prometheus metrics |

Create an order from PowerShell:

```powershell
Invoke-RestMethod -Method Post `
  -Uri http://localhost:8080/api/orders `
  -ContentType "application/json" `
  -Body '{"customerName":"Ava","productName":"Keyboard","quantity":2}'
```

Fetch all orders:

```powershell
Invoke-RestMethod -Uri http://localhost:8080/api/orders
```

Check health and metrics:

```powershell
Invoke-RestMethod -Uri http://localhost:8080/actuator/health
Invoke-RestMethod -Uri http://localhost:8080/actuator/info
Invoke-RestMethod -Uri http://localhost:8080/actuator/metrics
Invoke-WebRequest -Uri http://localhost:8080/actuator/prometheus
```

Order creation requires a non-blank customer name (up to 100 characters), a non-blank product name (up to 150 characters), and a positive quantity. Invalid requests return HTTP 400; unknown order IDs return HTTP 404. Error responses include a timestamp, status, message, and field validation errors when applicable.

## Configuration

The default database settings are for local PostgreSQL. Override them with `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USERNAME`, and `DB_PASSWORD`. The JPA schema is updated automatically for this development project; use a migration tool before deploying to a production environment.

## Initial architecture decisions

- Spring Boot 3.5.x supports Java 17 and provides the API, validation, persistence, and Actuator integration.
- A request/response DTO boundary prevents the persistence entity from becoming the public API contract.
- PostgreSQL is the runtime database; tests mock the repository to keep `mvn test` fast and independent of Docker.
- Docker Compose contains only the API and PostgreSQL. Health-based startup ordering avoids connecting the API before PostgreSQL is ready.
- Prometheus metrics are provided through Actuator and Micrometer without introducing a separate monitoring stack.
