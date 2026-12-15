# AgriTwin --- Phase 2 Handoff

## Simulation Core to the Next Development Phase

### Current status

Phase 2 has a modular simulation core and the reported test runs
completed successfully: - Runtime test module: 10 tests passed. - Farm
simulation engine test module: 9 tests passed. - Full simulation
demonstration: reached final validation and exported JSON Lines
telemetry.

This is a handoff status, not a claim that every original acceptance
criterion has been exhaustively verified. Read `PHASE_02_CONTEXT.md`,
especially its verification limitations and recommended next actions.

### What is available

-   YAML-driven project configuration.
-   Farm, greenhouse, zone, crop, weather station, sensor, actuator and
    simulation domain entities.
-   Independent zone climate states.
-   Environmental model.
-   Virtual sensor system.
-   Rate-limited actuator controller.
-   Fault manager.
-   Versioned telemetry builder.
-   Simulation runtime.
-   Farm-level integration engine.
-   Unit/integration tests and a full demonstration script.

### Important integration interfaces

``` python
configuration = load_project_configuration("config")
engine = FarmSimulationEngine(configuration)

runtime = SimulationRuntime(
    simulation=configuration.simulation,
    step_callback=engine.step,
    reset_callback=engine.reset,
)
```

Inspect the current source before relying on any interface details
beyond this documented pattern.

### Before starting the next phase

Close or explicitly accept these verification gaps: 1. Test multi-step
actuator movement under a deliberately restrictive rate. 2. Prove that
actual actuator output, rather than commanded output, affects zone
climate. 3. Test runtime start, pause, resume, stop and reset in one
integrated scenario. 4. Assert sensor fault effects and recovery
explicitly. 5. Decide whether delayed sensor delivery should be based on
simulation time. 6. Extract exact telemetry JSON examples from the
current implementation and validate a formal schema.

### Suggested next-phase boundaries

A future phase may add a service/API layer or MQTT transport, but the
simulation core should remain independent. Do not add database, broker,
API or frontend dependencies directly into `environmental_model.py`,
`sensor_system.py`, `actuator_controller.py`, `fault_manager.py` or
`farm_engine.py` without a deliberate architecture decision.

### Required files to inspect at the beginning of a new conversation

-   `docs/phases/PHASE_02_CONTEXT.md`
-   `docs/phases/PHASE_02_TELEMETRY.md`
-   `docs/phases/PHASE_02_HANDOFF.md`
-   `backend/agritwin/simulation/`
-   `backend/tests/`
-   `config/`

The repository source and YAML files remain the source of truth.
