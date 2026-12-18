# AgriTwin --- Phase 4 Requirements

## Next-phase foundation and integration requirements

**Project:** AgriTwin --- Smart Agriculture Digital Twin and Predictive
Greenhouse Monitoring Platform\
**Status:** Proposed requirements for planning and approval\
**Depends on:** Phase 2 simulation core and Phase 3 MQTT communication\
**Version:** 1.0

------------------------------------------------------------------------

## 1. Purpose

Phase 4 should build on the completed simulation and MQTT layers and
make AgriTwin easier to operate, inspect, and integrate with future
application components.

This document defines a conservative next-phase boundary. It is a
requirements proposal, not a claim that Phase 4 has started or that its
scope has already been approved.

The key principle is to integrate existing capabilities rather than
duplicate simulation logic.

## 2. Existing foundation

Phase 4 may rely on these existing components:

-   `ProjectConfiguration` and validated configuration loading.
-   `FarmSimulationEngine`.
-   `SimulationRuntime`.
-   Virtual sensors and actuators.
-   Actuator command validation and gradual movement.
-   Fault management.
-   Versioned telemetry records.
-   `MQTTCommunicationService`.
-   `SimulationAdapter`.
-   MQTT topic and payload contract documented in
    `PHASE_03_MQTT_CONTRACT.md`.

Phase 4 must preserve the separation between simulation, communication,
application interfaces, and persistence.

## 3. Proposed Phase 4 direction

**Recommended focus: application/backend integration and operational
control.**

The goal is to introduce a controlled application-facing layer around
the simulation runtime and MQTT service. This layer should expose
simulation status and lifecycle operations, provide safe access to
configured farm/greenhouse/zone/device information, and establish a
clean boundary for later persistence and frontend work.

A REST API is a suitable candidate if it remains within the agreed
project roadmap. Database persistence should be a separately designed
sub-scope rather than added implicitly.

## 4. Functional requirements

### FR-01 --- Application lifecycle

The application must initialize configuration, simulation engine,
runtime, and MQTT communication in a defined order.

It must shut them down in a safe order and handle partial startup
failures without leaving background threads or broker connections
running.

### FR-02 --- Runtime control

The application-facing layer should support the lifecycle operations
already represented by the runtime, such as:

-   Start.
-   Pause.
-   Resume.
-   Stop.
-   Reset.
-   Set simulation speed.
-   Advance one step when the runtime is paused, if that capability is
    exposed.

The application layer must delegate to `SimulationRuntime`; it must not
reimplement the simulation clock or stepping logic.

### FR-03 --- Runtime status

Expose a consistent status representation containing, as applicable:

-   Simulation ID.
-   Runtime status.
-   Simulation time.
-   Current step.
-   Timestep.
-   Speed multiplier.
-   Last runtime error, if present.

Use the actual runtime/domain definitions as the source of truth for
field names and enum values.

### FR-04 --- Farm and device discovery

Provide read access to configured farms, greenhouses, zones, sensors,
and actuators.

The implementation must be configuration-driven. It must not assume that
the initial setup always contains three greenhouses or six zones.

### FR-05 --- Actuator command integration

If an application endpoint is provided for actuator commands, it must
use the same validation and execution path as the simulation's existing
command mechanism.

Requests must not directly mutate `Actuator.actual_value`. Commands
should be queued or otherwise transferred safely to the simulation
execution context.

The response should distinguish command acceptance from the actuator's
eventual physical-simulation position.

### FR-06 --- Fault operations

If fault scheduling is exposed, validate fault type, target type, target
identity, timing, and parameters using the existing fault manager's
rules.

Do not create a second independent fault engine in the API layer.

### FR-07 --- MQTT lifecycle visibility

Expose whether the communication service is enabled/running and whether
the MQTT client is currently connected.

A broker disconnection must not be misrepresented as a stopped
simulation unless the runtime actually stopped.

### FR-08 --- Error handling

Return predictable application-level errors for invalid identifiers,
invalid state transitions, invalid commands, and unavailable services.

Do not leak credentials, environment secrets, or internal stack traces
in public responses. Detailed exceptions may be logged internally.

## 5. Non-functional requirements

### NFR-01 --- Layer separation

Keep responsibilities distinct:

-   Simulation layer: domain state, physics, runtime, faults, and
    actuator behavior.
-   Communication layer: MQTT transport and topic/payload handling.
-   Application layer: external interface, request validation, lifecycle
    orchestration.
-   Persistence layer (if approved): durable storage and retrieval.

### NFR-02 --- Thread safety

Application requests and MQTT callbacks must not mutate simulation state
concurrently with the runtime step. Use the established
command-queue/adapter pattern or a similarly safe mechanism.

### NFR-03 --- Non-blocking simulation

Network calls, database operations, and slow application requests must
not block the simulation step callback.

### NFR-04 --- Configuration-driven behavior

Farm and device topology must continue to come from configuration. Avoid
hardcoded IDs except in tests and examples.

### NFR-05 --- Testability

Application services should be testable independently using controlled
engine/runtime dependencies and mocked transport boundaries where
appropriate.

### NFR-06 --- Observability

Log lifecycle transitions and errors. Expose operational status and
relevant counters without treating in-memory counters as durable audit
records.

### NFR-07 --- Security

Do not expose the development broker's anonymous configuration to
external networks. Application endpoints that change simulation state
must be protected according to the eventual deployment context.

## 6. API design requirements (if REST API is approved)

A possible initial resource layout is:

  ----------------------------------------------------------------------------------
  Resource                                       Purpose
  ---------------------------------------------- -----------------------------------
  `GET /health`                                  Process health.

  `GET /api/simulation/status`                   Runtime and simulation status.

  `POST /api/simulation/start`                   Start runtime.

  `POST /api/simulation/pause`                   Pause runtime.

  `POST /api/simulation/resume`                  Resume runtime.

  `POST /api/simulation/stop`                    Stop runtime.

  `POST /api/simulation/reset`                   Reset runtime/engine through the
                                                 established reset callback.

  `GET /api/farms`                               List configured farms.

  `GET /api/farms/{farm_id}/greenhouses`         List greenhouses for a farm.

  `GET /api/greenhouses/{greenhouse_id}/zones`   List zones for a greenhouse.

  `GET /api/zones/{zone_id}/devices`             List virtual sensors and actuators
                                                 in a zone.

  `POST /api/actuators/{actuator_id}/commands`   Submit a validated actuator
                                                 command.
  ----------------------------------------------------------------------------------

This table is a proposed starting point, not a fixed endpoint contract.
Final paths and request/response schemas should be approved before
implementation.

## 7. Persistence decision gate

Database persistence is valuable for historical telemetry, command
history, fault history, and simulation-run metadata. However, it should
not be added without a clear data model and lifecycle policy.

Before implementing persistence, decide:

1.  Which records must be durable.
2.  Whether telemetry is stored as time-series data, relational records,
    or both.
3.  Retention and cleanup rules.
4.  How simulation IDs and reset/replay behavior are represented.
5.  Whether writes are asynchronous and how backpressure is handled.
6.  How duplicate MQTT deliveries are handled at ingestion.
7.  Whether the database is required for the first Phase 4 milestone or
    deferred.

The Phase 3 in-memory publisher queue is not a substitute for durable
persistence.

## 8. Explicitly out of scope unless separately approved

-   Physical hardware or real sensor integration.
-   Rewriting the environmental model.
-   Replacing MQTT or changing the Phase 3 topic contract without a
    migration plan.
-   Machine-learning training or inference.
-   Crop forecasting and risk-model implementation.
-   A full frontend or 3D greenhouse visualization.
-   Production deployment and infrastructure automation.
-   Durable exactly-once command processing.
-   Unplanned changes to Phase 2 fault timing semantics.

## 9. Suggested implementation stages

A reasonable sequence, subject to approval:

1.  **Phase 4.1 --- Application composition:** define a single
    application lifecycle owner for configuration, engine, runtime, and
    MQTT service.
2.  **Phase 4.2 --- Status and discovery services:** add read-only
    application services for runtime and configured topology.
3.  **Phase 4.3 --- Runtime control interface:** expose safe lifecycle
    operations and validate state transitions.
4.  **Phase 4.4 --- Command interface:** expose actuator commands
    through the established simulation-safe path.
5.  **Phase 4.5 --- API tests and integration:** test application
    behavior, lifecycle cleanup, invalid requests, and MQTT coexistence.
6.  **Phase 4.6 --- Persistence design decision:** document and approve
    a data model before implementing storage.

These stages are a proposed plan; implementation should begin only after
the Phase 4 scope and first milestone are confirmed.

## 10. Phase 4 acceptance criteria

Phase 4's first milestone should not be considered complete until:

-   The application starts and stops all owned services cleanly.
-   Runtime lifecycle operations delegate to `SimulationRuntime`.
-   Runtime status accurately reflects simulation state.
-   Farm/greenhouse/zone/device discovery is dynamic and
    configuration-driven.
-   Actuator commands cannot bypass controller validation or
    simulation-thread execution.
-   MQTT broker disconnection is represented separately from simulation
    status.
-   Invalid requests produce predictable errors.
-   Automated tests cover success, failure, lifecycle cleanup, and
    concurrency-sensitive paths.
-   Existing Phase 2 and Phase 3 regression tests still pass.
-   The Phase 4 handoff documents all new contracts and limitations.

## 11. Entry decision

Before coding Phase 4, review this proposal and confirm the intended
first milestone. In particular, decide whether Phase 4 should begin with
the application/API integration described above or whether a different
next milestone has priority.

Do not treat this requirements document as approval to begin database,
frontend, ML, or hardware implementation.
