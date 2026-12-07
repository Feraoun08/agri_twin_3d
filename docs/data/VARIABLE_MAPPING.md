
# AgriTwin — NUTRICONTROL Cross-Site Variable Mapping

## 1. Purpose

This document maps equivalent or potentially equivalent variables
across the three NUTRICONTROL greenhouse sites.

The objective is to establish a normalized schema for future
data preparation and ML development.

The mapping is based on the inspected CSV column names.

A mapping indicates a candidate relationship, not proof that
the measurements have identical units or definitions.

## 2. Site and compartment structure

| Site | Indoor datasets | Outdoor dataset |
|---|---|---|
| Alava | Alava_15min.csv | Included in the same file |
| Navarra | comp0, comp1 | Navarra_meteo_15min.csv |
| Cartagena | comp0, comp1, comp2 | Cartagena_meteo_15min.csv |

Alava currently has one combined file.

Navarra and Cartagena have separate compartment and meteorological
files.

Each observation must retain its original site and compartment.

## 3. Indoor climate mapping

| Normalized variable | Alava | Navarra comp0 | Navarra comp1 | Cartagena comp0 | Cartagena comp1 | Cartagena comp2 |
|---|---|---|---|---|---|---|
| timestamp | dateTime | dateTime | dateTime | dateTime | dateTime | dateTime |
| indoor_temperature | DB_TEMP_INT_Alava | DB_TEMP_INT_Navarra_comp0 | DB_TEMP_INT_Navarra_comp1 | DB_TEMP_INT_Cartagena_comp0 | DB_TEMP_INT_Cartagena_comp1 | DB_TEMP_INT_Cartagena_comp2 |
| indoor_relative_humidity | REL_HUM_INT_Alava | REL_HUM_INT_Navarra_comp0 | REL_HUM_INT_Navarra_comp1 | REL_HUM_INT_Cartagena_comp0 | REL_HUM_INT_Cartagena_comp1 | REL_HUM_INT_Cartagena_comp2 |
| indoor_wet_bulb_temperature | Not found | Not found | Not found | WB_TEMP_Cartagena_comp0 | WB_TEMP_Cartagena_comp1 | WB_TEMP_Cartagena_comp2 |
| humidity_measurement | Not found | Not found | Not found | HUM_Cartagena_comp0 | HUM_Cartagena_comp1 | HUM_Cartagena_comp2 |
| vapor_pressure_deficit | Not found | Not found | Not found | VPD_Cartagena_comp0 | VPD_Cartagena_comp1 | VPD_Cartagena_comp2 |
| water_deficit | Not found | Not found | Not found | WATER_DEF_Cartagena_comp0 | WATER_DEF_Cartagena_comp1 | WATER_DEF_Cartagena_comp2 |

## 4. Outdoor weather mapping

| Normalized variable | Alava | Navarra | Cartagena |
|---|---|---|---|
| timestamp | dateTime | dateTime | dateTime |
| outdoor_temperature | DB_TEMP_EXT_Alava | DB_TEMP_EXT_Navarra_meteo | DB_TEMP_EXT_Cartagena_meteo |
| outdoor_relative_humidity | REL_HUM_EXT_Alava | REL_HUM_EXT_Navarra_meteo | REL_HUM_EXT_Cartagena_meteo |
| wind_direction | WIND_DIRECTION_Alava | WIND_DIRECTION_Navarra_meteo | WIND_DIRECTION_Cartagena_meteo |
| wind_speed_mean | WIND_VELOCITY_MEAN_Alava | WIND_VELOCITY_MEAN_Navarra_meteo | WIND_VELOCITY_MEAN_Cartagena_meteo |
| wind_speed_max | WIND_VELOCITY_MAX_Alava | WIND_VELOCITY_MAX_Navarra_meteo | WIND_VELOCITY_MAX_Cartagena_meteo |
| wind_speed_min | WIND_VELOCITY_MIN_Alava | WIND_VELOCITY_MIN_Navarra_meteo | WIND_VELOCITY_MIN_Cartagena_meteo |
| solar_radiation_mean | RADIATION_MEAN_Alava | RADIATION_MEAN_Navarra_meteo | RADIATION_MEAN_Cartagena_meteo |
| solar_radiation_max | RADIATION_MAX_Alava | RADIATION_MAX_Navarra_meteo | RADIATION_MAX_Cartagena_meteo |
| solar_radiation_min | RADIATION_MIN_Alava | RADIATION_MIN_Navarra_meteo | RADIATION_MIN_Cartagena_meteo |
| accumulated_solar_radiation_mean | ACCUMULATED_RADIATION_MEAN_Alava | ACCUMULATED_RADIATION_MEAN_Navarra_meteo | ACCUMULATED_RADIATION_MEAN_Cartagena_meteo |
| accumulated_solar_radiation_max | ACCUMULATED_RADIATION_MAX_Alava | ACCUMULATED_RADIATION_MAX_Navarra_meteo | ACCUMULATED_RADIATION_MAX_Cartagena_meteo |
| accumulated_solar_radiation_min | ACCUMULATED_RADIATION_MIN_Alava | ACCUMULATED_RADIATION_MIN_Navarra_meteo | ACCUMULATED_RADIATION_MIN_Cartagena_meteo |
| rain_indicator | RAIN_Alava | RAIN_Navarra_meteo | RAIN_Cartagena_meteo |

## 5. Equipment and control mapping

| Normalized variable | Alava | Navarra | Cartagena |
|---|---|---|---|
| window_position | WINDOW_0, WINDOW_1 | WINDOW_0 | WINDOW_0 through WINDOW_4 |
| shade_screen_position | SHADE_SCREEN | SHADE_SCREEN | Not found |
| heater_state | Not found | HEATERS | Not found |
| ventilation_temperature | VENTIL_TEMP | VENTIL_TEMP | VENTIL_TEMP |
| forced_ventilation_stage | ACT_FORCED_VENT_STAGE | Not found | Not found |
| pipe_temperature | PIPE_TEMP | Not found | Not found |
| fluid_temperature_mean | FLUID_TEMP_MEAN | Not found | Not found |
| fluid_temperature_max | FLUID_TEMP_MAX | Not found | Not found |
| fluid_temperature_min | FLUID_TEMP_MIN | Not found | Not found |
| three_way_pipe_valve_position | 3_WAY_PIPE_VALVE | Not found | Not found |
| calculated_heating_temperature | CALC_HEAT_TEMP | Not found | Not found |
| unresolved_dest | Not found | DEST | DEST |

Note:

The mapping of VENTIL_TEMP is provisional. Similar column names
do not prove identical meanings.

DEST is unresolved and must not be used as a meaningful model
feature until documented.

## 6. Important structural differences

### Alava

- One combined file contains indoor and outdoor measurements.
- Has more heating and fluid-system variables.
- Includes forced ventilation stage.
- Has two window-related variables.
- Does not have separate compartment files in the current download.

### Navarra

- Two indoor compartments.
- Separate outdoor weather file.
- Contains heater state and shading screen variables.
- The two compartments do not have exactly the same missing-value
  patterns or columns.

### Cartagena

- Three indoor compartments.
- Separate outdoor weather file.
- Contains additional variables such as VPD, WB_TEMP and WATER_DEF.
- Contains several window variables per compartment.
- Does not provide the same equipment variable coverage as Alava
  or Navarra.

## 7. Recommended normalized data structure

For future processing, use a long-form structure with explicit
site and compartment identifiers.

Suggested columns:

- timestamp
- site_id
- compartment_id
- indoor_temperature
- indoor_relative_humidity
- indoor_wet_bulb_temperature
- humidity_measurement
- vapor_pressure_deficit
- water_deficit
- outdoor_temperature
- outdoor_relative_humidity
- wind_direction
- wind_speed_mean
- wind_speed_max
- wind_speed_min
- solar_radiation_mean
- solar_radiation_max
- solar_radiation_min
- accumulated_solar_radiation_mean
- rain_indicator
- window positions
- shading screen position
- heater state
- ventilation-related measurements
- other site-specific equipment measurements

Missing values must remain missing when a variable is unavailable
for a site.

Do not invent values to make all sites have identical columns.

Do not discard site-specific variables simply because they do
not exist at other sites.

## 8. Rules for future multi-site training

1. Preserve site_id and compartment_id.
2. Keep original timestamps.
3. Verify units before combining equivalent variables.
4. Align indoor and outdoor measurements by timestamp.
5. Do not use future weather observations as forecasting inputs.
6. Do not assume a missing actuator measurement means OFF.
7. Keep site-specific variables available where useful.
8. Use chronological train, validation and test splits.
9. Evaluate whether a model trained on one site generalizes
   to another site.
10. Record all transformations and variable exclusions.

## 9. Current mapping confidence

High confidence in conceptual equivalence:

- DB_TEMP_INT across sites
- REL_HUM_INT across sites
- DB_TEMP_EXT across sites
- REL_HUM_EXT across sites
- WIND_DIRECTION across sites
- WIND_VELOCITY_* across sites
- RADIATION_* across sites

Still requires unit and definition verification:

- VENTIL_TEMP
- ACCUMULATED_RADIATION_*
- RAIN
- WINDOW_*
- SHADE_SCREEN
- HEATERS

Unresolved:

- HUM
- DEST
- WATER_DEF

## 10. Next actions

Before model preparation:

1. Verify official variable definitions and units.
2. Investigate timestamp alignment between indoor and weather files.
3. Check whether the outdoor and indoor records share the same
   timezone and sampling convention.
4. Analyze missing-value patterns.
5. Decide which sites and compartments are suitable for the
   first forecasting dataset.
6. Establish the final normalized data schema.
