# AgriTwin Phase 4 — Application Architecture and Context

## 1. Purpose

Phase 4 introduces the application layer of AgriTwin.

The goal is to connect the simulation and MQTT communication components through a centralized application coordinator and expose their functionality through a REST API.

This phase establishes the interface between the internal AgriTwin platform and external clients, including future frontend dashboards.

The implementation preserves the separation of responsibilities established in earlier phases.

## 2. Architecture Overview

The application architecture consists of five main layers:

1. Simulation layer.
2. Communication layer.
3. Application coordination layer.
4. REST API layer.
5. External clients.

### Architecture diagram

```text
                 External Clients
                  (Future Frontend)
                         |
                         v
                  FastAPI REST API
                   backend/api/
                         |
                         v
                AgriTwinApplication
              backend/agritwin/
                         |
             +-----------+-----------+
             |                       |
             v                       v
      SimulationRuntime       MQTTCommunicationService
             |                       |
             v                       v
      FarmSimulationEngine     SimulationAdapter
             |                       |
             v                       v
      Simulation Components    Telemetry Publisher
             |
             v
       Farm Environmental State
```

The diagram represents logical responsibilities rather than every internal method call.

## 3. Main Components

### 3.1 AgriTwinApplication

Location:

`backend/agritwin/application.py`

This is the central application coordinator.

Responsibilities:

- Load project configuration.
- Construct the simulation engine.
- Construct the simulation runtime.
- Initialize optional MQTT communication.
- Coordinate simulation callbacks.
- Process API actuator commands.
- Provide topology discovery methods.
- Manage application lifecycle.
- Provide health and operational status.

It does not replace the responsibilities of the simulation engine or MQTT service.

### 3.2 SimulationRuntime

The runtime manages the execution lifecycle.

It supports:

- Start.
- Pause.
- Resume.
- Stop.
- Reset.
- Speed adjustment.
- Manual single-step advancement.

The application delegates runtime operations to this existing component.

### 3.3 FarmSimulationEngine

The simulation engine remains responsible for the farm's internal state and environmental evolution.

It manages the configured farms, greenhouses, zones, sensors and actuators.

The application does not directly manipulate environmental state to execute HTTP requests.

### 3.4 MQTTCommunicationService

Location:

`backend/agritwin/communication/mqtt_service.py`

The MQTT service manages network communication.

Its responsibilities include:

- MQTT client lifecycle.
- Telemetry publishing.
- Incoming command reception.
- Communication statistics.
- Connection management.

MQTT remains optional and does not own the simulation runtime.

### 3.5 FastAPI

Location:

`backend/api/app.py`

FastAPI exposes the application functionality through HTTP.

It provides:

- Health monitoring.
- Simulation controls.
- Topology discovery.
- Actuator command submission.
- Command status inspection.
- MQTT status monitoring.

Request validation is handled through:

`backend/api/schemas.py`

## 4. Simulation and API Command Flow

An important architectural decision is that API commands are processed through the simulation lifecycle.

The HTTP request does not directly modify the actual actuator position.

### Command flow

```text
HTTP Client
    |
    v
POST /api/actuators/{id}/commands
    |
    v
Request Validation
    |
    v
AgriTwinApplication
    |
    v
Bounded API Command Queue
    |
    v
HTTP 202 - PENDING
    |
    v
Next Simulation Step
    |
    v
Command Processing
    |
    v
ActuatorController
    |
    v
ACCEPTED / REJECTED / FAILED
    |
    v
Command Status Endpoint
```

This design ensures that simulation state changes are coordinated through the simulation execution path.

The actuator controller continues to manage actual actuator movement using its existing rate limiter.

## 5. Simulation Step Coordination

The application's simulation callback coordinates two possible execution paths.

When MQTT is enabled:

- The simulation adapter processes the simulation step.
- The adapter coordinates engine advancement and telemetry publishing.

When MQTT is disabled:

- The application advances the simulation engine directly.

API commands are processed before the simulation advancement.

The application therefore provides a consistent command-processing mechanism in both modes.

## 6. MQTT Integration Decisions

The following principles were maintained:

- MQTT is optional.
- MQTT configuration remains in `config/mqtt.yaml`.
- The existing MQTT topic contract is preserved.
- The existing telemetry schema is preserved.
- MQTT does not own simulation state.
- The API remains available when MQTT is disabled.

If MQTT is enabled, startup requires the communication service to start successfully.

A startup failure triggers cleanup rather than silently continuing with an unavailable communication service.

## 7. Configuration-Driven Topology

The REST API discovers resources from the loaded project configuration and simulation engine.

It does not assume fixed numbers of:

- Farms.
- Greenhouses.
- Zones.
- Sensors.
- Actuators.

This preserves the project's configuration-driven architecture and allows future farm configurations to be introduced without rewriting the API endpoints.

## 8. Reliability Decisions

Several mechanisms were introduced to improve application reliability.

### Thread synchronization

Locks protect shared application state and lifecycle operations.

### Bounded command queue

The API command queue has a configurable capacity to prevent unlimited command accumulation.

### Bounded command history

Command history is maintained in memory with a configurable maximum size.

### Reset handling

Pending API commands are cancelled during simulation reset.

### Lifecycle handling

Startup and shutdown are designed to be safe when repeated.

### Error translation

Application exceptions are translated into meaningful HTTP status codes.

## 9. Important Architectural Boundaries

The following boundaries must remain respected in future phases:

| Component | Must remain responsible for |
|---|---|
| Simulation engine | Environmental and device state |
| Simulation runtime | Simulation execution lifecycle |
| MQTT service | Network communication |
| Simulation adapter | MQTT-to-simulation integration |
| Application | Coordination and application-level operations |
| FastAPI | HTTP interface and request handling |

Future frontend or database integration should use the application/API layer rather than bypassing simulation ownership.

## 10. Future Extension Points

The current architecture provides a foundation for:

- Frontend monitoring dashboards.
- Real-time telemetry visualization.
- Database persistence.
- Historical data queries.
- Authentication and authorization.
- More advanced command management.
- Predictive monitoring and ML integration.
- Future 3D digital twin visualization.

These are extension points, not claims that those features have already been implemented.

## 11. Phase 4 Architectural Result

Phase 4 establishes a clear boundary between the internal simulation platform and external clients.

The simulation engine remains independent of FastAPI, MQTT remains optional, and the application layer coordinates the platform without taking ownership of the responsibilities of existing components.