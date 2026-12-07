
# Phase 2 — Requirements and Acceptance Criteria

## 1. Purpose

Phase 2 will establish the initial AgriTwin simulation core.

The objective is to create a configurable virtual greenhouse environment that can generate consistent environmental measurements and virtual equipment states.

Phase 2 must not begin until Phase 1 documentation and final validation are approved.

## 2. Main Objectives

1. Establish the backend project structure.
2. Define the core domain entities.
3. Load farm and greenhouse configuration dynamically.
4. Represent climate zones and crops.
5. Create virtual sensors and actuators.
6. Implement a configurable simulation engine.
7. Generate timestamped telemetry.
8. Support simulation start, pause, resume, and stop.
9. Keep simulation logic independent from API and storage logic.

## 3. Required Domain Entities

The initial domain model should support:

- Farm.
- Greenhouse.
- ClimateZone.
- Crop.
- Sensor.
- Actuator.
- WeatherStation.
- Simulation.
- TelemetryRecord.
- DeviceFault.

Relationships must be configurable. A greenhouse may contain multiple climate zones, and a farm may contain multiple greenhouses.

Do not hardcode the project to three greenhouses or six climate zones.

## 4. Simulation Requirements

The simulation must:
- Advance using a configurable simulation interval.
- Support configurable simulation speed.
- Be reproducible using a random seed.
- Generate timestamped environmental telemetry.
- Maintain state between simulation steps.
- Allow start, pause, resume, and stop.
- Support multiple greenhouses and climate zones.
- Separate environmental calculations from device behaviour.
- Represent outdoor weather conditions.
- Avoid generating physically impossible values without explicitly modelling a fault.

## 5. Virtual Sensor Requirements

Each virtual sensor should have:
- Unique identifier.
- Sensor type.
- Measurement unit.
- Associated climate zone or location.
- Availability state.
- Current reading.
- Timestamp.
- Optional fault state.

The system should later support missing, biased, drifting, stuck, and noisy measurements.

## 6. Virtual Actuator Requirements

Each actuator should distinguish:
- Commanded value.
- Actual value.
- Availability.
- Operational state.
- Fault state.
- Last update timestamp.

The system must not assume that an actuator successfully reaches its commanded value.

A fault may prevent or delay the expected response.

## 7. Telemetry Requirements

Telemetry must include enough context to identify:
- Farm.
- Greenhouse.
- Climate zone.
- Sensor or actuator.
- Measurement or state.
- Unit.
- Timestamp.
- Simulation identity.
- Whether the record is simulated.

The telemetry schema must be documented and versioned.

## 8. Architecture Requirements

Maintain separation between:
- Configuration and domain models.
- Environmental simulation.
- Virtual device behaviour.
- Simulation runtime management.
- Telemetry generation.
- Messaging.
- Persistence.
- API.
- Frontend.

The simulation engine must not depend directly on frontend code.

The API must not contain greenhouse physics calculations.

The ML modules must be independently callable and must not control simulation state directly.

## 9. Initial Acceptance Criteria

Phase 2 will be considered complete when:

1. The application loads the initial reference configuration.
2. The configuration can define additional greenhouses and climate zones without source-code changes to core simulation logic.
3. The simulator generates timestamped telemetry for all configured zones.
4. Environmental values remain within configured physical bounds under normal operation.
5. Simulation start, pause, resume, and stop work.
6. Simulation output is reproducible with a fixed random seed.
7. Virtual sensor and actuator states are represented separately.
8. Actuator commands and actual states are distinguishable.
9. The telemetry contract is documented.
10. One final integration test validates the main simulation flow.

## 10. Out of Scope

Unless explicitly approved later, Phase 2 does not include:
- Training final ML models.
- Advanced crop-growth modelling.
- Full irrigation optimization.
- Production deployment.
- Physical IoT hardware integration.
- Complex user authentication.
- Advanced digital-twin synchronization with real facilities.

## 11. Phase Approval

Phase 2 begins only after explicit approval of the Phase 1 handoff.
