
# NUTRICONTROL Dataset — AgriTwin Context

## 1. Purpose

This document records the inspection and initial evaluation of the
NUTRICONTROL greenhouse dataset for the AgriTwin project.

The dataset will provide real-world historical greenhouse observations
for developing and evaluating the project's machine learning modules.

The dataset is not itself the AgriTwin simulator. It provides reference
data that can help us understand realistic greenhouse climate dynamics,
environmental conditions and equipment behavior.

Inspection date: 2026-12-06

## 2. Dataset overview

The downloaded dataset contains eight processed CSV files from three
greenhouse sites:

- Alava
- Navarra
- Cartagena

The files contain observations at approximately 15-minute intervals.

The dataset includes:

- Indoor air temperature
- Indoor relative humidity
- Outdoor air temperature
- Outdoor relative humidity
- Solar radiation
- Accumulated solar radiation
- Wind speed and direction
- Rain measurements
- Greenhouse window positions
- Heating-related variables
- Ventilation-related variables
- Shading screen positions
- Other environmental and equipment measurements

The dataset is time-series data, not a conventional classification
dataset with predefined target labels.

## 3. Local dataset structure

data/
    Alva_data/
        Alava_15min.csv

    Navarra_data/
        Navarra_comp0_15min.csv
        Navarra_comp1_15min.csv
        Navarra_meteo_15min.csv

    Cartagena_data/
        Cartagena_comp0_15min.csv
        Cartagena_comp1_15min.csv
        Cartagena_comp2_15min.csv
        Cartagena_meteo_15min.csv

Inspection outputs:

data/inspection/nutricontrol_inspection.json
data/inspection/nutricontrol_inspection.txt

## 4. File inventory

### Alava

File: Alava_15min.csv

- Observations: 80,548
- Columns: 27
- Time range: 2023-11-07 to 2026-02-25
- Sampling: predominantly 15 minutes
- Duplicate rows: 0

This is a combined dataset containing indoor and outdoor climate
measurements and equipment-related variables.

Important variables:

- DB_TEMP_INT_Alava
- REL_HUM_INT_Alava
- DB_TEMP_EXT_Alava
- REL_HUM_EXT_Alava
- WIND_VELOCITY_MEAN_Alava
- WIND_DIRECTION_Alava
- RADIATION_MEAN_Alava
- ACCUMULATED_RADIATION_MEAN_Alava
- WINDOW_0_Alava
- WINDOW_1_Alava
- SHADE_SCREEN_Alava
- ACT_FORCED_VENT_STAGE_Alava
- PIPE_TEMP_Alava
- FLUID_TEMP_MEAN_Alava
- CALC_HEAT_TEMP_Alava

Data quality observations:

- Indoor temperature missing: 4.92%
- Indoor relative humidity missing: 17.80%
- Outdoor temperature missing: 3.30%
- Outdoor relative humidity missing: 23.15%
- Radiation variables missing: approximately 37–51%
- Several equipment variables missing: approximately 58–82%

The inspection script currently reports the site as Unknown because
the folder name uses "Alva_data" while the file uses "Alava".
The dataset itself is identifiable as Alava.

### Navarra compartment 0

File: Navarra_comp0_15min.csv

- Observations: 168,668
- Columns: 8
- Time range: 2021-05-11 to 2026-03-03
- Sampling: 15 minutes
- Duplicate rows: 0

Important variables:

- DB_TEMP_INT_Navarra_comp0
- REL_HUM_INT_Navarra_comp0
- VENTIL_TEMP_Navarra_comp0
- WINDOW_0_Navarra_comp0
- SHADE_SCREEN_Navarra_comp0
- HEATERS_Navarra_comp0
- DEST_Navarra_comp0

Data quality observations:

- Indoor temperature missing: 6.25%
- Indoor relative humidity missing: 25.80%
- Window position missing: 64.39%
- Heater state missing: 90.02%
- Ventilation-related temperature missing: 61.33%

### Navarra compartment 1

File: Navarra_comp1_15min.csv

- Observations: 168,572
- Columns: 7
- Time range: 2021-05-12 to 2026-03-03
- Sampling: 15 minutes
- Duplicate rows: 0

Important variables:

- DB_TEMP_INT_Navarra_comp1
- REL_HUM_INT_Navarra_comp1
- VENTIL_TEMP_Navarra_comp1
- WINDOW_0_Navarra_comp1
- SHADE_SCREEN_Navarra_comp1
- HEATERS_Navarra_comp1

Data quality observations:

- Indoor temperature missing: 6.79%
- Indoor relative humidity missing: 30.82%
- Window position missing: 64.07%
- Heater state missing: 80.97%

### Navarra outdoor weather

File: Navarra_meteo_15min.csv

- Observations: 168,668
- Columns: 14
- Time range: 2021-05-11 to 2026-03-03
- Sampling: 15 minutes
- Duplicate rows: 0

Important variables:

- DB_TEMP_EXT_Navarra_meteo
- REL_HUM_EXT_Navarra_meteo
- WIND_DIRECTION_Navarra_meteo
- WIND_VELOCITY_MEAN_Navarra_meteo
- WIND_VELOCITY_MAX_Navarra_meteo
- WIND_VELOCITY_MIN_Navarra_meteo
- RADIATION_MEAN_Navarra_meteo
- RADIATION_MAX_Navarra_meteo
- RADIATION_MIN_Navarra_meteo
- ACCUMULATED_RADIATION_MEAN_Navarra_meteo
- RAIN_Navarra_meteo

Data quality observations:

- Outdoor temperature missing: 4.65%
- Outdoor relative humidity missing: 6.70%
- Wind speed variables missing: approximately 24%
- Radiation variables missing: approximately 38–51%
- Rain missing: 84.18%

### Cartagena compartment 0

File: Cartagena_comp0_15min.csv

- Observations: 69,792
- Columns: 12
- Time range: 2024-03-06 to 2026-03-03
- Sampling: 15 minutes
- Duplicate rows: 0

Important variables:

- DB_TEMP_INT_Cartagena_comp0
- REL_HUM_INT_Cartagena_comp0
- WB_TEMP_Cartagena_comp0
- HUM_Cartagena_comp0
- VPD_Cartagena_comp0
- WATER_DEF_Cartagena_comp0
- WINDOW_0_Cartagena_comp0
- WINDOW_1_Cartagena_comp0
- WINDOW_2_Cartagena_comp0
- VENTIL_TEMP_Cartagena_comp0
- DEST_Cartagena_comp0

Data quality observations:

- Indoor temperature missing: 4.05%
- Indoor relative humidity missing: 60.35%
- Wet-bulb temperature missing: 4.36%
- HUM missing: 10.69%
- VPD missing: 60.09%
- Window positions missing: approximately 77–81%

### Cartagena compartment 1

File: Cartagena_comp1_15min.csv

- Observations: 69,792
- Columns: 14
- Time range: 2024-03-06 to 2026-03-03
- Sampling: 15 minutes
- Duplicate rows: 0

Important variables:

- DB_TEMP_INT_Cartagena_comp1
- REL_HUM_INT_Cartagena_comp1
- WB_TEMP_Cartagena_comp1
- HUM_Cartagena_comp1
- VPD_Cartagena_comp1
- WATER_DEF_Cartagena_comp1
- WINDOW_0_Cartagena_comp1 through WINDOW_4_Cartagena_comp1
- VENTIL_TEMP_Cartagena_comp1
- DEST_Cartagena_comp1

Data quality observations:

- Indoor temperature missing: 3.87%
- Indoor relative humidity missing: 32.62%
- Wet-bulb temperature missing: 4.51%
- HUM missing: 11.63%
- VPD missing: 31.60%
- Window positions missing: approximately 78–81%

### Cartagena compartment 2

File: Cartagena_comp2_15min.csv

- Observations: 69,792
- Columns: 14
- Time range: 2024-03-06 to 2026-03-03
- Sampling: 15 minutes
- Duplicate rows: 0

Important variables:

- DB_TEMP_INT_Cartagena_comp2
- REL_HUM_INT_Cartagena_comp2
- WB_TEMP_Cartagena_comp2
- HUM_Cartagena_comp2
- VPD_Cartagena_comp2
- WATER_DEF_Cartagena_comp2
- WINDOW_0_Cartagena_comp2 through WINDOW_4_Cartagena_comp2
- VENTIL_TEMP_Cartagena_comp2
- DEST_Cartagena_comp2

Data quality observations:

- Indoor temperature missing: 4.80%
- Indoor relative humidity missing: 47.61%
- Wet-bulb temperature missing: 4.50%
- HUM missing: 10.76%
- VPD missing: 45.62%
- Window positions missing: approximately 78–81%

### Cartagena outdoor weather

File: Cartagena_meteo_15min.csv

- Observations: 69,793
- Columns: 14
- Time range: 2024-03-06 to 2026-03-03
- Sampling: 15 minutes
- Duplicate rows: 0

Important variables:

- DB_TEMP_EXT_Cartagena_meteo
- REL_HUM_EXT_Cartagena_meteo
- WIND_DIRECTION_Cartagena_meteo
- WIND_VELOCITY_MEAN_Cartagena_meteo
- WIND_VELOCITY_MAX_Cartagena_meteo
- WIND_VELOCITY_MIN_Cartagena_meteo
- RADIATION_MEAN_Cartagena_meteo
- RADIATION_MAX_Cartagena_meteo
- RADIATION_MIN_Cartagena_meteo
- ACCUMULATED_RADIATION_MEAN_Cartagena_meteo
- RAIN_Cartagena_meteo

Data quality observations:

- Outdoor temperature missing: 2.70%
- Outdoor relative humidity missing: 19.22%
- Wind speed variables missing: approximately 17%
- Radiation variables missing: approximately 37–50%
- Rain missing: 83.82%

## 5. Main variable groups

### Indoor climate

- DB_TEMP_INT: indoor dry-bulb temperature
- REL_HUM_INT: indoor relative humidity
- WB_TEMP: wet-bulb temperature
- VPD: vapor pressure deficit
- HUM: humidity-related variable; exact definition must be verified
- WATER_DEF: water deficit-related variable; exact definition and unit must be verified

### Outdoor climate

- DB_TEMP_EXT: outdoor dry-bulb temperature
- REL_HUM_EXT: outdoor relative humidity
- RADIATION: solar radiation
- ACCUMULATED_RADIATION: accumulated solar radiation
- WIND_VELOCITY: wind speed
- WIND_DIRECTION: wind direction
- RAIN: rain indicator

### Equipment and control

- WINDOW_n: greenhouse window-related position
- SHADE_SCREEN: shading screen position
- HEATERS: heater state
- VENTIL_TEMP: ventilation-related temperature variable
- ACT_FORCED_VENT_STAGE: forced ventilation stage
- PIPE_TEMP: heating pipe temperature
- FLUID_TEMP: heating fluid temperature
- 3_WAY_PIPE_VALVE: three-way pipe valve position
- CALC_HEAT_TEMP: calculated heating temperature
- DEST: unresolved variable requiring documentation

Important:
The variable descriptions above are preliminary interpretations based on
column names. Units, encoding, control semantics and exact definitions
must be verified using the official dataset documentation before final
feature engineering.

## 6. Data quality findings

Positive findings:

- All eight expected processed CSV files were discovered.
- No duplicate rows were detected.
- No invalid timestamps were detected.
- Most observations follow a 15-minute interval.
- Indoor temperature measurements are relatively complete.
- Navarra provides the longest historical coverage.
- The files contain both climate and equipment-related measurements.

Issues:

- Missing values are substantial in several variables.
- Actuator and control variables have especially high missingness.
- Radiation and accumulated radiation measurements have many missing
  observations.
- Time coverage differs between sites.
- Variable availability differs between compartments.
- Some variables have unclear definitions and units.
- Alava site identification needs a small inspection-script correction.
- Timestamp timezone information has not yet been verified.

Missing values must not automatically be replaced with zero.
Zero may represent a real physical measurement or a legitimate
actuator state.

## 7. Initial ML suitability

### Module 1: Climate Forecasting

Objective:

Predict indoor air temperature and relative humidity at:

- 15 minutes
- 30 minutes
- 60 minutes

With 15-minute observations, these correspond to 1, 2 and 4 future
time steps.

Potential targets:

- DB_TEMP_INT
- REL_HUM_INT

Potential inputs:

- Historical indoor temperature
- Historical indoor humidity
- Outdoor temperature
- Outdoor humidity
- Solar radiation
- Wind speed
- Time of day
- Day of year
- Equipment variables, where sufficiently complete

Initial recommendation:

Start with Navarra and Alava because they offer relatively long
time coverage and usable indoor temperature observations.

Cartagena can be used as additional data and for generalization
experiments. Its indoor humidity variables require more careful
missing-data treatment.

### Module 2: Risk Classification

Objective:

Classify greenhouse climate into:

- OPTIMAL
- WARNING
- CRITICAL

The inspected CSV files do not contain verified labels for these
three classes.

Labels will therefore need to be derived from documented,
crop-specific environmental thresholds.

These derived labels must be described as rule-generated labels,
not expert-confirmed ground truth.

The crop associated with each original dataset must be verified
before assigning crop-specific thresholds.

### Module 3: Anomaly Detection

Objective:

Detect unusual climate, sensor and equipment behavior.

Potential anomalies:

- Sudden temperature changes
- Unusual humidity behavior
- Stuck sensor readings
- Implausible sensor values
- Inconsistent indoor/outdoor measurements
- Unusual window or heating behavior
- Equipment commands that do not produce expected environmental
  responses

The dataset offers useful historical observations, but missing
actuator values limit some equipment anomaly use cases.

Unsupervised anomaly detection can initially use reliable
environmental variables.

Controlled sensor and actuator faults can later be injected into
the AgriTwin simulator to evaluate anomaly detection behavior.

## 8. Initial file priorities

High priority:

- Navarra_comp0_15min.csv
- Navarra_comp1_15min.csv
- Navarra_meteo_15min.csv
- Alava_15min.csv
- Cartagena_meteo_15min.csv

Additional data:

- Cartagena_comp0_15min.csv
- Cartagena_comp1_15min.csv
- Cartagena_comp2_15min.csv

All eight files should be preserved.

This priority is an initial recommendation, not a final decision
to exclude any file.

## 9. Data preparation rules

Before model training:

1. Parse dateTime into a proper datetime type.
2. Sort observations chronologically.
3. Check missing time intervals.
4. Check timezone and daylight-saving behavior.
5. Verify units and variable definitions.
6. Measure missingness again after time alignment.
7. Identify constant and suspicious variables.
8. Investigate missing-value patterns.
9. Avoid filling missing values with zero without justification.
10. Avoid merging different sites before mapping their variables.
11. Avoid random train/test splits for time-series forecasting.
12. Use chronological training, validation and test periods.
13. Prevent future information from leaking into model features.

Original CSV files must remain unchanged.
All cleaning and transformation should happen in derived datasets.

## 10. Decisions and open questions

Current decisions:

- NUTRICONTROL is a primary real-world climate dataset for AgriTwin.
- All eight processed CSV files are retained.
- Navarra and Alava are initial forecasting priorities.
- Cartagena remains valuable for additional evaluation.
- No files will be automatically concatenated.
- Variable mapping must be completed before multi-site training.
- Missing values must be handled according to their meaning.
- Risk labels must be explicitly documented as derived labels.

Open questions:

- What are the exact units for all radiation variables?
- What are the units of wind velocity?
- What is the exact definition of HUM?
- What does DEST represent?
- What is the precise meaning of VENTIL_TEMP?
- What is the meaning and encoding of WATER_DEF?
- Are WINDOW_n values percentages?
- What is the exact meaning of HEATERS and its 0/1 encoding?
- Are timestamps local time or UTC?
- What crops are cultivated at each site?
- Are missing equipment values caused by unavailable sensors,
  inactive equipment, or missing records?

These questions must be resolved from the dataset README,
official documentation or further data investigation.

## 11. Next phase recommendations

The next data work should focus on:

1. Inspecting the official dataset documentation and README.
2. Creating a verified data dictionary.
3. Mapping equivalent variables across Alava, Navarra and Cartagena.
4. Checking timestamp alignment between compartment and weather files.
5. Analyzing missing-value patterns.
6. Selecting the initial forecasting training dataset.
7. Defining a reproducible time-series preparation pipeline.

Do not begin model training or change the project architecture
until these data decisions have been reviewed.

## 12. AgriTwin relationship

NUTRICONTROL provides real greenhouse behavior.

AgriTwin will use this information as a reference for developing
a configurable virtual greenhouse environment.

The simulator will not simply replay the CSV files. It will
represent configurable greenhouses, compartments, sensors,
actuators, environmental conditions and equipment behavior.

The dataset supports realistic modeling decisions and ML
development, while the simulator will independently generate
controllable virtual telemetry and fault scenarios.
