# AgriTwin — Project Overview

## 1. Project Identity

**Project:** AgriTwin — Smart Agriculture Digital Twin and Predictive Greenhouse Monitoring Platform.

**Repository:** `C:\Users\User\Desktop\agri_project\`

**Project type:** Simulation-based Smart Agriculture and IoT platform.

**Current phase:** Phase 1 — Project Foundation and Dataset Assessment.

**Next planned phase:** Phase 2 — Simulation Core.

**Status:** Phase 2 has not been approved or started.

## 2. Project Vision

AgriTwin aims to create a configurable virtual agricultural environment capable of representing multiple farms, greenhouses, climate zones, crops, sensors, and actuators.

The platform will simulate greenhouse environmental conditions and equipment behaviour, generate realistic IoT telemetry, detect abnormal situations, and provide an interactive monitoring interface.

The long-term objective is to create a digital-twin platform that combines environmental simulation, virtual IoT infrastructure, predictive analytics, equipment monitoring, and 3D visualization.

The initial implementation is simulation-based. Physical sensors and actuators are not required.

## 3. Main Objectives

AgriTwin is designed to:

- Simulate indoor greenhouse climate conditions.
- Represent outdoor weather conditions.
- Support multiple farms and greenhouses.
- Represent independent climate zones.
- Simulate virtual sensors and actuators.
- Model actuator response and equipment failures.
- Generate structured and versioned telemetry.
- Support climate forecasting.
- Classify crop climate-risk conditions.
- Detect abnormal environmental and equipment behaviour.
- Provide interactive dashboards and 3D greenhouse visualization.

## 4. Initial Reference Environment

The initial demonstration configuration contains three greenhouses:

| Greenhouse | Crop |
|---|---|
| GH-01 | Tomato |
| GH-02 | Cucumber |
| GH-03 | Pepper |

Each greenhouse initially contains two climate zones, resulting in six initial zones.

This configuration is a starting example, not a system limitation.

The architecture must support adding farms, greenhouses, climate zones, crops, sensors, and actuators through configuration without modifying the core simulation code.

## 5. Three Principal Machine Learning Modules

AgriTwin will contain exactly three principal ML modules.

### 5.1 Climate Forecasting

Predict future greenhouse climate conditions.

- Targets: indoor air temperature and relative humidity.
- Forecast horizons: 15, 30, and 60 minutes.
- Primary historical dataset: NUTRICONTROL.
- Evaluation: chronological validation using MAE, RMSE, and R².

### 5.2 Crop Climate Risk Classification

Classify environmental conditions according to crop-specific requirements.

Classes:

- `OPTIMAL`
- `WARNING`
- `CRITICAL`

Thresholds must be configurable by crop and growth stage.

If labels are generated from predefined thresholds, they must be identified as rule-derived labels, not expert-confirmed ground truth.

### 5.3 Anomaly Detection

Identify unusual environmental conditions and equipment behaviour.

Potential scenarios include:

- Abnormal temperature or humidity changes.
- Stuck or drifting sensors.
- Implausible measurements.
- Unexpected actuator behaviour.
- Ventilation that does not produce the expected climate response.
- Commands that receive no actuator response.
- Inconsistent sensor and actuator observations.

Historical data will provide examples of real operational patterns. The simulator will later provide controlled fault scenarios.

## 6. Technical Stack

| Layer | Proposed technology |
|---|---|
| Simulation and ML | Python |
| API | FastAPI |
| Messaging | MQTT / Mosquitto |
| Frontend | React + TypeScript |
| 3D visualization | Three.js / React Three Fiber / Drei |
| Time-series storage | InfluxDB |
| Relational storage | PostgreSQL |
| Containers | Docker Compose |
| ML | scikit-learn; XGBoost if justified |

These technologies represent the proposed architecture, not a claim that the complete platform has already been implemented.

## 7. Core Architectural Principles

1. Separate environmental physics from device behaviour.
2. Keep simulation logic independent from API and frontend code.
3. Use data-driven configuration for farms and devices.
4. Maintain independent climate states for each zone.
5. Distinguish commanded actuator values from actual actuator values.
6. Represent device availability and faults explicitly.
7. Use versioned telemetry contracts.
8. Keep historical and simulated data distinguishable.
9. Support reproducible simulation using controlled random seeds.
10. Keep ML inference independent from the simulation engine.

## 8. Project Scope Boundaries

The initial project focuses on greenhouse climate simulation, virtual devices, monitoring, fault injection, and the three principal ML modules.

Advanced plant physiology, complete irrigation optimization, physical hardware integration, and production-grade digital-twin synchronization are outside the initial implementation scope unless approved later.

## 9. Development Phases

- **Phase 1 — Project Foundation and Dataset Assessment:** Project scope, architecture direction, dataset inspection, and documentation.
- **Phase 2 — Simulation Core:** Domain model, configuration, environmental simulation, virtual devices, runtime, and telemetry.
- **Later phases:** API integration, data persistence, fault-management interfaces, ML integration, frontend, and 3D visualization.

The beginning of each new phase requires explicit approval.

## 10. Current Status

Phase 1 has established the project direction and selected NUTRICONTROL as the primary historical climate dataset.

The simulation architecture is specified separately in `SIMULATION_CORE_SPECIFICATION.md`.

Phase 1 must still undergo its final repository documentation and dataset validation before being formally closed.