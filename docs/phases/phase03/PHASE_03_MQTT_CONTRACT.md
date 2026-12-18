# AgriTwin --- Phase 3 MQTT Contract

## Topic structure, payload conventions, commands, and acknowledgements

**Contract version:** MQTT topic namespace `v1`\
**Telemetry payload schema:** `1.0`\
**Status:** Phase 3 contract documentation

------------------------------------------------------------------------

## 1. Purpose and compatibility

This document defines the MQTT communication conventions introduced in
Phase 3.

Two version identifiers are intentionally distinct:

-   `v1` in the MQTT topic path versions the routing/topic contract.
-   `schema_version: "1.0"` in telemetry records versions the telemetry
    payload schema.

Changing one does not automatically require changing the other, but
incompatible changes should be versioned deliberately.

The implementation in the repository is authoritative. If an example
here conflicts with actual serializer output or the topic builder,
update the document and implementation together.

## 2. Broker and transport defaults

  Property                 Current development default
  ------------------------ -----------------------------
  Broker                   Eclipse Mosquitto
  Host                     `localhost`
  Port                     `1883`
  MQTT protocol            MQTT 3.1.1
  QoS                      `1`
  Telemetry retain         `false`
  Command retain           `false`
  Acknowledgement retain   `false`

QoS 1 provides at-least-once delivery at the MQTT protocol level.
Consumers should therefore be prepared for duplicate deliveries.
Application-level command IDs provide bounded duplicate suppression in
the simulator; they do not create a durable exactly-once guarantee.

Retained messages are not used for telemetry, commands, or
acknowledgements. Availability may be represented by its dedicated
topic; the current service's exact retained-message behavior should be
checked before relying on it.

## 3. Topic naming

The default namespace is:

``` text
agritwin/v1
```

Topic identifiers are dynamic. The implementation validates identifiers
and rejects empty values, `/`, `+`, and `#` in individual ID segments.

### 3.1 Sensor telemetry

``` text
agritwin/v1/farms/{farm_id}/greenhouses/{greenhouse_id}/zones/{zone_id}/sensors/{sensor_id}/telemetry
```

Example:

``` text
agritwin/v1/farms/FARM_01/greenhouses/GH_01/zones/GH01_ZONE_01/sensors/SENSOR_T01/telemetry
```

### 3.2 Actuator state

``` text
agritwin/v1/farms/{farm_id}/greenhouses/{greenhouse_id}/zones/{zone_id}/actuators/{actuator_id}/state
```

### 3.3 Actuator command

``` text
agritwin/v1/farms/{farm_id}/greenhouses/{greenhouse_id}/zones/{zone_id}/actuators/{actuator_id}/command
```

### 3.4 Actuator acknowledgement

``` text
agritwin/v1/farms/{farm_id}/greenhouses/{greenhouse_id}/zones/{zone_id}/actuators/{actuator_id}/acknowledgement
```

### 3.5 Zone fault events

``` text
agritwin/v1/farms/{farm_id}/greenhouses/{greenhouse_id}/zones/{zone_id}/faults
```

### 3.6 Farm simulation events

``` text
agritwin/v1/farms/{farm_id}/events
```

### 3.7 Farm availability

``` text
agritwin/v1/farms/{farm_id}/availability
```

The topic builder in `backend/agritwin/communication/topics.py` is the
source of truth for exact suffixes and path construction.

## 4. Wildcard subscription for actuator commands

The simulator subscribes to the actuator command namespace using a
wildcard pattern equivalent to:

``` text
agritwin/v1/farms/+/greenhouses/+/zones/+/actuators/+/command
```

The command handler parses the topic and extracts:

-   `farm_id`
-   `greenhouse_id`
-   `zone_id`
-   `actuator_id`

It validates the expected path structure before accepting the payload.

## 5. Telemetry envelope

Telemetry is based on the Phase 2 `TelemetryRecord` envelope. The record
includes:

  Field               Meaning
  ------------------- -----------------------------------------------------
  `schema_version`    Payload schema version; currently `1.0`.
  `event_id`          Unique identifier for the telemetry event.
  `simulation_id`     Identifier of the simulation run.
  `simulation_time`   Simulation timestamp, timezone-aware.
  `emitted_at`        Wall-clock emission timestamp, timezone-aware.
  `step`              Simulation step number.
  `source`            Origin of the record, e.g. simulator.
  `farm_id`           Farm identifier.
  `greenhouse_id`     Greenhouse identifier.
  `zone_id`           Zone identifier, or null for farm-level events.
  `event_type`        Event classification.
  `payload`           Event-specific data.
  `device_id`         Device identifier where applicable, otherwise null.

The publisher serializes records as JSON. Datetimes are represented as
ISO-8601 strings and enums by their values through the telemetry
builder's JSON-safe conversion.

### 5.1 Event types routed by the publisher

  Event type           Topic family
  -------------------- ------------------
  `SENSOR_READING`     Sensor telemetry
  `ACTUATOR_STATE`     Actuator state
  `FAULT_EVENT`        Zone faults
  `SIMULATION_EVENT`   Farm events

Use the exact enum values from `backend/agritwin/simulation/domain.py`;
do not create new spellings in external clients.

## 6. Actuator command payload

A command payload must be a JSON object with exactly these fields:

``` json
{
  "command_id": "CMD_000001",
  "actuator_id": "WINDOW_T01",
  "target_value": 75.0
}
```

Field requirements:

  -----------------------------------------------------------------------
  Field                               Requirement
  ----------------------------------- -----------------------------------
  `command_id`                        Non-empty string, maximum 128
                                      characters.

  `actuator_id`                       Non-empty string; must match the
                                      actuator ID in the topic.

  `target_value`                      Finite numeric value. Boolean
                                      values are not accepted as numbers.
  -----------------------------------------------------------------------

The command handler rejects malformed JSON, missing/extra fields,
actuator/topic mismatch, non-finite targets, malformed topics, duplicate
command IDs, and commands that cannot fit in the bounded queue.

The actuator controller performs the authoritative range and
availability checks against the actual actuator configuration. A
syntactically valid MQTT command can still be rejected by the
simulation.

## 7. Command acknowledgement

Acknowledgements are published to the corresponding actuator
acknowledgement topic. The payload communicates the command result. A
representative acknowledgement is:

``` json
{
  "command_id": "CMD_000001",
  "actuator_id": "WINDOW_T01",
  "status": "ACCEPTED",
  "target_value": 75.0,
  "actual_value": 0.0,
  "message": "Command accepted. Actuator response is in progress."
}
```

The exact `message` text is informational and should not be used as a
machine-readable status.

Expected status values currently include:

-   `ACCEPTED`
-   `REJECTED`

Interpretation:

-   `ACCEPTED`: the command passed the simulation/controller checks and
    the target was accepted.
-   `REJECTED`: the command could not be applied, for example because
    the actuator is unknown, ownership identifiers do not match, the
    target is invalid/out of range, or the device is
    unavailable/faulted.

An accepted command does not imply that `actual_value` already equals
`target_value`. Actuator movement is rate-limited and may take multiple
simulation steps. Consumers should observe subsequent actuator-state
telemetry to track progress.

## 8. Duplicate handling and delivery semantics

The command handler stores recently seen command IDs in a bounded
in-memory cache. Repeated IDs still in the cache are ignored as
duplicates.

This mechanism has important limits:

-   The cache is not persisted.
-   A process restart clears it.
-   IDs can become eligible again after eviction.
-   The cache is not an exactly-once transaction system.
-   A duplicate ignored by the handler is not guaranteed to receive a
    replayed copy of the original acknowledgement.

External command producers should generate unique command IDs and retain
their own request/result state where required.

## 9. Queueing and overload behavior

Both inbound commands and outgoing telemetry use bounded in-memory
queues.

### Outgoing telemetry

When the outgoing queue is full, the publisher drops the message and
increments its drop statistic. The simulation is not supposed to block
waiting for the broker.

### Incoming commands

When the command queue is full, the command handler rejects the new
command and increments queue-full/rejection statistics.

### Broker outage

The telemetry worker holds queued messages while disconnected and
attempts to publish after reconnection. This is best-effort and bounded
by queue capacity and process lifetime.

## 10. Statistics

Publisher statistics:

-   `enqueued`
-   `submitted`
-   `dropped`
-   `unsupported`
-   `failed`
-   `queue_size`

Command-handler statistics:

-   `received`
-   `accepted`
-   `rejected`
-   `duplicates`
-   `queue_full`
-   `queue_size`
-   `deduplication_cache_size`

Statistics are operational counters, not a durable audit log.

## 11. External client example

A command producer should:

1.  Connect to the configured broker.
2.  Generate a unique command ID.
3.  Subscribe to the matching acknowledgement topic before publishing if
    it needs to avoid missing a fast acknowledgement.
4.  Publish a non-retained JSON command to the exact actuator command
    topic using the configured QoS.
5.  Wait for the acknowledgement.
6.  If accepted, observe actuator-state telemetry until the actual
    position reaches the desired value or a timeout/operational policy
    is reached.

A telemetry consumer should subscribe to the required topic family and
parse the JSON envelope, preserving `event_id`, `simulation_time`,
`emitted_at`, and `step` for ordering and traceability.

## 12. Security and deployment note

The current local Mosquitto configuration permits anonymous connections
for development. Do not expose this broker to untrusted networks. A
deployment profile must add authentication, topic-level ACLs, TLS where
appropriate, secret management, and network controls.

## 13. Contract change policy

For a breaking topic-routing change, introduce a new topic namespace
version (for example `v2`) and document migration/coexistence behavior.

For a breaking telemetry-envelope change, increment `schema_version` and
define compatibility expectations.

For command changes, update together:

-   the command producer contract,
-   `CommandHandler` validation,
-   acknowledgement behavior,
-   tests,
-   this document.

Do not treat this document as permission to change existing
implementation behavior without updating and testing the implementation.
