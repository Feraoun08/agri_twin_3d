# AgriTwin — Phase Handoff

## 1. Project Identity

**Project:** AgriTwin — Smart Agriculture Digital Twin and Predictive Greenhouse Monitoring Platform.

**Repository root:** `C:\Users\User\Desktop\agri_project\`

**Current phase:** Phase 1 — Project Foundation and Dataset Assessment.

**Next planned phase:** Phase 2 — Simulation Core.

**Important:** Phase 2 has not been approved or started.

## 2. Project Objective

AgriTwin is a simulation-based smart agriculture platform representing multiple farms, greenhouses, climate zones, crops, virtual sensors, and virtual actuators.

The platform will combine:

- Environmental simulation.
- Virtual IoT devices.
- Equipment control.
- Fault injection.
- Climate forecasting.
- Crop climate-risk classification.
- Anomaly detection.
- Interactive 3D monitoring.

The initial reference configuration contains:

- GH-01: Tomato.
- GH-02: Cucumber.
- GH-03: Pepper.

Each initially contains two climate zones.

The architecture must support dynamic additions without hardcoding the initial configuration.

## 3. Phase 1 Achievements

- Defined project scope and objectives.
- Defined the initial virtual greenhouse configuration.
- Established three principal ML modules.
- Selected NUTRICONTROL as the primary historical climate dataset.
- Inspected eight processed CSV files.
- Documented dimensions, date ranges, sampling intervals, and missingness.
- Identified differences between sites and compartments.
- Prepared preliminary variable definitions and cross-site mappings.
- Defined the ML data strategy.
- Proposed the implementation stack.
- Defined the high-level architecture.
- Prepared the Simulation Core Specification.

Phase 1 still requires final repository documentation and dataset validation before formal closure.

## 4. Primary Historical Dataset

**NUTRICONTROL Multi-Site Greenhouse Climate Dataset**

Repository:

https://github.com/SmartGreenHouses/NUTRICONTROL_datasets

Zenodo:

https://zenodo.org/records/21037154

Scientific publication:

https://pmc.ncbi.nlm.nih.gov/articles/PMC13718677/

### Local files

```text
data/
├── Alva_data/
│   └── Alava_15min.csv
├── Navarra_data/
│   ├── Navarra_comp0_15min.csv
│   ├── Navarra_comp1_15min.csv
│   └── Navarra_meteo_15min.csv
└── Cartagena_data/
    ├── Cartagena_comp0_15min.csv
    ├── Cartagena_comp1_15min.csv
    ├── Cartagena_comp2_15min.csv
    └── Cartagena_meteo_15min.csv
```

Note: `Alva_data` is the existing local folder name. The normalized site name is `Alava`.

### Dataset characteristics

- Álava: potato production, one compartment.
- Navarra: cherry trees / ornamental flowers, two compartments.
- Cartagena: Canary tomato, three compartments.
- Nominal processed resolution: 15 minutes.
- Eight processed CSV files inspected.
- Missing observations are preserved.
- Variable and equipment availability differs between sites.

## 5. ML Scope

Exactly three principal ML modules are planned.

### Climate Forecasting

- Indoor temperature and relative humidity.
- Horizons: 15, 30, and 60 minutes.
- Historical source: NUTRICONTROL.
- Evaluation: chronological splits, MAE, RMSE, R².

### Crop Climate Risk Classification

- Classes: OPTIMAL, WARNING, CRITICAL.
- Configurable crop-specific thresholds.
- Initial crops: tomato, cucumber, pepper.
- Rule-derived labels must not be described as expert-confirmed ground truth.

### Anomaly Detection

- Unsupervised detection of unusual climate and equipment behaviour.
- Historical data for real operational patterns.
- Future simulator fault injection for controlled scenarios.

No final ML model has been trained in Phase 1.

## 6. Authoritative Architecture Documents

The following documents define the current architecture:

| Document | Purpose |
|---|---|
| `docs/project/PROJECT_OVERVIEW.md` | Project identity, scope, objectives, and ML modules |
| `docs/project/TECHNICAL_ARCHITECTURE.md` | System components and responsibilities |
| `docs/project/SIMULATION_CORE_SPECIFICATION.md` | Detailed simulation equations, devices, time, telemetry, configuration, faults, and acceptance criteria |
| `docs/project/ARCHITECTURE_DECISIONS.md` | Main technical decisions and their rationale |
| `docs/project/GLOSSARY.md` | Shared technical terminology |
| `docs/data/ML_DATA_STRATEGY.md` | Historical and simulated data strategy |

The existing dataset documentation remains relevant:

- Dataset catalog.
- Data dictionary.
- Data quality report.
- Variable mapping.

The existing Phase 2 requirements document must also be consulted.

## 7. Simulation Core Principles

Phase 2 must follow these principles:

1. Use a lumped-parameter greenhouse environmental model.
2. Maintain independent climate states per zone.
3. Calculate temperature through a thermal energy balance.
4. Maintain absolute humidity and derive relative humidity and VPD.
5. Account for actual shading, ventilation, and heating outputs.
6. Distinguish actuator commands from actual outputs.
7. Use a separate simulation clock and wall clock.
8. Load farms and devices from validated configuration.
9. Generate versioned JSON telemetry.
10. Support explicit sensor and actuator faults.
11. Make simulation scenarios reproducible.
12. Keep the simulation engine independent from the API and frontend.

Physical parameters must remain configurable until they are calibrated or validated.

## 8. Proposed Technical Stack

| Layer | Technology |
|---|---|
| Simulation and ML | Python |
| API | FastAPI |
| Messaging | MQTT / Mosquitto |
| Frontend | React + TypeScript |
| 3D | Three.js / React Three Fiber / Drei |
| Time-series database | InfluxDB |
| Relational database | PostgreSQL |
| Containers | Docker Compose |
| ML | scikit-learn; XGBoost if justified |

These technologies are proposed architecture choices. Confirm the actual repository state and installed dependencies before implementation.

## 9. Known Limitations and Pending Work

- Verify timezone and daylight-saving behaviour.
- Verify exact cross-file timestamp alignment.
- Complete physical-consistency checks.
- Inspect complementary Excel datasets before integration.
- Finalize documentation in the repository.
- Run final Phase 1 documentation and dataset validation.

Do not repeat dataset discovery or re-download NUTRICONTROL without a specific reason.

## 10. Next Phase — Simulation Core

The initial Phase 2 objectives are:

1. Establish the backend project structure.
2. Define core domain entities.
3. Load configurable farms and greenhouses.
4. Implement climate-zone representation.
5. Implement virtual sensors and actuators.
6. Build the environmental simulation engine.
7. Implement simulation runtime management.
8. Generate versioned telemetry.
9. Support actuator commands and actual response.
10. Implement fault injection and recovery.
11. Validate one complete simulation flow.

Implementation must follow:

- `SIMULATION_CORE_SPECIFICATION.md`
- `TECHNICAL_ARCHITECTURE.md`
- `ARCHITECTURE_DECISIONS.md`
- The existing `PHASE_2_REQUIREMENTS.md`

## 11. Development Instructions

Before coding:

1. Read this handoff.
2. Read `PROJECT_OVERVIEW.md`.
3. Read `TECHNICAL_ARCHITECTURE.md`.
4. Read `SIMULATION_CORE_SPECIFICATION.md`.
5. Read `ARCHITECTURE_DECISIONS.md`.
6. Read the data documentation.
7. Read the existing Phase 2 requirements.
8. Inspect the repository structure.
9. Confirm the current environment and installed dependencies.

Do not assume files or code exist merely because they are described in documentation.

Prefer small, modular implementation steps with exact file paths and commands.

Avoid unnecessary technologies, duplicated logic, and unnecessary database migrations.

Use one final integration test at the end of the phase rather than creating a large collection of unnecessary tests.

## 12. Phase Approval

Phase 2 must not begin until the user explicitly approves it.

This handoff defines the next planned work. It does not constitute approval to begin implementation.