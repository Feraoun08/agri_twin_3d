# AgriTwin --- Phase 2 Verification and Validation Record

**Phase:** Phase 2 --- Simulation Core\
**Verification stage:** Phase 2.1 --- Final Verification and
Stabilization\
**Status:** Core regression tests passed; documented follow-up items
remain.

## 1. Purpose

This document records the main concerns identified during the
implementation and verification of the AgriTwin simulation core, the
tests used to address them, and the observed validation results.

The objective was to confirm that the simulation components behave
coherently together before moving to the next project phase.

## 2. Concerns and validation

  --------------------------------------------------------------------------------------------------------------
  Concern           Why it mattered   Validation performed                                 Result
  ----------------- ----------------- ---------------------------------------------------- ---------------------
  Actuator movement An actuator       `backend/tests/test_actuator_gradual_movement.py`    **PASS** --- actual
  must be gradual   should not        commanded `WINDOW_T01` to 100%, using a test         position progressed
                    instantly jump to movement rate of 0.5%/s and a 60-second timestep.    0% → 30% → 60% → 90%
                    its target when                                                        → 100%, respecting
                    its configured                                                         the 30-per-step
                    movement rate                                                          limit.
                    does not permit                                                        
                    it.                                                                    

  Climate must      The environmental `backend/tests/test_actuator_climate_effect.py`      **PASS** --- the
  respond to actual model must use    compared two identical simulations: one with the     opening simulation
  actuator position the physical      window closed and one commanded to 100% but limited  used 30% actual
                    simulated output, to 30% actual opening.                               position and produced
                    not merely the                                                         different temperature
                    requested                                                              and absolute-humidity
                    command.                                                               results from the
                                                                                           closed simulation.

  Runtime must      The runtime clock `backend/tests/test_runtime_engine_integration.py`   **PASS** --- one
  execute the farm  and lifecycle     connected `SimulationRuntime` to                     runtime step advanced
  engine            must be connected `FarmSimulationEngine.step` and performed controlled the clock by 60
                    to the            manual stepping.                                     seconds, incremented
                    environmental                                                          the step counter, and
                    simulation                                                             updated zone climate.
                    through the step                                                       
                    callback.                                                              

  Runtime lifecycle Start, pause,     The runtime--engine integration test exercised       **PASS** ---
  must remain       resume, stop, and lifecycle transitions and checked the worker thread  lifecycle transitions
  consistent        reset must        and reset state.                                     succeeded, the worker
                    preserve valid                                                         terminated, and reset
                    simulation state                                                       restored the initial
                    and avoid leaving                                                      time, step,
                    a worker thread                                                        temperature, and
                    running.                                                               humidity.

  Fault handling    Fault activation  Existing farm-engine and full-simulation regression  **PASS** --- the
  must continue to  and recovery must tests exercised fault lifecycle behavior.            existing fault
  work              not be broken by                                                       activation/recovery
                    the integration                                                        checks passed.
                    work.                                                                  

  Telemetry must    Simulation events Existing farm-engine and full-simulation tests       **PASS** --- the
  still be          and readings must checked telemetry generation and JSONL export.       existing telemetry
  generated and     remain available                                                       generation/export
  exportable        to downstream                                                          checks passed. Exact
                    components.                                                            validation of every
                                                                                           serialized field
                                                                                           against a formal
                                                                                           schema was not part
                                                                                           of this verification
                                                                                           stage.

  Components must   Individual tests  All Phase 2 regression commands were executed,       **PASS** --- the user
  pass together     alone may miss    including runtime, farm engine, actuator,            reported that all
  after changes     regressions       integration, and full-simulation tests.              regression tests
                    between                                                                passed.
                    components.                                                            
  --------------------------------------------------------------------------------------------------------------

## 3. Key observed results

### 3.1 Gradual actuator movement

For the gradual movement test, the commanded target was 100%. With a
test rate of 0.5% per second and a 60-second simulation timestep, the
observed actual positions were:

    Simulation step   Actual position   Movement during step
  ----------------- ----------------- ----------------------
                  1               30%                    30%
                  2               60%                    30%
                  3               90%                    30%
                  4              100%                    10%

This confirms that the actuator's actual position advanced over multiple
steps and respected the configured rate limit in this test.

### 3.2 Actual actuator position and climate response

The climate-effect test compared the same zone under the same initial
conditions and weather:

  Measurement               Window closed     Window opening
  -------------------- ------------------ ------------------
  Commanded position                   0%               100%
  Actual position                      0%                30%
  Temperature                22.010245 °C       22.005421 °C
  Absolute humidity      0.01001770 kg/m³   0.01001626 kg/m³

The opening case produced a temperature difference of approximately
**−0.004824 °C** and an absolute-humidity difference of approximately
**−0.0000014389 kg/m³** relative to the closed case.

The result confirms a measurable climate response to the actual 30%
opening under the tested outdoor conditions. It does not imply that
opening a window will always reduce temperature or humidity; the
direction depends on the indoor and outdoor conditions.

### 3.3 Runtime and farm-engine integration

The integration test confirmed that:

-   The runtime callback invoked the farm engine.
-   One manual runtime step advanced simulation time from
    `2026-01-01 06:00:00+00:00` to `2026-01-01 06:01:00+00:00`.
-   The simulation step counter advanced from 0 to 1.
-   Zone temperature changed from 22.000000 °C to 22.010245 °C.
-   Absolute humidity changed from 0.01000000 to 0.01001770 kg/m³.
-   Pause, resume, stop, worker termination, and reset checks passed.
-   Reset restored the initial simulation time, step counter, and zone
    climate values.

The integration test did not independently verify telemetry records
through a recognized public telemetry-list attribute. Telemetry
generation and export were instead covered by the existing farm-engine
and full-simulation tests.

## 4. Regression suite executed

The following commands were run from the project root:

``` powershell
python -m backend.tests.test_runtime
python -m backend.tests.test_farm_engine
python -m backend.tests.test_actuator_gradual_movement
python -m backend.tests.test_actuator_climate_effect
python -m backend.tests.test_runtime_engine_integration
python backend/test_full_simulation.py
```

**Overall result:** All tests passed, as reported after execution of the
regression suite.

## 5. Remaining limitations and follow-up items

Passing the current tests does not mean every aspect of the simulation
has been formally validated. The following items remain explicit
follow-up work:

1.  **Telemetry schema validation:** Add formal assertions for required
    fields, data types, event types, and schema version in serialized
    telemetry records. The current regression confirms telemetry
    generation/export, not complete schema conformance.
2.  **Delayed sensor fault timing:** The delayed-reading queue currently
    uses reading emission timestamps and a supplied current time. Its
    timing behavior should be reviewed to ensure deterministic behavior
    against simulation time rather than wall-clock time.
3.  **Physical-model calibration:** The environmental model's
    coefficients are illustrative and should be calibrated against
    suitable greenhouse measurements or a justified reference model
    before treating its outputs as quantitatively predictive.
4.  **Broader scenario coverage:** Expand tests for different outdoor
    conditions, actuator combinations, multiple zones, and
    sensor/actuator fault types.

These are not reported as failures of the tests that were run. They are
known areas where additional verification or calibration is still
needed.

## 6. Conclusion

The Phase 2 core regression suite passed. The verification demonstrated
gradual actuator movement, climate response to actual actuator output,
runtime--farm-engine integration, correct runtime lifecycle behavior,
and continued operation of the existing fault and telemetry checks.

**Phase 2 verification status: PASSED for the implemented and tested
scope.**

The remaining limitations above should be carried into the next
development phase as follow-up tasks. They should not be described as
fully validated until their dedicated tests or calibration work are
completed.
