# AgriTwin — Architecture Decisions

## 1. Purpose

This document records the main architectural decisions for AgriTwin.

It provides a consistent reference for future implementation and prevents important design choices from being changed accidentally.

These decisions describe the proposed Version 1 architecture. They may be revised when justified by implementation evidence.

## 2. Decision Summary

| ID | Area | Decision |
|---|---|---|
| ADR-001 | Architecture | Modular layered architecture |
| ADR-002 | Simulation | Lumped-parameter greenhouse model |
| ADR-003 | Temperature | Thermal energy balance |
| ADR-004 | Humidity | Absolute humidity balance |
| ADR-005 | Derived climate | RH and VPD derived from physical state |
| ADR-006 | Numerical method | Validated timestep and stable integration |
| ADR-007 | Domain | Dynamic farms, greenhouses, and zones |
| ADR-008 | Actuators | Separate commanded and actual values |
| ADR-009 | Time | Independent simulation and wall clocks |
| ADR-010 | Configuration | YAML-based configuration |
| ADR-011 | Telemetry | Versioned JSON events |
| ADR-012 | Messaging | MQTT / Mosquitto |
| ADR-013 | Faults | Explicit sensor and actuator fault injection |
| ADR-014 | Reproducibility | Controlled seed and deterministic scheduling |
| ADR-015 | Storage | PostgreSQL and InfluxDB |
| ADR-016 | ML | Three independent principal ML modules |

## 3. Architecture Decisions

### ADR-001 — Modular Architecture

**Decision:** Separate configuration, domain models, environmental simulation, virtual devices, runtime, fault injection, telemetry, API, persistence, ML, and frontend.

**Reason:** Prevent duplicated logic and make individual components independently maintainable.

### ADR-002 — Lumped-Parameter Environmental Model

**Decision:** Each climate zone is represented by one average environmental state.

**Reason:** Provides a manageable first simulation model without the complexity of computational fluid dynamics.

**Consequence:** The model does not represent spatial temperature or humidity gradients.

### ADR-003 — Thermal Energy Balance

**Decision:** Indoor temperature is calculated using heat transfer, solar gain, heater input, and ventilation exchange.

**Reason:** Temperature should respond coherently to environmental conditions and equipment behaviour rather than arbitrary random changes.

### ADR-004 — Absolute Humidity as the Moisture State

**Decision:** Absolute humidity is maintained as the primary moisture state.

**Reason:** Moisture balance is more naturally expressed through absolute water-vapor concentration than relative humidity.

### ADR-005 — Derived Relative Humidity and VPD

**Decision:** Relative humidity and VPD are calculated from temperature and vapor pressure.

**Reason:** Prevents contradictory combinations of independently generated temperature, RH, and VPD.

### ADR-006 — Numerical Stability

**Decision:** The numerical integration method and timestep must be validated against the configured model dynamics.

**Reason:** A fixed timestep can produce unstable results if the model parameters create faster dynamics than the integration method can safely resolve.

The initial proposal is a 60-second simulated timestep, but this is not a guarantee of stability for every configuration.

### ADR-007 — Dynamic Domain Model

**Decision:** Farms, greenhouses, zones, crops, sensors, and actuators are defined through configuration.

**Reason:** The architecture must not be limited to the initial three-greenhouse demonstration.

### ADR-008 — Commanded and Actual Actuator Values

**Decision:** Actuators maintain separate commanded and actual outputs.

**Reason:** Physical equipment requires time to respond and can fail to reach its requested position.

The environmental model always consumes actual actuator output.

### ADR-009 — Dual Time Model

**Decision:** Maintain simulation time separately from wall-clock time.

**Reason:** Simulation acceleration and historical replay require an independent virtual clock.

Both timestamps use timezone-aware UTC representations in telemetry.

### ADR-010 — YAML Configuration

**Decision:** Use structured YAML files for simulation settings, farms, crops, device types, and weather scenarios.

**Reason:** New entities and configurations should not require changes to core simulation logic.

Configuration must be validated before execution.

### ADR-011 — Versioned JSON Telemetry

**Decision:** Use a common JSON event envelope with schema version, event ID, simulation ID, timestamps, entity identifiers, event type, and payload.

**Reason:** Provides a stable interface between simulation, messaging, storage, API, and frontend.

### ADR-012 — MQTT Messaging

**Decision:** Use MQTT with Mosquitto as the proposed messaging infrastructure.

**Reason:** MQTT is suitable for IoT-style event and command communication.

### ADR-013 — Explicit Fault Injection

**Decision:** Sensor and actuator faults are represented as structured fault definitions with activation, duration, parameters, and recovery.

**Reason:** Faults must be reproducible and observable, not hidden inside random measurement generation.

### ADR-014 — Reproducibility

**Decision:** Use configurable random seeds and deterministic event scheduling.

**Reason:** Allows repeated simulation scenarios to produce equivalent results.

Reproducibility also requires identical configuration, initial states, weather inputs, commands, and fault schedules.

### ADR-015 — Storage

**Decision:** PostgreSQL is proposed for structured entities and metadata. InfluxDB is proposed for time-series telemetry.

**Reason:** Separates relational information from high-volume time-series measurements.

### ADR-016 — Three Principal ML Modules

**Decision:** Maintain exactly three principal ML modules:

1. Climate Forecasting.
2. Crop Climate Risk Classification.
3. Anomaly Detection.

**Reason:** These modules cover the project's main predictive and monitoring objectives without unnecessarily fragmenting the ML architecture.

## 4. Configurable Parameters Versus Fixed Rules

The following must be configurable:

- Thermal capacity.
- Heat-transfer coefficient.
- Solar gain factor.
- Shading effectiveness.
- Heater power.
- Ventilation coefficients.
- Greenhouse volume.
- Crop transpiration parameters.
- Actuator response rates.
- Crop climate thresholds.
- Simulation timestep.
- Simulation speed.
- Random seed.

These parameters are not validated universal greenhouse constants.

The following are architectural rules:

- Each climate zone has an independent environmental state.
- Actuator commands and actual outputs are distinct.
- Environmental calculations use actual actuator outputs.
- Relative humidity is derived rather than generated independently.
- Telemetry is versioned.
- Configuration is validated.
- Simulation time is separate from wall-clock time.

## 5. Deferred Decisions

The following require further evidence or later design work:

- Final calibration of thermal parameters.
- Detailed crop transpiration models.
- Soil moisture and irrigation water balance.
- Exact weather replay alignment.
- Final sensor noise distributions.
- Advanced control strategies.
- Production MQTT security configuration.
- Final database retention and aggregation policies.

## 6. Change Management

Any change to a major architectural decision must:

1. Identify the decision being changed.
2. Explain why the current decision is insufficient.
3. Describe the proposed alternative.
4. Identify consequences for existing components.
5. Update this document and affected technical specifications.

The simulation core specification is the detailed technical authority for Phase 2 implementation.