# AgriTwin --- Phase 2 Context

## Simulation Core: Implementation and Handoff

**Project:** AgriTwin --- Smart Agriculture Digital Twin and Predictive
Greenhouse Monitoring Platform\
**Repository:** `C:\Users\User\Desktop\agri_project\`\
**Phase:** Phase 2 --- Simulation Core\
**Status:** Core implementation and initial integration tests completed;
see the verification limitations below.\
**Environment:** Windows, Python 3.10, PowerShell, VS Code.

------------------------------------------------------------------------

## 1. Project Overview

AgriTwin is a simulation-based greenhouse digital-twin platform. It
represents farms, greenhouses, independent climate zones, crops, outdoor
weather stations, virtual sensors, and virtual actuators.

The platform is simulation-only in this phase. It does not require
physical sensors, actuators, greenhouse equipment, or other hardware.

The initial configuration contains:

  Entity                Configured count
  ------------------- ------------------
  Farms                                1
  Greenhouses                          3
  Climate zones                        6
  Crops                                3
  Weather stations                     1
  Virtual sensors                     12
  Virtual actuators                   24

Initial greenhouse/crop configuration:

  Greenhouse   Crop         Zones
  ------------ ---------- -------
  GH_01        Tomato           2
  GH_02        Cucumber         2
  GH_03        Pepper           2

The configuration is intended to be extensible. The engine builds its
collections and relationships from configuration rather than assuming
that there will always be exactly three greenhouses or six zones.

## 2. Phase 2 Objective and Scope

Phase 2 implements the simulation core that will later supply data to
the AgriTwin application.

Included: - Configurable farm, greenhouse, zone, crop, weather-station
and device entities. - Independent climate state for each zone. -
Greenhouse temperature and moisture simulation. - Derived relative
humidity. - Virtual sensor readings. - Virtual actuator commands and
rate-limited response. - Simulation runtime controls. - Sensor and
actuator fault scheduling, activation and recovery. - Versioned
telemetry records. - Integration tests and a full simulation
demonstration.

Out of scope: - FastAPI endpoints. - MQTT communication. - PostgreSQL
and InfluxDB. - React dashboard and Three.js visualization. - Physical
IoT hardware. - Final ML model training or inference. - Production
deployment.

These should be introduced in later phases without coupling them to the
simulation core.

## 3. Architecture and Main Design Decisions

### 3.1 Independent climate zones

Each climate zone owns its own runtime climate state. The initial state
is loaded from configuration: - Indoor temperature in °C. - Absolute
humidity in g/m³ in configuration, converted to kg/m³ for the
environmental model.

The engine maintains a separate `ZoneClimateState` for every zone.

### 3.2 Environmental model

The environmental model is a lumped-parameter greenhouse model, not a
computational-fluid-dynamics model.

The model advances: - Temperature. - Absolute humidity.

Relative humidity is derived from temperature and absolute humidity. It
is not independently evolved as a separate physical state.

The model receives: - Outdoor temperature. - Outdoor relative
humidity. - Solar radiation. - Wind speed. - Actual actuator outputs. -
Zone volume. - Crop transpiration factor. - Simulation timestep.

The environmental model uses actual actuator positions, not merely
commanded values.

**Scientific limitation:** the configured physics coefficients are
illustrative defaults unless independently calibrated. They must not be
described as experimentally validated greenhouse parameters. Calibration
and validation against suitable measured greenhouse data remain future
work.

### 3.3 Actuator dynamics

An actuator distinguishes: - `commanded_value` - `actual_value` -
availability - operational state - fault state - command and response
timestamps

A command updates the target/commanded value. The actual value advances
according to the configured maximum rate and timestep. Faulty or offline
actuators do not respond normally.

The environmental model receives actual values.

### 3.4 Simulation time

Simulation time is distinct from wall-clock time. The
`SimulationRuntime` owns the simulation clock and advances it before
invoking its step callback.

The runtime supports start, pause, resume, stop, reset, speed control
and single-step advancement.

### 3.5 Fault injection

Faults are scheduled against sensor or actuator IDs. A fault definition
includes: - Unique fault ID. - Target type and target ID. - Fault
type. - Severity. - Start time. - Duration. - Optional parameters. -
Active state.

Fault activation and recovery are processed against simulation time.

The fault manager supports the fault types implemented in the project.
Sensor faults include STUCK, BIAS, DRIFT, SPIKE, NOISE, DELAYED and
OFFLINE. Actuator faults include STUCK, NO_RESPONSE, DEGRADED, DELAYED,
INTERMITTENT and OFFLINE.

**Known timing detail:** the current delayed sensor-reading
implementation uses `SensorReading.emitted_at` (wall-clock UTC) to
determine delivery readiness. The farm engine therefore passes
wall-clock UTC to `release_delayed_readings`. This is not fully
simulation-time-deterministic and should be reviewed before relying on
delayed delivery in reproducible scenario playback.

### 3.6 Telemetry

Telemetry is generated in a versioned JSON-compatible format. The
initial schema version is `1.0`.

The initial event categories are: - `SENSOR_READING` -
`ACTUATOR_STATE` - `FAULT_EVENT` - `SIMULATION_EVENT`

The telemetry builder is the central serialization boundary. Keep the
telemetry structure stable when adding future transports or storage.

## 4. Implementation Modules

The Phase 2 implementation is organized into Python modules.

  ------------------------------------------------------------------------------------------
  Module                                                 Responsibility
  ------------------------------------------------------ -----------------------------------
  `backend/agritwin/simulation/domain.py`                Domain dataclasses and enums

  `backend/agritwin/simulation/configuration.py`         YAML configuration loading and
                                                         `ProjectConfiguration`

  `backend/agritwin/simulation/environmental_model.py`   Zone environmental equations, state
                                                         update and derived climate readings

  `backend/agritwin/simulation/sensor_system.py`         Virtual sensor reading generation

  `backend/agritwin/simulation/actuator_controller.py`   Actuator commands and rate-limited
                                                         actual response

  `backend/agritwin/simulation/fault_manager.py`         Fault scheduling, activation,
                                                         device effects and recovery

  `backend/agritwin/simulation/telemetry.py`             Telemetry record construction and
                                                         JSON serialization

  `backend/agritwin/simulation/runtime.py`               Simulation clock and runtime
                                                         lifecycle controls

  `backend/agritwin/simulation/farm_engine.py`           Integration of all simulation
                                                         subsystems
  ------------------------------------------------------------------------------------------

Test and demonstration files: - `backend/tests/test_runtime.py` -
`backend/tests/test_farm_engine.py` - `backend/test_full_simulation.py`

Configuration files: - `config/simulation.yaml` - `config/farms.yaml` -
`config/crops.yaml` - `config/device_types.yaml` -
`config/greenhouse_physics.yaml` - `config/weather/default_weather.yaml`

The table documents the modules used during this phase. Check the
repository before assuming there are no additional helper files.

## 5. FarmSimulationEngine

Main class:

`backend.agritwin.simulation.farm_engine.FarmSimulationEngine`

Initialization:

``` python
from backend.agritwin.simulation.configuration import load_project_configuration
from backend.agritwin.simulation.farm_engine import FarmSimulationEngine

configuration = load_project_configuration("config")
engine = FarmSimulationEngine(configuration)
```

The engine: 1. Loads configured entities from `ProjectConfiguration`. 2.
Builds ID lookup dictionaries. 3. Groups sensors and actuators by zone.
4. Resolves farm, greenhouse, crop and weather-station relationships. 5.
Creates one environmental model and climate state per zone. 6. Creates
sensor, actuator, fault and telemetry subsystems.

Important methods: - `step(simulation)` --- execute one integrated
simulation step. - `reset()` --- restore internal engine state and clear
telemetry. -
`command_actuator(actuator_id, target_value, command_time=None)` ---
issue an actuator command. - `schedule_fault(...)` --- schedule a sensor
or actuator fault. - `get_zone_states()` --- return current zone climate
values. - `get_device_counts()` --- return configured entity counts. -
`get_telemetry()` --- return telemetry records. - `get_json_telemetry()`
--- return JSON-compatible telemetry. - `get_telemetry_json_lines()` ---
return JSON Lines text. - `clear_telemetry()` --- clear accumulated
records.

The runtime can be connected using the callback pattern:

``` python
from backend.agritwin.simulation.runtime import SimulationRuntime

runtime = SimulationRuntime(
    simulation=configuration.simulation,
    step_callback=engine.step,
    reset_callback=engine.reset,
)
```

Use the actual runtime API and inspect its implementation before writing
a new orchestration layer.

## 6. Integrated Step Sequence

The farm engine executes the following sequence for each simulation
step:

1.  Update fault lifecycles at the current simulation timestamp.
2.  Record fault activation/recovery events.
3.  Apply active actuator faults.
4.  Advance actual actuator positions using the configured timestep.
5.  For each zone, collect weather and actual actuator values.
6.  Advance the zone environmental model.
7.  Derive climate readings from the updated state.
8.  Generate virtual sensor readings.
9.  Apply sensor faults and record readings that are available.
10. Release delayed readings using the current delayed-reading
    implementation.
11. Generate actuator-state telemetry.

The order is important: the environment must use actual actuator output
after actuator response dynamics have been advanced.

## 7. Configuration and Initial Values

The validated initial configuration produced: - 1 farm. - 3
greenhouses. - 6 zones. - 3 crops. - 1 weather station. - 12 sensors. -
24 actuators.

Simulation defaults observed during implementation: - Simulation ID:
`SIM_AGRITWIN_001` - Initial simulation time:
`2026-01-01T06:00:00+00:00` - Timestep: 60 simulated seconds. - Speed
multiplier: 1.0. - Random seed: 42.

The actual YAML files are the source of truth. Do not copy these values
into engine logic or assume they cannot be changed.

## 8. Commands

Run commands from:

``` powershell
cd C:\Users\User\Desktop\agri_project
```

Load and inspect configuration / engine:

``` powershell
@'
from backend.agritwin.simulation.configuration import load_project_configuration
from backend.agritwin.simulation.farm_engine import FarmSimulationEngine

configuration = load_project_configuration("config")
engine = FarmSimulationEngine(configuration)

print(engine.get_device_counts())
print(engine.get_zone_states())
'@ | python -
```

Run runtime tests:

``` powershell
python -m backend.tests.test_runtime
```

Run farm-engine integration tests:

``` powershell
python -m backend.tests.test_farm_engine
```

Run the full simulation demonstration:

``` powershell
python -m backend.test_full_simulation
```

The demonstration writes:

`agritwin_simulation_telemetry.jsonl`

The file is generated in the current working directory.

## 9. Verification Results

Results reported from the development session:

### Runtime tests

-   `python -m backend.tests.test_runtime`
-   10 tests passed.

### Farm simulation engine tests

-   `python -m backend.tests.test_farm_engine`
-   9 tests passed.
-   Covered initialization, one simulation step, climate updates,
    telemetry generation, actuator command, actuator fault
    activation/recovery, invalid IDs, reset and multiple consecutive
    steps.

### Full simulation demonstration

-   `python -m backend.test_full_simulation`
-   The script reached its final validation and printed PASS for:
    -   Farm configuration.
    -   Three greenhouse configurations.
    -   Six independent climate zones.
    -   Virtual sensor integration.
    -   Virtual actuator integration.
    -   Fault scheduling and lifecycle.
    -   Environmental simulation.
    -   Telemetry generation.
    -   JSON Lines export.

The demonstration also generated `agritwin_simulation_telemetry.jsonl`.

### Verification limitations --- do not overstate completion

The reported passing tests establish that the modules initialize and the
tested integration paths execute. They do **not** establish every
original acceptance criterion.

In particular: - The final demonstration advances the engine directly;
it does not demonstrate the complete `SimulationRuntime`
start/pause/resume/stop lifecycle in the same end-to-end scenario. - The
actuator rate-limit test used a configured rate and target that allowed
the actuator to reach its target in one timestep. It did not prove a
multi-step gradual response. - The demonstration schedules sensor and
actuator faults, but the final PASS output alone is not a detailed
assertion of every fault's effect. - A dedicated test proving that
changing actual actuator output causally changes the environmental model
output is still recommended. - Delayed sensor delivery is currently tied
to wall-clock readiness, as described above. - No calibration against
independent greenhouse measurements has been demonstrated.

A future continuation should close these verification gaps before
describing all Phase 2 acceptance criteria as fully verified.

## 10. Known Scientific and Technical Limitations

1.  The environmental model is a simplified lumped-parameter
    approximation.
2.  Physics coefficients are illustrative unless calibration evidence is
    added.
3.  The initial weather configuration is not a complete, validated
    weather forecasting or historical replay subsystem.
4.  Crop transpiration is represented by a configured factor, not a
    complete crop physiology model.
5.  The current phase does not implement irrigation optimization or
    advanced crop growth.
6.  Delayed sensor reading readiness uses wall-clock timestamps.
7.  Telemetry is generated locally; no MQTT broker, database or API is
    connected.
8.  No frontend visualization is included.
9.  The initial full demonstration is not a complete runtime lifecycle
    acceptance test.

## 11. Future Integration Boundaries

Future components should consume the simulation through stable
interfaces rather than becoming dependencies of the environmental model.

Potential next layers: - API/service layer to expose runtime controls
and state. - MQTT adapter to publish telemetry. - PostgreSQL for
configuration and relational metadata. - InfluxDB or another time-series
store for telemetry. - React dashboard for monitoring and controls. -
Three.js for greenhouse/zone visualization. - ML services for
forecasting, crop-risk classification and anomaly detection.

Do not add these components to the simulation core without a separate
phase design.

## 12. Recommended Next Actions

Before moving to the next major phase:

1.  Add a test that forces an actuator to move over several simulation
    steps and verifies each increment is rate-limited.
2.  Add a test that demonstrates the environmental model responds to
    actual actuator output, not just commanded output.
3.  Add an end-to-end test using `SimulationRuntime` for start, pause,
    resume, stop and reset.
4.  Add explicit assertions for sensor fault effects and recovery.
5.  Decide whether delayed sensor delivery should use simulation time
    for deterministic replay; if so, update the fault manager and its
    tests as a deliberate change.
6.  Confirm the telemetry field contract against the actual
    `TelemetryRecord` and `TelemetryBuilder` implementation before
    building external consumers.
7.  Calibrate or clearly label environmental parameters before making
    quantitative claims about real greenhouse behavior.

------------------------------------------------------------------------

## Handoff Summary

Phase 2 has a working modular simulation core and the reported runtime,
engine and demonstration checks passed. The next conversation should
begin by reading this file, the telemetry contract document, and the
actual repository source/configuration files. Do not assume the
remaining verification gaps have already been closed.
