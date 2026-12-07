# AgriTwin — Simulation Core Specification

**Version:** 1.0  
**Status:** Proposed specification for Phase 2  
**Implementation status:** Not started  
**Approval:** Requires explicit user approval

## 1. Purpose

This document defines the initial simulation core of AgriTwin.

It establishes the rules for:

1. Environmental simulation.
2. Domain entities and relationships.
3. Virtual actuator behaviour.
4. Simulation time and runtime.
5. Telemetry structure.
6. Configuration.
7. Fault injection.
8. Acceptance criteria.

The objective is to prevent the simulator from generating arbitrary values and instead provide a coherent, reproducible model of greenhouse climate and equipment behaviour.

## 2. Simulation Scope

The first version uses a simplified greenhouse environmental model.

Each climate zone has one average environmental state.

The model does not simulate detailed airflow, CFD, or spatial climate gradients.

Initial environmental variables:

- Indoor air temperature.
- Indoor absolute humidity.
- Indoor relative humidity.
- Vapor pressure deficit.
- Outdoor air temperature.
- Outdoor humidity.
- Solar radiation.
- Wind conditions.

Initial actuators:

- Roof windows.
- Ventilation fans.
- Heaters.
- Shading screens.
- Irrigation devices.

The model must remain modular so additional environmental variables and device types can be introduced later.

## 3. Domain Model

### 3.1 Main entities

| Entity | Responsibility |
|---|---|
| Farm | Represents an agricultural facility |
| Greenhouse | Represents a greenhouse belonging to a farm |
| ClimateZone | Represents an independently simulated climate zone |
| Crop | Defines crop characteristics and climate requirements |
| WeatherStation | Provides outdoor environmental conditions |
| Sensor | Measures a simulated environmental variable |
| Actuator | Changes a physical or environmental input |
| Simulation | Represents a simulation execution |
| DeviceFault | Defines an active or scheduled device fault |
| TelemetryRecord | Represents a generated event or measurement |

### 3.2 Relationships

- One farm contains multiple greenhouses.
- One greenhouse contains multiple climate zones.
- Each climate zone has an independent environmental state.
- Each zone initially has one active crop configuration.
- A zone may contain multiple sensors and actuators.
- A weather station may provide weather information to multiple greenhouses belonging to a farm.
- A device belongs to a defined zone or location.
- Faults target specific devices or explicitly supported components.
- A simulation can execute one farm or a configured subset.

The number of farms, greenhouses, zones, and devices must not be hardcoded.

### 3.3 Configuration and runtime state

Static configuration describes what exists.

Runtime state describes what is happening.

For example:

- Sensor configuration: ID, type, unit, location.
- Sensor runtime state: latest reading, availability, active fault.
- Actuator configuration: ID, type, limits, response rate.
- Actuator runtime state: commanded value, actual value, operational state.

These must not be mixed into one mutable configuration structure.

## 4. Environmental Simulation Model

### 4.1 State variables

For each zone, maintain:

| Variable | Meaning | Unit |
|---|---|---|
| \(T_{in}\) | Indoor air temperature | °C |
| \(C_v\) | Indoor absolute humidity | g/m³ |
| \(T_{out}\) | Outdoor air temperature | °C |
| \(C_{v,out}\) | Outdoor absolute humidity | g/m³ |
| \(G\) | Solar radiation | W/m² |
| \(u_w\) | Actual window opening | 0–1 |
| \(u_f\) | Actual ventilation output | 0–1 |
| \(u_h\) | Actual heater output | 0–1 |
| \(u_s\) | Actual shading deployment | 0–1 |

All actuator fractions must be derived from actual actuator outputs.

### 4.2 Temperature model

Use a simplified thermal energy balance:

\[
C_{th}\frac{dT_{in}}{dt}=Q_{net}
\]

Where:

\[
Q_{net}=Q_{transfer}+Q_{solar}+Q_{heater}-Q_{ventilation}
\]

Heat transfer:

\[
Q_{transfer}=UA(T_{out}-T_{in})
\]

Solar gain, accounting for shading:

\[
Q_{solar}=\eta_s A_s G(1-k_{shade}u_s)
\]

Heater contribution:

\[
Q_{heater}=P_hu_h
\]

Ventilation heat exchange:

\[
Q_{ventilation}=\rho c_p V n_{eff}(T_{in}-T_{out})
\]

Effective air exchange:

\[
n_{eff}=n_{min}+k_wu_w+k_fu_f+k_{wind}W
\]

Where:

- \(C_{th}\): effective thermal capacity, J/K.
- \(UA\): overall heat-transfer coefficient, W/K.
- \(\eta_s\): solar gain factor.
- \(A_s\): effective solar collection area, m².
- \(G\): solar radiation, W/m².
- \(k_{shade}\): shading effectiveness, between 0 and 1.
- \(u_s\): actual shading deployment fraction.
- \(P_h\): heater power, W.
- \(u_h\): actual heater output fraction.
- \(\rho\): air density, kg/m³.
- \(c_p\): specific heat capacity of air, J/(kg·K).
- \(V\): greenhouse zone volume, m³.
- \(n_{eff}\): effective air exchange rate, s⁻¹.
- \(W\): wind speed, m/s.
- \(k_w,k_f,k_{wind}\): configurable air-exchange coefficients with units appropriate to their inputs.

The coefficients are configurable model parameters. They are not assumed to be calibrated physical constants.

### 4.3 Humidity model

Maintain absolute humidity as the primary moisture state.

A simplified moisture balance is:

\[
\frac{dC_v}{dt}=
\frac{E_{crop}+E_{other}}{V}
-n_{eff}(C_v-C_{v,out})
-E_{cond}
\]

Where:

- \(E_{crop}\): crop transpiration, g/s.
- \(E_{other}\): other moisture sources, g/s.
- \(V\): zone volume, m³.
- \(n_{eff}\): effective air exchange rate, s⁻¹.
- \(E_{cond}\): condensation removal rate, g/(m³·s).

Crop transpiration is represented initially by a configurable simplified function of temperature, humidity, solar radiation, and crop parameters.

It is not a complete plant physiology model.

Condensation must prevent indoor vapor concentration from exceeding saturation at the current temperature. Excess vapor must be removed through a documented condensation rule rather than allowing unlimited humidity accumulation.

Irrigation must not create an arbitrary immediate increase in indoor humidity. Its direct effects on soil moisture and evaporation are deferred unless a separate water-balance model is approved.

### 4.4 Relative humidity and VPD

Relative humidity must be derived from temperature and absolute humidity.

Vapor pressure:

\[
p_v=\frac{C_v}{1000}R_v(T_{in}+273.15)
\]

Where \(R_v\) is the specific gas constant for water vapor.

Saturation vapor pressure can be calculated using a documented Magnus-type approximation.

Then:

\[
RH=100\frac{p_v}{p_{sat}(T_{in})}
\]

And:

\[
VPD=p_{sat}(T_{in})-p_v
\]

Use consistent pressure units when calculating VPD.

Relative humidity must not be generated independently from temperature and absolute humidity.

### 4.5 Numerical integration

The initial model may use an explicit Euler update:

\[
x_{k+1}=x_k+\Delta t f(x_k,u_k)
\]

However, the timestep must be validated against the fastest modeled dynamics.

A fixed 60-second step must not automatically be assumed numerically stable for every possible parameter configuration.

The implementation must either:

- Validate the stability of the selected timestep against configured model parameters; or
- Use a numerically stable integration method for the relevant dynamics.

The selected method must be documented and reproducible.

### 4.6 Numerical safeguards

The simulator must:

- Reject NaN and infinite inputs.
- Validate physical parameters.
- Prevent negative absolute humidity under normal operation.
- Validate environmental bounds.
- Detect numerical instability.
- Record when a safety limit is reached.
- Avoid silently repairing arbitrary invalid values.
- Keep fault-induced abnormal readings distinguishable from invalid model calculations.

## 5. Virtual Actuator Behaviour

### 5.1 Core principle

An actuator command is not the same as its achieved physical output.

The lifecycle is:

1. Receive command.
2. Validate command.
3. Check device availability and faults.
4. Update commanded value if accepted.
5. Move actual value according to response characteristics.
6. Feed actual value into the environmental model.
7. Publish the resulting actuator state.

### 5.2 Required state fields

Each actuator must maintain:

- `commanded_value`
- `actual_value`
- `availability`
- `operational_state`
- `fault_active`
- `last_command_at`
- `last_response_at`

Availability values:

- `ONLINE`
- `OFFLINE`

Operational states:

- `IDLE`
- `OPENING`
- `CLOSING`
- `RUNNING`
- `STOPPED`
- `FAULT`

### 5.3 Rate-limited response

A basic rate-limited actuator model is:

\[
u_{next}=u_{actual}+
\operatorname{clip}
(u_{command}-u_{actual},-r\Delta t,+r\Delta t)
\]

Where:

- \(u_{command}\): commanded output.
- \(u_{actual}\): current actual output.
- \(r\): maximum output change per second.
- \(\Delta t\): simulation timestep.

Actuator values must respect configured minimum and maximum limits.

### 5.4 Initial actuator conventions

| Actuator | Range | Meaning |
|---|---:|---|
| Roof window | 0–100% | 0 closed, 100 open |
| Ventilation fan | 0–100% | 0 stopped, 100 maximum |
| Heater | 0–100% | 0 off, 100 maximum |
| Irrigation | 0–100% | 0 off, 100 maximum |
| Shading screen | 0–100% | 0 retracted, 100 deployed |

### 5.5 Invalid commands

Reject and record commands for:

- Unknown devices.
- Values outside configured limits.
- Offline actuators.
- Invalid command formats.
- Unsupported actuator operations.

A rejected command must not silently change the actuator's actual state.

## 6. Simulation Time and Runtime

### 6.1 Two clocks

The system must distinguish:

- Simulation time: time represented by the virtual environment.
- Wall-clock time: actual computer time.

Both timestamps must be timezone-aware and use UTC in telemetry.

### 6.2 Initial runtime defaults

| Parameter | Initial proposal |
|---|---|
| Simulation timestep | 60 simulated seconds |
| Default speed | 1× |
| Supported speeds | 1×, 5×, 10× |
| Time standard | UTC |
| Random seed | Configurable |
| Runtime states | STOPPED, RUNNING, PAUSED, ERROR |

These are initial configuration defaults, not universal constraints.

### 6.3 Speed mapping

\[
WallDelay=\frac{SimulationTimestep}{SimulationSpeed}
\]

Changing speed changes the relationship between simulation time and wall-clock time, not the physical timestep itself.

### 6.4 Runtime operations

- Start initializes or starts the configured simulation.
- Pause freezes simulation time and state updates.
- Resume continues from the paused state.
- Stop ends the current runtime.
- Reset restores the configured initial state.

By default, starting after a completed stop creates a fresh simulation execution. Reset explicitly restores the initial state.

### 6.5 Simulation step order

Each step follows this order:

1. Advance simulation clock.
2. Obtain weather conditions.
3. Process scheduled actuator commands.
4. Update actual actuator outputs.
5. Calculate environmental changes.
6. Update zone environmental states.
7. Generate sensor readings.
8. Apply sensor faults and measurement noise.
9. Evaluate device and simulation health.
10. Generate and publish telemetry.

Commands and faults must be scheduled against simulation time, with deterministic ordering for events sharing the same timestamp.

## 7. Weather Model

Weather is an external input to the greenhouse simulation.

The first version must support:

- Configurable synthetic weather scenarios.
- Historical weather replay where suitable data are available.

Weather inputs should include, where available:

- Outdoor temperature.
- Outdoor humidity.
- Solar radiation.
- Wind speed.
- Wind direction.
- Rainfall.

The weather provider must expose a consistent internal interface regardless of the underlying source.

Historical weather must be aligned with simulation time before replay.

Missing weather observations must not automatically be interpreted as zero.

## 8. Telemetry Contract

### 8.1 General envelope

All telemetry events must follow a versioned JSON envelope.

Required fields:

| Field | Description |
|---|---|
| schema_version | Telemetry contract version |
| event_id | Unique event identifier |
| simulation_id | Simulation execution identifier |
| simulation_time | Simulated event time |
| emitted_at | Actual event emission time |
| step | Simulation step number |
| source | Origin of the data |
| farm_id | Farm identifier |
| greenhouse_id | Greenhouse identifier |
| zone_id | Climate zone identifier |
| device_id | Device identifier or null |
| event_type | Event category |
| payload | Event-specific data |

Example:

```json
{
  "schema_version": "1.0",
  "event_id": "8dca21e1-2e4c-4c43-85bd-3f5d6b65d2d1",
  "simulation_id": "3c3c4b7d-2c10-4fa7-a45a-3d2f3e91a710",
  "simulation_time": "2026-12-06T20:00:00Z",
  "emitted_at": "2026-12-06T19:00:02Z",
  "step": 120,
  "source": "SIMULATOR",
  "farm_id": "FARM_001",
  "greenhouse_id": "GH_01",
  "zone_id": "GH_01_ZONE_01",
  "device_id": "SENSOR_TEMP_001",
  "event_type": "SENSOR_READING",
  "payload": {
    "measurement": "air_temperature",
    "value": 25.4,
    "unit": "degC",
    "quality": "VALID",
    "fault_active": false
  }
}
```

### 8.2 Event types

Initial event types:

- `SENSOR_READING`
- `ACTUATOR_STATE`
- `FAULT_EVENT`
- `SIMULATION_EVENT`

### 8.3 Actuator payload

Actuator events must contain:

- `actuator_type`
- `commanded_value`
- `actual_value`
- `unit`
- `availability`
- `operational_state`
- `fault_active`

### 8.4 Telemetry rules

1. Use UTC timestamps.
2. Keep simulation time and emission time distinct.
3. Include units for every measurement.
4. Identify the originating entity.
5. Distinguish historical data from simulator data.
6. Use unique event identifiers.
7. Version the schema.
8. Keep event-specific information inside the payload.
9. Do not represent missing measurements as zero.
10. A null device identifier is allowed for zone-level events.

### 8.5 MQTT topic structure

```text
agritwin/farms/{farm_id}/greenhouses/{greenhouse_id}/zones/{zone_id}/telemetry

agritwin/farms/{farm_id}/greenhouses/{greenhouse_id}/zones/{zone_id}/commands

agritwin/farms/{farm_id}/greenhouses/{greenhouse_id}/zones/{zone_id}/events
```

## 9. Configuration Strategy

### 9.1 Configuration structure

```text
config/
├── simulation.yaml
├── farms.yaml
├── crops.yaml
├── device_types.yaml
└── weather/
    └── default_weather.yaml
```

### 9.2 Responsibilities

| File | Responsibility |
|---|---|
| simulation.yaml | Timestep, speed, seed, runtime defaults |
| farms.yaml | Farms, greenhouses, zones, device instances |
| crops.yaml | Crop parameters and risk thresholds |
| device_types.yaml | Device capabilities and response parameters |
| weather/*.yaml | Weather scenarios |

### 9.3 Example configuration

```yaml
farms:
  - id: FARM_001
    name: Demo Farm
    timezone: Africa/Algiers

    greenhouses:
      - id: GH_01
        name: Tomato Greenhouse

        zones:
          - id: GH_01_ZONE_01
            name: North Zone

            crop:
              type: tomato
              growth_stage: vegetative

            environment:
              volume_m3: 500
              thermal_capacity_j_per_k: 25000000
              heat_transfer_w_per_k: 1200
              solar_area_m2: 180
              solar_gain_factor: 0.65

            devices:
              sensors:
                - id: SENSOR_TEMP_001
                  type: air_temperature
                  unit: degC

                - id: SENSOR_RH_001
                  type: relative_humidity
                  unit: percent

              actuators:
                - id: ACT_WINDOW_001
                  type: roof_window
                  min_value: 0
                  max_value: 100
                  max_rate_per_second: 2

                - id: ACT_HEATER_001
                  type: heater
                  min_value: 0
                  max_value: 100
                  max_rate_per_second: 5
```

The numerical values above are illustrative only. They must not be considered calibrated greenhouse parameters.

### 9.4 Validation

Configuration validation must check:

- Unique identifiers.
- Valid entity relationships.
- Valid crop references.
- Supported device types.
- Valid measurement units.
- Positive physical parameters.
- Valid actuator limits and response rates.
- Valid timestep and simulation speed.
- Valid weather configuration.

Invalid configurations must fail clearly before simulation execution.

## 10. Fault Injection

### 10.1 Purpose

The fault system provides controlled scenarios for testing monitoring, anomaly detection, and equipment behaviour.

Faults must affect the relevant device and be observable through telemetry.

### 10.2 Sensor faults

| Fault | Behaviour |
|---|---|
| STUCK | Reading remains fixed |
| BIAS | Reading receives a constant offset |
| DRIFT | Reading gradually deviates |
| SPIKE | Reading temporarily changes sharply |
| NOISE | Measurement noise increases |
| OFFLINE | Reading becomes unavailable |
| DELAYED | Reading arrives late |

### 10.3 Actuator faults

| Fault | Behaviour |
|---|---|
| STUCK | Actual output remains fixed |
| NO_RESPONSE | Commands do not change actual output |
| DEGRADED | Response capability is reduced |
| DELAYED | Response begins after a delay |
| INTERMITTENT | Response becomes inconsistent |
| OFFLINE | Actuator cannot execute commands |

### 10.4 Fault definition

A fault must identify:

- `fault_id`
- `target_device_id`
- `fault_type`
- `severity`
- `start_time`
- `duration_seconds`
- `parameters`
- `active`

Example:

```json
{
  "fault_id": "FAULT_001",
  "target_device_id": "ACT_WINDOW_001",
  "fault_type": "STUCK",
  "severity": "HIGH",
  "start_time": "2026-12-06T20:30:00Z",
  "duration_seconds": 600,
  "parameters": {
    "stuck_value": 20
  },
  "active": true
}
```

### 10.5 Recovery

When a fault ends:

1. Mark the fault inactive.
2. Record a recovery event.
3. Restore normal device behaviour.
4. Preserve the current actual actuator position.
5. Allow the actuator to respond to the latest valid command.

Recovery must not automatically teleport an actuator to its commanded value.

### 10.6 Reproducibility

Fault schedules must be deterministic when the same simulation configuration, seed, and event schedule are used.

## 11. Acceptance Criteria

### Configuration

- The simulator loads farms and greenhouses from configuration.
- Additional greenhouses and zones can be added without modifying core simulation logic.
- Invalid and duplicate identifiers are rejected.
- Entity relationships are validated.

### Environmental model

- Every zone maintains an independent environmental state.
- Temperature responds to weather, solar gain, shading, ventilation, and heating.
- Humidity responds to moisture sources and air exchange.
- Relative humidity and VPD are derived consistently.
- Normal operation does not produce NaN, infinity, or negative absolute humidity.
- Numerical safeguards are explicit and observable.
- Repeated runs with identical inputs produce equivalent results within tolerance.

### Actuators

- Commanded and actual values are separate.
- Actuator limits and response rates are respected.
- Offline actuators do not silently execute commands.
- Faults produce documented actuator behaviour.
- The environmental model uses actual actuator outputs.

### Runtime

- Start, pause, resume, stop, and reset are supported.
- Pausing freezes simulation time and state updates.
- Speed controls wall-clock timing without changing the physical timestep.
- Runtime state is reported consistently.

### Telemetry

- Events follow the documented schema.
- Events contain unique identifiers.
- Timestamps are timezone-aware UTC.
- Units and entity identifiers are included.
- Historical and simulated sources remain distinguishable.

### Faults

- Fault activation is recorded.
- Fault effects are reflected in device behaviour.
- Recovery is recorded.
- Fault execution is reproducible.

## 12. Final Integration Scenario

One final integration scenario must validate the complete simulation flow.

1. Load a farm with two greenhouses and multiple climate zones.
2. Start the simulation.
3. Generate telemetry for the configured zones.
4. Send a command to a virtual actuator.
5. Verify that its actual value changes progressively.
6. Inject a fault that prevents the actuator from responding.
7. Verify that the environmental model uses the actual actuator output.
8. Pause and resume the simulation.
9. Recover the actuator and verify normal behaviour.
10. Stop the simulation and verify its runtime state.

This is the primary end-to-end validation scenario for the initial simulation core.

## 13. Out of Scope

The initial simulation core does not require:

- Full CFD simulation.
- Advanced plant-growth physiology.
- Complete irrigation optimization.
- Physical sensor integration.
- Production deployment.
- Final ML model training.
- Complex multi-agent control.

These features may be considered in later phases.

## 14. Specification Status

This document defines the proposed Version 1 simulation core.

The physical parameters, environmental coefficients, and simplified crop models require calibration or validation before being described as representative of a specific real greenhouse.

Implementation must follow this specification after Phase 2 receives explicit approval.