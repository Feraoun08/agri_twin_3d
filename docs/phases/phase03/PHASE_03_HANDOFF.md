# AgriTwin --- Phase 3 Handoff

## Completed implementation, verification, and known limitations

**Project:** AgriTwin --- Smart Agriculture Digital Twin and Predictive
Greenhouse Monitoring Platform\
**Phase:** 3 --- IoT Devices and Network Communication\
**Status:** Completed\
**Handoff version:** 1.0

------------------------------------------------------------------------

## 1. Handoff summary

Phase 3 is complete. The MQTT communication layer has been added around
the Phase 2 simulation engine. The implementation supports outgoing
telemetry, incoming actuator commands, command acknowledgements, bounded
queues, broker reconnection, and clean component shutdown.

The user reported that all Phase 3 tests passed, including the
end-to-end and reconnection tests.

No rewrite of the Phase 2 simulation core was required.

## 2. Implemented components

  -----------------------------------------------------------------------
  Component                           Responsibility
  ----------------------------------- -----------------------------------
  `mqtt_config.py`                    Loads and validates MQTT YAML
                                      configuration.

  `topics.py`                         Builds topic paths using configured
                                      prefix/version and dynamic IDs.

  `mqtt_client.py`                    Wraps Paho MQTT, connection
                                      lifecycle, publish, subscribe,
                                      callbacks, and reconnect
                                      subscription restoration.

  `telemetry_publisher.py`            Converts telemetry records to JSON
                                      and publishes through a bounded
                                      background queue.

  `command_handler.py`                Validates incoming command
                                      topic/payload, rejects malformed
                                      commands, applies bounded
                                      deduplication, and queues accepted
                                      commands.

  `simulation_adapter.py`             Drains commands during simulation
                                      steps, invokes the engine, and
                                      queues acknowledgements and new
                                      telemetry.

  `mqtt_service.py`                   Creates and coordinates the
                                      communication components and their
                                      lifecycle.
  -----------------------------------------------------------------------

Supporting deployment/configuration files:

-   `config/mqtt.yaml`
-   `mosquitto/config/mosquitto.conf`
-   `docker-compose.yml`
-   `.gitignore`

## 3. Runtime flow

### 3.1 Outgoing telemetry

1.  The farm engine creates telemetry records during a simulation step.
2.  The adapter collects records produced since its previous cursor.
3.  The publisher maps each supported event type to its MQTT topic.
4.  Records are JSON serialized and inserted into a bounded queue.
5.  A background worker submits queued messages to the MQTT client.
6.  The broker distributes messages to matching subscribers.

Supported telemetry event routing includes sensor readings, actuator
state, fault events, and simulation events.

### 3.2 Incoming actuator commands

1.  An external client publishes to an actuator command topic.
2.  The MQTT callback forwards the topic and payload to
    `CommandHandler`.
3.  The handler validates the topic structure, required payload fields,
    actuator ID consistency, command ID, and finite numeric target.
4.  Duplicate command IDs and queue overflow are rejected/ignored
    according to handler rules.
5.  The simulation adapter drains the command queue during a simulation
    step.
6.  The adapter checks that the actuator exists and that farm,
    greenhouse, and zone identifiers match its configured ownership.
7.  The engine/controller validates and accepts or rejects the target.
8.  The adapter queues an acknowledgement for publication.

An accepted acknowledgement means the command was accepted by the
simulation/controller. It does not mean the actuator has already reached
its requested position. Actual movement is governed by the Phase 2
actuator rate limit.

## 4. MQTT configuration and deployment

The configuration is stored in `config/mqtt.yaml`. The current
development defaults include:

  Setting                   Development value
  ------------------------- ----------------------
  Broker host               `localhost`
  Broker port               `1883`
  Keepalive                 `60` seconds
  Protocol                  MQTT 3.1.1
  QoS                       `1`
  Client ID                 `agritwin_simulator`
  Reconnect delay           `2` to `30` seconds
  Outgoing queue capacity   `1000` messages
  Topic prefix/version      `agritwin/v1`

The actual configuration file is authoritative if any value in this
summary differs.

Start and inspect Mosquitto:

``` powershell
docker compose up -d
docker compose ps
docker compose logs mosquitto
```

Stop the broker:

``` powershell
docker compose stop mosquitto
```

Start it again:

``` powershell
docker compose start mosquitto
```

Ensure there is no second local Mosquitto service occupying port `1883`
during broker outage/reconnection tests.

## 5. Test inventory

The Phase 3 regression and integration work used the following test
modules/scripts (run only those that exist in the current checkout):

``` powershell
python -m backend.tests.test_runtime
python -m backend.tests.test_farm_engine
python -m backend.tests.test_actuator_gradual_movement
python -m backend.tests.test_actuator_climate_effect
python -m backend.tests.test_runtime_engine_integration

python -m backend.tests.test_command_handler
python -m backend.tests.test_telemetry_publisher
python -m backend.tests.test_publisher_json
python -m backend.tests.test_mqtt_service
python -m backend.tests.test_simulation_adapter

python backend/test_full_simulation.py

python -m backend.tests.test_mqtt_end_to_end
python -m backend.tests.test_mqtt_reconnection
```

The user confirmed that all tests passed. The end-to-end test used
independent MQTT clients rather than relying solely on internal method
calls. The reconnection test stopped and restarted the broker, verified
connection recovery, and checked delivery of a queued message after
recovery.

## 6. Known limitations and accepted trade-offs

### 6.1 Best-effort telemetry delivery

The publisher queue is bounded and in memory. It prevents unbounded
memory growth and prevents the simulation thread from waiting on network
I/O. Under sustained overload, messages are dropped and counters are
incremented.

The queue is not a durable outbox. Messages do not survive process
termination.

### 6.2 Meaning of publisher statistics

-   `enqueued`: message accepted into the local queue.
-   `submitted`: publish call accepted by the MQTT client.
-   `dropped`: message could not be retained in the queue or was
    discarded.
-   `unsupported`: telemetry event did not have a supported topic
    mapping.
-   `failed`: serialization or publish processing failed.
-   `queue_size`: current number of waiting messages.

`submitted` is not an end-to-end delivery confirmation.

### 6.3 Command deduplication

The command handler maintains a bounded in-memory cache of command IDs.
This prevents repeated IDs from being enqueued while their IDs remain in
the cache. It is not a persistent command ledger and does not guarantee
exactly-once execution across restarts.

### 6.4 Shutdown

Shutdown is best-effort. The publisher attempts to drain queued messages
within its timeout. If the broker is unavailable or the timeout expires,
messages may be discarded and counted. This behavior is visible in logs.

### 6.5 Service restart

The current publisher lifecycle is one-shot after stop. A future
lifecycle-hardening task should decide whether to support restarting the
same service instance or explicitly enforce construction of a new
instance.

### 6.6 Security

The Mosquitto development configuration allows anonymous connections.
Before deployment beyond a trusted local development environment, add
broker authentication, topic ACLs, TLS where appropriate, credential
management, and network restrictions.

### 6.7 Delayed sensor fault timing

The existing Phase 2 delayed-sensor fault behavior uses wall-clock
timestamps for delayed release rather than a fully
simulation-clock-driven schedule. This was an acknowledged Phase 2
limitation and was deliberately left unchanged during Phase 3. It should
be addressed as a separate simulation/fault-model task, not silently
altered as part of MQTT work.

## 7. Rules for the next phase

-   Reuse `FarmSimulationEngine`; do not recreate its physics or device
    model in the API layer.
-   Reuse `SimulationRuntime` for simulation lifecycle.
-   Reuse `MQTTCommunicationService` and its adapter rather than
    publishing directly from API routes.
-   Do not mutate actuator state from an HTTP request thread or MQTT
    callback. Enqueue requests and execute them in the simulation
    context.
-   Keep simulation time distinct from wall-clock time.
-   Preserve dynamic configuration; do not hardcode the initial
    greenhouse/zone/device counts.
-   Keep the MQTT contract versioned.
-   Keep network availability separate from simulated device
    availability/fault state.

## 8. Suggested next-phase entry checklist

Before implementing the next phase:

1.  Review the current repository and the Phase 2/3 source files.
2.  Read `PHASE_03_MQTT_CONTRACT.md`.
3.  Read `PHASE_04_REQUIREMENTS.md`.
4.  Confirm the next phase boundary and acceptance criteria.
5.  Add integration without moving simulation business logic into
    transport or presentation layers.
6.  Run focused tests and the existing regression suite after changes.

## 9. Completion statement

Phase 3 is handed off as a working MQTT integration layer with
documented boundaries and known limitations. The user reported all tests
passing. The next phase can build on this layer without rewriting the
simulation core.
