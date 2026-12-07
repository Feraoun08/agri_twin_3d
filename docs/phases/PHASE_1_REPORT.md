
# Phase 1 — Project Foundation and Dataset Assessment

## 1. Phase Objective

Establish the AgriTwin project foundation by defining its purpose, scope, technical direction, dataset sources, data limitations, and machine-learning strategy.

Phase 1 focuses on research, inspection, analysis, and documentation. It does not implement the simulator, backend, frontend, or machine-learning models.

## 2. Project Definition

**Project name:** AgriTwin — Smart Agriculture Digital Twin and Predictive Greenhouse Monitoring Platform.

AgriTwin aims to provide a configurable virtual agricultural environment in which multiple farms, greenhouses, climate zones, crops, sensors, and actuators can be simulated and monitored.

The platform will combine:
- Virtual greenhouse simulation.
- Environmental monitoring.
- Virtual actuator control.
- Fault and anomaly simulation.
- Machine-learning-based climate prediction.
- Crop climate-risk assessment.
- Anomaly detection.
- Interactive 3D visualization.

The project is simulation-based. Physical IoT devices are not required for the initial implementation.

## 3. Scope Established

### 3.1 Virtual environment

The platform must support dynamically configurable:
- Farms.
- Greenhouses.
- Climate zones or compartments.
- Crop types.
- Virtual sensors.
- Virtual actuators.
- Environmental conditions.
- Equipment states and failures.

The initial reference configuration contains:
- GH-01: Tomato greenhouse.
- GH-02: Cucumber greenhouse.
- GH-03: Pepper greenhouse.
- Two climate zones per greenhouse.
- One virtual outdoor weather station.

This is an initial configuration, not a fixed architectural limit.

### 3.2 Virtual devices

Environmental sensors may include:
- Air temperature.
- Relative humidity.
- Soil moisture.
- Light intensity.
- CO₂ concentration.
- Other configurable measurements.

Virtual actuators may include:
- Ventilation fans.
- Roof windows.
- Heating.
- Irrigation.
- Shading systems.

The actuator model must distinguish commanded values from actual values and represent availability and fault status.

### 3.3 Machine-learning scope

Three principal modules have been established:

1. Climate Forecasting.
2. Crop Climate Risk Classification.
3. Anomaly Detection.

The initial forecast targets are indoor air temperature and relative humidity, with horizons of 15, 30, and 60 minutes.

## 4. Dataset Assessment

### 4.1 Primary dataset

NUTRICONTROL Multi-Site Greenhouse Climate Dataset.

Official repository:
https://github.com/SmartGreenHouses/NUTRICONTROL_datasets

Zenodo:
https://zenodo.org/records/21037154

Scientific publication:
https://pmc.ncbi.nlm.nih.gov/articles/PMC13718677/

The downloaded processed files cover:
- Álava: one compartment.
- Navarra: two compartments.
- Cartagena: three compartments.

Eight processed CSV files were inspected locally.

### 4.2 Main findings

- Data are available at 15-minute resolution.
- Indoor and outdoor climate variables are present.
- Some greenhouse actuator and control variables are available.
- Missingness varies significantly across variables and sites.
- The six compartments do not have identical sensor configurations.
- The dataset does not contain verified AgriTwin crop-risk labels.
- The dataset's crops do not match all three initial AgriTwin reference crops.

### 4.3 Additional datasets

The existing Climate.xlsx, Irrigation.xlsx, and Ventilation.xlsx files are retained as complementary sources.

Their integration is postponed until their variable definitions, units, timestamps, and experimental context are verified.

The electrical distribution equipment risk dataset is excluded from the core AgriTwin agricultural ML scope.

## 5. Documentation Produced or Specified

The Phase 1 documentation set is:

### Project documentation
- `docs/project/PROJECT_OVERVIEW.md`
- `docs/project/TECHNICAL_ARCHITECTURE.md`
- `docs/project/ARCHITECTURE_DECISIONS.md`
- `docs/project/GLOSSARY.md`

### Data documentation
- `docs/data/DATASET_CATALOG.md`
- `docs/data/DATA_DICTIONARY.md`
- `docs/data/DATA_QUALITY_REPORT.md`
- `docs/data/VARIABLE_MAPPING.md`
- `docs/data/ML_DATA_STRATEGY.md`

### Phase documentation
- `docs/phases/PHASE_1_REPORT.md`
- `docs/phases/PHASE_HANDOFF.md`
- `docs/phases/PHASE_2_REQUIREMENTS.md`

A document should be considered completed only after it has been copied into the repository and reviewed. Copy-ready text provided during the conversation does not by itself mean that a local file has been created.

## 6. Technical Direction

The proposed stack is:

| Layer | Proposed technology |
|---|---|
| Simulator and ML | Python |
| Backend API | FastAPI |
| Messaging | MQTT / Mosquitto |
| Frontend | React + TypeScript |
| 3D visualization | Three.js / React Three Fiber / Drei |
| Time-series storage | InfluxDB |
| Relational storage | PostgreSQL |
| Containerization | Docker Compose |
| ML | scikit-learn; XGBoost if justified |

These are architectural decisions for implementation planning. They do not imply that all services have already been installed or implemented.

## 7. Phase 1 Completion Status

| Area | Status |
|---|---|
| Project purpose and scope | Defined |
| Initial virtual farm configuration | Defined |
| Three principal ML modules | Defined |
| Primary dataset selected | Completed |
| Eight NUTRICONTROL CSV files inspected | Completed |
| Structural inspection | Completed |
| Initial missingness analysis | Completed |
| Variable definitions and units | Documented from official sources |
| Cross-site variable mapping | Prepared |
| ML data strategy | Defined |
| Technical stack proposal | Defined |
| Detailed timestamp alignment | Pending |
| Timezone and daylight-saving verification | Pending |
| Physical-consistency validation | Pending |
| Complementary Excel dataset assessment | Pending |
| Final repository documentation check | Pending |

## 8. Limitations

The following limitations must remain visible in future development:

- Some actuator variables have high missingness.
- Sensor availability differs across compartments.
- Crop-specific risk labels must be defined separately.
- Historical greenhouse data cannot be treated as simulator-generated telemetry.
- Timezone and exact cross-file alignment still need verification.
- The simulator must represent uncertainty and missing data without silently replacing them with normal values.

## 9. Final Phase 1 Decision

The project has a defined scope, an identified primary dataset, an initial data-quality assessment, a variable-mapping strategy, an ML data strategy, and a proposed technical architecture.

The next phase may begin only after the Phase 1 documentation is present in the repository and the final validation checklist has been reviewed.

**Phase 1 status: Documentation and assessment substantially completed; repository validation remains.**

No Phase 2 implementation is included in this report.
