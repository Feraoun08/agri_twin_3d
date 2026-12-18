# AgriTwin --- Phase 3 Context

## IoT Devices and Network Communication

**Project:** AgriTwin --- Smart Agriculture Digital Twin and Predictive
Greenhouse Monitoring Platform\
**Phase:** 3 --- IoT Devices and Network Communication\
**Status:** Completed; regression and integration tests reported
passing\
**Documentation version:** 1.0

------------------------------------------------------------------------

## 1. Purpose

Phase 3 connects the existing AgriTwin simulation core to an MQTT
communication layer. It makes simulated sensors and actuators visible to
independent MQTT clients without coupling the simulation engine to the
broker.

The phase does not introduce physical devices. Sensors and actuators
remain virtual objects managed by the simulation.

The central design rule is:

> The simulation remains the source of truth. MQTT transports telemetry
> and commands; it does not become the simulation engine.

## 2. What existed before Phase 3

Phase 2 established the simulation foundation:

-   Configurable farm, greenhouse, climate-zone, crop, sensor, and
    actuator domain objects.
-   A simulation runtime with its own simulation clock and lifecycle.
-   Per-zone environmental models.
-   Virtual sensor readings derived from simulated climate states.
-   Actuator commands separated from actual actuator positions.
-   Rate-limited actuator movement.
-   Device fault injection and recovery.
-   Versioned telemetry records and JSON-safe serialization.
-   A farm simulation engine that coordinates the simulation step.

The initial configuration contains one farm, three greenhouses, two
zones per greenhouse, a weather station, and configured virtual sensors
and actuators. The architecture is configuration-driven; the
implementation must not rely on those initial counts being permanent.

## 3. Phase 3 objectives

Phase 3 adds:

1.  MQTT broker configuration and local broker deployment.
2.  A reusable MQTT client.
3.  Topic construction for dynamic farm, greenhouse, zone, and device
    identifiers.
4.  A bounded outgoing telemetry queue and background publisher.
5.  Incoming actuator-command validation and deduplication.
6.  A simulation adapter that executes commands on the simulation
    thread.
7.  Command acknowledgements.
8.  A communication service that owns MQTT component lifecycle.
9.  Reconnection handling and end-to-end integration with independent
    MQTT clients.

## 4. Architecture

The communication layer lives separately from the simulation layer:

``` text
backend/
  agritwin/
    simulation/
      domain.py
      runtime.py
      farm_engine.py
      environmental_model.py
      sensor_system.py
      actuator_controller.py
      fault_manager.py
      telemetry.py
    communication/
      __init__.py
      mqtt_config.py
      topics.py
      mqtt_client.py
      telemetry_publisher.py
      command_handler.py
      simulation_adapter.py
      mqtt_service.py

config/
  simulation.yaml
  mqtt.yaml

mosquitto/
  config/mosquitto.conf
  data/
  log/

docker-compose.yml
```

The major runtime path is:

``` text
SimulationRuntime
      |
      | step callback
      v
SimulationAdapter
      |
      +----> CommandHandler queue
      |          |
      |          v
      |     FarmSimulationEngine.command_actuator()
      |
      +----> FarmSimulationEngine.step()
      |          |
      |          v
      |     Telemetry records
      |
      v
TelemetryPublisher queue
      |
      v
MQTTClient
      |
      v
Mosquitto broker
      |
      v
Independent MQTT subscribers
```

Incoming commands travel in the opposite direction:

``` text
Independent MQTT client
      |
      v
Mosquitto
      |
      v
MQTTClient message callback
      |
      v
CommandHandler bounded queue
      |
      v
SimulationAdapter drains queue during a simulation step
      |
      v
FarmSimulationEngine / ActuatorController
      |
      v
Command acknowledgement queued for MQTT publication
```

## 5. Threading and simulation integrity

Network callbacks must not directly mutate simulation state. They
validate and enqueue commands. The adapter drains those commands from
the simulation step callback, so actuator changes occur in the
simulation execution context.

Telemetry is handed to a separate bounded queue and published by a
background worker. The simulation should not wait for a broker publish
operation.

This separation limits the effect of network latency and broker outages
on simulation timing.

## 6. MQTT deployment

The local development broker is Eclipse Mosquitto, run through Docker
Compose.

The development configuration listens on port `1883`. It currently
allows anonymous connections for local testing. This is not a production
security configuration.

Before running broker-dependent tests, start the broker:

``` powershell
docker compose up -d
docker compose ps
```

Confirm that the Docker broker is the process actually listening on port
`1883`. During testing, a separate Windows Mosquitto service was found
to be competing for the same port. The Windows service was stopped so
the Docker broker could be tested in isolation.

## 7. Phase 3 verification

The completed verification included:

-   Existing simulation regression tests.
-   Actuator gradual-movement and climate-effect tests.
-   Runtime/engine integration.
-   Command-handler validation and duplicate protection.
-   Telemetry publisher and JSON payload tests.
-   MQTT service and simulation-adapter tests.
-   End-to-end communication using independent MQTT clients.
-   Broker disconnection and reconnection testing.

The user reported that all tests passed.

The end-to-end test demonstrated sensor telemetry arriving at an
independent subscriber, an independent client issuing an actuator
command, an acknowledgement being received, and the actuator reaching
its target. Reconnection testing demonstrated recovery and delivery of a
message queued while the broker was unavailable.

## 8. Boundaries

Phase 3 does not implement:

-   Physical sensors, actuators, or hardware gateways.
-   A REST API or frontend.
-   Database persistence or historical telemetry storage.
-   Machine-learning inference or forecasting.
-   A durable disk-backed MQTT outbox.
-   Production broker authentication, authorization, TLS, or deployment
    hardening.

Those concerns belong to later phases.

## 9. Important operational limitations

-   The outgoing telemetry queue is in memory and bounded. Messages can
    be dropped when it is full.
-   Queue statistics distinguish enqueued, submitted, dropped,
    unsupported, and failed messages. `submitted` means accepted by the
    MQTT client publish call; it is not proof that a subscriber received
    the message.
-   Pending telemetry is best-effort during shutdown. If the broker is
    unavailable, remaining queued messages may be discarded and counted
    as dropped.
-   Command deduplication is bounded and in memory. It is not durable
    across process restarts and does not provide exactly-once execution.
-   The communication service/publisher lifecycle should be treated as
    one-shot for the current implementation; do not assume a stopped
    publisher instance can be restarted.
-   The local broker configuration is intentionally permissive and must
    not be exposed as a production broker.

## 10. Completion statement

Phase 3 establishes a modular MQTT communication boundary around the
AgriTwin simulation. The simulation remains independent of MQTT, while
external clients can observe telemetry and request actuator changes
through validated commands. The reported regression, integration,
end-to-end, and reconnection tests passed.
