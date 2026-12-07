
## Confirmed NUTRICONTROL Variables

| Original variable pattern | Normalized variable | Meaning | Unit | Category |
|---|---|---|---|---|
| DB_TEMP_INT_* | indoor_temperature | Indoor dry-bulb air temperature | °C | Environmental |
| REL_HUM_INT_* | indoor_relative_humidity | Indoor relative humidity | % | Environmental |
| HUM_* | absolute_humidity | Absolute humidity | g/m³ | Environmental |
| WATER_DEF_* | water_deficit | Difference between saturation and actual humidity | g/m³ | Environmental |
| VPD_* | vapor_pressure_deficit | Vapor pressure deficit | kPa | Environmental |
| WB_TEMP_* | wet_bulb_temperature | Wet-bulb air temperature | °C | Environmental |
| DEST_* | destratification_fan_status | Air-mixing fan operational status | ON/OFF | Actuator |
| HEATERS_* | heater_status | Heating system operational status | ON/OFF | Actuator |
| ACT_FORCED_VENT_STAGE_* | forced_ventilation_stage | Active forced ventilation stage | 0–7 | Actuator |
| SHADE_SCREEN_* | shade_screen_position | Thermal/shading screen deployment | % | Actuator |
| WINDOW_n_* | window_position | Greenhouse window opening position | % | Actuator |
| VENTIL_TEMP_* | ventilation_temperature_setpoint | Temperature threshold used to activate ventilation | °C | Control setpoint |
| CALC_HEAT_TEMP_* | heating_temperature_setpoint | Calculated heating activation setpoint | °C | Control setpoint |
| PIPE_TEMP_* | heating_pipe_temperature | Heating pipe temperature | °C | Environmental / equipment |
| FLUID_TEMP_* | heating_fluid_temperature | Heat-transfer fluid temperature | °C | Environmental / equipment |
| 3_WAY_PIPE_VALVE_* | three_way_valve_position | Three-way heating valve position | % | Actuator |
| DB_TEMP_EXT_* | outdoor_temperature | Outdoor dry-bulb temperature | °C | Meteorological |
| REL_HUM_EXT_* | outdoor_relative_humidity | Outdoor relative humidity | % | Meteorological |
| WIND_VELOCITY_* | wind_speed | Outdoor wind speed | km/h | Meteorological |
| WIND_DIRECTION_* | wind_direction | Direction from which wind originates | degrees | Meteorological |
| RADIATION_* | solar_radiation | Incoming solar radiation | W/m² | Meteorological |
| ACCUMULATED_RADIATION_* | accumulated_solar_radiation | Daily accumulated solar radiation | Wh/m² | Meteorological |
| RAIN_* | rainfall_indicator | Rainfall occurrence indicator | Binary | Meteorological |

### Data interpretation rules

- HUM and REL_HUM_INT represent different physical quantities. Never treat them as interchangeable.
- DEST represents a destratification fan, not a general ventilation actuator.
- VENTIL_TEMP is a ventilation activation setpoint, not a measured indoor temperature.
- WATER_DEF is a humidity deficit measurement, not a soil-water measurement.
- Keep individual WINDOW_n variables distinguishable.
- Do not replace missing actuator states with OFF automatically.
- Do not replace missing rainfall values with zero automatically.
- Preserve the original measurements and timestamps.
