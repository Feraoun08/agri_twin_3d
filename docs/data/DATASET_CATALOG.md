
# AgriTwin — Dataset Catalog

## 1. Purpose

This catalog lists the datasets available to AgriTwin and documents their intended use.

Original datasets must remain unchanged. Any cleaned, transformed, or merged data must be stored separately.

## 2. Primary Dataset: NUTRICONTROL

**Name:** Multi-Site Greenhouse Climate Dataset (Spain)  
**Version:** 1.0.0  
**Repository:** https://github.com/SmartGreenHouses/NUTRICONTROL_datasets  
**Zenodo:** https://zenodo.org/records/21037154  
**License:** Creative Commons Attribution 4.0 International (CC BY 4.0)  
**Resolution:** Processed measurements at 15-minute intervals.

### Site information

| Site ID | Crop | Compartments | Climate region |
|---|---|---:|---|
| Alava | Potato | 1 | Temperate |
| Navarra | Cherry trees / ornamental flowers | 2 | Temperate |
| Cartagena | Canary tomato | 3 | Arid / hot steppe |

### Local files

| Local path | Description |
|---|---|
| `data/Alva_data/Alava_15min.csv` | Álava greenhouse climate and control data |
| `data/Navarra_data/Navarra_comp0_15min.csv` | Navarra compartment 0 |
| `data/Navarra_data/Navarra_comp1_15min.csv` | Navarra compartment 1 |
| `data/Navarra_data/Navarra_meteo_15min.csv` | Navarra outdoor meteorological data |
| `data/Cartagena_data/Cartagena_comp0_15min.csv` | Cartagena compartment 0 |
| `data/Cartagena_data/Cartagena_comp1_15min.csv` | Cartagena compartment 1 |
| `data/Cartagena_data/Cartagena_comp2_15min.csv` | Cartagena compartment 2 |
| `data/Cartagena_data/Cartagena_meteo_15min.csv` | Cartagena outdoor meteorological data |

### Intended use

- Climate forecasting.
- Indoor/outdoor climate relationship analysis.
- Greenhouse actuator behaviour analysis.
- Historical anomaly detection.
- Cross-site model evaluation.

### Limitations

- Crop types differ from the complete AgriTwin reference configuration.
- Sensor and actuator availability differs between compartments.
- Some actuator and meteorological variables have high missingness.
- The dataset does not provide verified AgriTwin crop-risk labels.
- Timezone and cross-file alignment require further verification.

## 3. Complementary Dataset: BisCrop / Greenhouse Excel Files

| File | Local path | Intended use |
|---|---|---|
| Climate.xlsx | `data/Climate.xlsx` | Complementary greenhouse climate reference |
| Irrigation.xlsx | `data/Irrigation.xlsx` | Irrigation and water-management reference |
| Ventilation.xlsx | `data/Ventilation.xlsx` | Ventilation-related reference |

These files must be assessed independently before integration.

Required checks:
- Original source and experimental context.
- Variable definitions.
- Units.
- Sampling frequency.
- Timestamp availability.
- Missingness.
- Compatibility with NUTRICONTROL.

No automatic merging is authorized.

## 4. Excluded Dataset

**File:** `data/distribution_equipment_risk_dataset.csv`

This dataset concerns electrical distribution equipment risk rather than greenhouse climate or agricultural equipment.

It is excluded from the core AgriTwin ML strategy.

It may only be reconsidered if a separate, clearly justified electrical infrastructure use case is introduced.

## 5. Data Management Rules

1. Preserve original downloaded files.
2. Do not overwrite source datasets.
3. Store derived data in a separate directory.
4. Record source, processing steps, and variable transformations.
5. Keep site and compartment identifiers.
6. Do not infer units from numerical ranges alone.
7. Record missing-value handling explicitly.
8. Keep historical and simulator-generated data distinguishable.

## 6. Dataset Selection Decision

NUTRICONTROL is selected as the primary historical climate dataset.

The Excel files remain complementary sources pending further inspection.

The electrical distribution risk dataset is excluded from the core agricultural ML scope.
