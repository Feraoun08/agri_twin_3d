# AgriTwin Phase 4 — Application Layer and REST API

## 1. Phase Overview

Phase 4 introduces the application layer and REST API for AgriTwin.

Its purpose is to connect the simulation engine, simulation runtime, and optional MQTT communication service through a single application coordinator, then expose the platform's functionality through HTTP endpoints.

The implementation preserves the architecture established in Phases 2 and 3.

**Main principle:** The application layer coordinates existing components. It does not replace the simulation engine, runtime, or MQTT communication layer.

## 2. Implemented Components

| Component | Responsibility |
|---|---|
| `backend/agritwin/application.py` | Application composition, lifecycle, command coordination, topology discovery and MQTT integration |
| `backend/api/app.py` | FastAPI application factory, lifespan and REST endpoints |
| `backend/api/schemas.py` | Request validation models |
| `backend/tests/test_application_api.py` | API and application integration tests |
| `requirements-phase4.txt` | Phase 4 dependencies |

### Existing components reused

- Simulation engine and environmental model.
- Simulation runtime.
- Actuator controller.
- MQTT communication service.
- Simulation adapter.
- Telemetry publisher.
- MQTT topic builder and configuration.

These components were reused rather than rewritten.

## 3. Application Architecture

`AgriTwinApplication` is the central coordinator.

Its responsibilities include:

1. Loading project configuration.
2. Creating the simulation engine.
3. Creating the simulation runtime.
4. Initializing MQTT when enabled.
5. Coordinating simulation steps.
6. Managing HTTP actuator commands.
7. Providing dynamic farm, greenhouse, zone and device information.
8. Managing application startup and shutdown.
9. Exposing health and operational status.

### Component ownership

- `FarmSimulationEngine` owns simulation state.
- `SimulationRuntime` manages simulation execution.
- `MQTTCommunicationService` manages MQTT communication.
- `AgriTwinApplication` coordinates the components.
- FastAPI exposes application functionality over HTTP.

The MQTT service does not own the simulation runtime.

## 4. Application Lifecycle

The application follows an explicit lifecycle.

### Startup

1. Load configuration.
2. Construct the simulation engine.
3. Initialize the runtime.
4. Initialize MQTT if enabled.
5. Start the MQTT service.
6. Mark the application as started.

If MQTT startup fails, application startup fails and cleanup is attempted.

### Simulation execution

Starting the web application does not automatically start the simulation.

The simulation must be started explicitly through:

`POST /api/simulation/start`

The runtime invokes the application's simulation-step callback, which processes pending API commands and advances the simulation through the existing engine or MQTT adapter.

### Shutdown

The application attempts to stop the runtime and MQTT service independently.

Shutdown is designed to be safe when called repeatedly.

## 5. MQTT Integration

MQTT remains optional and is controlled by:

`config/mqtt.yaml`

Example:

```yaml
mqtt:
  enabled: true
```

When enabled, the existing MQTT communication service is started during application startup.

When disabled:

- The simulation remains functional.
- REST endpoints remain available.
- Telemetry is not transported through MQTT.
- Incoming MQTT commands are unavailable.

A broker connection failure during startup is treated as a startup failure rather than silently presenting MQTT as operational.

## 6. Actuator Command Processing

HTTP actuator commands are processed asynchronously through the simulation lifecycle.

### Command workflow

1. A client submits an actuator target.
2. The application validates the actuator and target value.
3. The application creates a command record.
4. The command enters the bounded API command queue.
5. The API returns `202 Accepted`.
6. During the next simulation step, the application processes the queued command.
7. The actuator controller validates and accepts or rejects the target.
8. The command record is updated.

Commands are not executed directly on the HTTP request thread.

### Command statuses

| Status | Meaning |
|---|---|
| `PENDING` | Command is waiting in the queue |
| `ACCEPTED` | Actuator controller accepted the target |
| `REJECTED` | Command was rejected by validation or actuator rules |
| `FAILED` | An unexpected execution error occurred |
| `CANCELLED` | Command was cancelled during simulation reset |

`ACCEPTED` does not mean the actuator has physically reached its target. Actual actuator movement remains controlled by the existing actuator rate limiter.

### Queue and history

- The API command queue is bounded.
- Its default capacity is 1,000 commands.
- Queue capacity is configurable when constructing the application.
- Command history is stored in memory.
- Its default capacity is 2,000 records.
- Command history is not persistent and is lost when the application process exits.
- Pending commands are not discarded merely to enforce the history limit.

### Reset behavior

Reset is delegated to the simulation runtime and its reset callback.

The application resets the engine or adapter, clears pending API commands, and marks their records as `CANCELLED`.

## 7. REST API Endpoints

### Health

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Application readiness and operational health |

### Simulation management

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/simulation/status` | Runtime status and simulation clock |
| POST | `/api/simulation/start` | Start simulation |
| POST | `/api/simulation/pause` | Pause simulation |
| POST | `/api/simulation/resume` | Resume paused simulation |
| POST | `/api/simulation/stop` | Stop worker while preserving state |
| POST | `/api/simulation/reset` | Reset runtime and engine |
| POST | `/api/simulation/speed` | Set simulation speed |
| POST | `/api/simulation/step` | Advance one step while paused |

Example speed request:

```json
{
  "speed_multiplier": 2
}
```

### Farm and greenhouse discovery

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/farms` | List farms |
| GET | `/api/farms/{farm_id}` | Get farm details |
| GET | `/api/farms/{farm_id}/greenhouses` | List farm greenhouses |
| GET | `/api/greenhouses` | List all greenhouses |
| GET | `/api/greenhouses/{greenhouse_id}/zones` | List greenhouse zones |
| GET | `/api/zones` | List all zones and climate values |
| GET | `/api/zones/{zone_id}/devices` | List zone sensors and actuators |

Topology discovery is configuration-driven. The API does not depend on fixed greenhouse, zone or device counts.

### Actuator commands

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/actuators/{actuator_id}/commands` | Submit actuator target |
| GET | `/api/commands/{command_id}` | Retrieve command status |
| GET | `/api/commands/status` | Retrieve queue statistics and command counts |

Example actuator request:

```json
{
  "target_value": 75
}
```

### MQTT monitoring

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/mqtt/status` | MQTT configuration, connection state and statistics |

## 8. HTTP Error Handling

| Status | Meaning |
|---|---|
| `404` | Requested farm, greenhouse, zone, actuator or command does not exist |
| `409` | Invalid runtime transition or conflicting application state |
| `422` | Invalid request data or actuator target |
| `503` | Application unavailable or command queue full |
| `202` | Actuator command successfully queued |

Application exceptions are translated into appropriate HTTP responses.

## 9. Thread Safety and Reliability

The application uses synchronization mechanisms to coordinate access to shared state.

Important protections include:

- State locking for simulation and topology operations.
- Lifecycle locking for startup, shutdown and runtime management.
- A thread-safe bounded queue for API commands.
- Command history management.
- Safe repeated startup and shutdown.
- Cleanup attempts after MQTT startup failure.
- Command cancellation during simulation reset.

The API command queue is an in-memory mechanism, not a durable message broker.

## 10. Testing and Verification

The Phase 4 tests cover the most important application and API behaviors.

### API and topology

- Health endpoint and MQTT-disabled operation.
- Configuration-driven topology discovery.
- Global farm, greenhouse and zone endpoints.
- Unknown resources and commands.
- Unknown actuator handling.

### Simulation and commands

- Actuator command execution on a simulation step.
- Multiple command processing.
- Invalid actuator targets.
- Invalid runtime transitions.
- Pending command cancellation on reset.
- Command queue status.

### Application reliability

- Repeated startup.
- Repeated shutdown.
- Command rejection after shutdown.
- Full command queue handling.
- MQTT startup failure cleanup.

### Verification commands

Run the API tests:

```powershell
python -m unittest backend.tests.test_application_api -v
```

Run the complete backend test suite:

```powershell
python -m unittest discover -s backend/tests -p "test_*.py" -v
```

The complete backend suite also verifies compatibility with previously implemented simulation and MQTT components.

## 11. Installation and Execution

Install Phase 4 dependencies from the repository root:

```powershell
python -m pip install -r requirements-phase4.txt
```

Run the API:

```powershell
python -m uvicorn backend.api.app:app --host 127.0.0.1 --port 8000 --reload
```

Interactive API documentation:

`http://127.0.0.1:8000/docs`

For API-only development without an MQTT broker, set `mqtt.enabled: false` in `config/mqtt.yaml`.

## 12. Security and Deployment Limitations

This implementation is intended for local development and demonstration.

The API does not yet include:

- Authentication.
- Authorization and role management.
- TLS configuration.
- Production CORS policy.
- Rate limiting.
- Persistent command storage.
- Production deployment hardening.

State-changing endpoints must not be exposed to untrusted networks without appropriate security controls.

## 13. Phase 4 Completion

Phase 4 establishes the application and REST API layer of AgriTwin.

The platform now provides:

- Centralized application coordination.
- REST access to simulation controls.
- Dynamic topology discovery.
- HTTP actuator command submission and tracking.
- Optional MQTT integration.
- Application health and status monitoring.
- Lifecycle and error-handling protections.

The simulation and communication layers remain independent of the REST interface.

**Phase 4 implementation and testing are complete.**

The next phase can build on this application foundation without rewriting the simulation or MQTT architecture.