# AgriTwin — Technical Architecture

## 1. Purpose

This document describes the high-level architecture of AgriTwin and the responsibilities of its principal components.

The detailed environmental equations, domain relationships, simulation lifecycle, telemetry schema, and fault definitions are specified in `SIMULATION_CORE_SPECIFICATION.md`.

## 2. Architecture Overview

AgriTwin follows a modular architecture in which the simulation engine is the operational core.

The simulation engine maintains greenhouse environmental states, updates virtual devices, processes commands, and generates telemetry.

Other application components consume the simulation outputs without implementing greenhouse physics themselves.

### Main components

1. Configuration Manager
2. Domain Model
3. Environmental Simulation Engine
4. Virtual Device Layer
5. Simulation Runtime Manager
6. Fault Injection Manager
7. Telemetry and Messaging Layer
8. Persistence Layer
9. API Layer
10. ML Services
11. Frontend and 3D Visualization

## 3. Component Responsibilities

### 3.1 Configuration Manager

Responsible for loading and validating configuration files.

It defines:

- Farms and greenhouses.
- Climate zones.
- Crops and growth stages.
- Environmental parameters.
- Sensors and actuators.
- Device capabilities and response parameters.
- Weather scenarios.
- Simulation defaults.

Adding a new greenhouse or zone should not require changing core simulation logic.

### 3.2 Domain Model

Represents the entities and relationships of the virtual agricultural environment.

Main entities:

- Farm
- Greenhouse
- ClimateZone
- Crop
- WeatherStation
- Sensor
- Actuator
- Simulation
- DeviceFault
- TelemetryRecord

Static configuration and changing runtime state must be kept separate.

### 3.3 Environmental Simulation Engine

Maintains the environmental state of every climate zone.

Initial simulated variables include:

- Indoor air temperature.
- Absolute humidity.
- Relative humidity, derived from temperature and absolute humidity.
- Vapor pressure deficit.
- Outdoor weather conditions.

The engine uses a configurable greenhouse climate model based on heat and moisture balances.

It consumes actual actuator outputs, not merely actuator commands.

Each climate zone has its own independent state.

### 3.4 Virtual Device Layer

Represents virtual sensors and actuators.

Sensors produce readings from the simulated environment.

Actuators receive commands and update their actual outputs according to their response characteristics.

Device availability, operational state, and faults are explicitly represented.

### 3.5 Simulation Runtime Manager

Controls simulation execution.

Responsibilities:

- Start.
- Pause.
- Resume.
- Stop.
- Reset.
- Simulation speed.
- Simulation clock.
- Step scheduling.
- Runtime state reporting.

The runtime manager coordinates simulation steps but does not contain environmental equations.

### 3.6 Fault Injection Manager

Schedules and manages controlled device failures.

It supports sensor and actuator fault scenarios, including activation, duration, severity, and recovery.

Faults must influence device behaviour and, where applicable, the resulting environmental state.

### 3.7 Telemetry and Messaging Layer

Converts simulation outputs into versioned telemetry events.

It supports:

- Sensor readings.
- Actuator states.
- Fault events.
- Simulation events.

MQTT is the proposed messaging protocol.

The telemetry contract must remain independent of frontend implementation details.

### 3.8 Persistence Layer

Responsible for storing historical telemetry and application metadata.

Proposed storage:

- PostgreSQL for structured entities and configuration metadata.
- InfluxDB for time-series measurements.

The simulation engine must not depend directly on database-specific operations.

### 3.9 API Layer

FastAPI provides access to application functionality.

It will expose operations such as:

- Listing farms, greenhouses, and zones.
- Reading current environmental conditions.
- Reading sensor and actuator states.
- Sending actuator commands.
- Controlling simulation runtime.
- Managing fault scenarios.
- Accessing historical telemetry.

The API must not contain greenhouse physics calculations.

### 3.10 ML Services

ML modules operate independently from the simulation engine.

The three principal modules are:

1. Climate Forecasting.
2. Crop Climate Risk Classification.
3. Anomaly Detection.

They consume suitable historical or simulated data through defined interfaces.

ML inference must not directly modify simulation state.

### 3.11 Frontend and 3D Visualization

The frontend provides monitoring and interaction.

It will display:

- Farm and greenhouse structure.
- Climate zones.
- Environmental measurements.
- Sensor and actuator states.
- Fault indicators.
- Climate forecasts.
- Crop climate-risk classifications.
- Anomaly alerts.
- Simulation controls.

Three-dimensional visualization is a presentation layer, not the owner of simulation state.

## 4. Main Data Flow

The normal simulation flow is:

1. Load and validate configuration.
2. Create domain entities and initial states.
3. Start the simulation runtime.
4. Obtain outdoor weather conditions.
5. Process actuator commands.
6. Update actual actuator outputs.
7. Calculate environmental changes.
8. Update zone states.
9. Generate sensor readings.
10. Apply sensor faults and measurement noise.
11. Generate telemetry events.
12. Publish and persist telemetry.
13. Make information available to the API and frontend.

## 5. Environmental Model

The initial environmental model uses a lumped-parameter approach.

Each climate zone is represented by an average environmental state.

The model does not attempt to simulate detailed airflow, CFD, or spatial temperature gradients.

Temperature and humidity are maintained as physical state variables.

Relative humidity and VPD are derived from the underlying state.

The mathematical specification is maintained in `SIMULATION_CORE_SPECIFICATION.md`.

All physical coefficients must be configurable and must not be treated as experimentally calibrated unless calibration has actually been performed.

## 6. Communication Architecture

MQTT is the proposed communication mechanism between simulation services and other application components.

Example topic structure:

`agritwin/farms/{farm_id}/greenhouses/{greenhouse_id}/zones/{zone_id}/telemetry`

`agritwin/farms/{farm_id}/greenhouses/{greenhouse_id}/zones/{zone_id}/commands`

`agritwin/farms/{farm_id}/greenhouses/{greenhouse_id}/zones/{zone_id}/events`

All published events must follow the versioned telemetry contract.

## 7. Architectural Boundaries

| Component | Must not own |
|---|---|
| Configuration Manager | Runtime environmental calculations |
| Environmental Engine | API routes and database operations |
| Virtual Devices | Greenhouse-wide physics |
| Runtime Manager | Device-specific physics |
| Fault Manager | Frontend presentation |
| Telemetry Layer | Environmental calculations |
| API | Climate equations |
| ML Services | Simulation state |
| Frontend | Authoritative simulation state |

## 8. Reproducibility

A simulation must be reproducible when the following are identical:

- Configuration.
- Initial environmental state.
- Weather input sequence.
- Simulation timestep.
- Random seed.
- Actuator command schedule.
- Fault schedule.

The same inputs should produce equivalent simulation results within the defined numerical tolerance.

## 9. Extensibility

The architecture must support future additions without restructuring the simulation core.

Examples:

- Additional farms and greenhouses.
- New crop types.
- Additional climate variables.
- New sensor and actuator types.
- More detailed soil and irrigation models.
- New weather scenarios.
- Additional ML models.

New functionality must respect the existing domain and telemetry contracts.

## 10. Implementation Principle

The simulation engine is the source of truth for simulated environmental and device state.

The API, messaging layer, database, ML services, and frontend consume or interact with this state through defined interfaces.

Detailed implementation decisions must follow the simulation core specification and architecture decisions.