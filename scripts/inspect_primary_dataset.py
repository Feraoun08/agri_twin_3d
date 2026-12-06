
from pathlib import Path
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "distribution_equipment_risk_dataset.csv"
OUTPUT_DIR = ROOT / "data" / "inspection"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(DATA_PATH)

print("=" * 75)
print("PRIMARY DATASET: DETAILED INSPECTION")
print("=" * 75)

print("\n1. DATASET DIMENSIONS")
print(df.shape)

print("\n2. FIRST 10 ROWS")
print(df.head(10).to_string(index=False))

print("\n3. DATA TYPES")
print(df.dtypes.to_string())

print("\n4. MISSING VALUES")
missing = pd.DataFrame({
    "missing_count": df.isna().sum(),
    "missing_percent": df.isna().mean() * 100
})
print(missing.to_string())

print("\n5. DUPLICATES")
print("Duplicate rows:", df.duplicated().sum())
print("Duplicate equipment/timestamp pairs:",
      df.duplicated(["equipment_id", "timestamp"]).sum())

print("\n6. NUMERICAL STATISTICS")
print(df.describe(include="number").T.to_string())

print("\n7. CATEGORICAL DISTRIBUTIONS")
for col in df.select_dtypes(include=["object", "category"]).columns:
    print(f"\n{col}")
    print(df[col].value_counts(dropna=False).to_string())

print("\n8. TARGET DISTRIBUTIONS")

for target in ["risk_level", "risk_score"]:
    if target in df.columns:
        print(f"\n{target}")
        print(df[target].value_counts(dropna=False).to_string())

print("\n9. EQUIPMENT DISTRIBUTION")
print(df["equipment_type"].value_counts(dropna=False).to_string())

print("\n10. TIMESTAMP ANALYSIS")
df["timestamp_parsed"] = pd.to_datetime(
    df["timestamp"], errors="coerce"
)

print("Invalid timestamps:", df["timestamp_parsed"].isna().sum())
print("First timestamp:", df["timestamp_parsed"].min())
print("Last timestamp:", df["timestamp_parsed"].max())

print("\nRecords per equipment:")
print(df.groupby("equipment_id").size().describe().to_string())

print("\n11. RISK SCORE BY RISK LEVEL")
if {"risk_score", "risk_level"}.issubset(df.columns):
    print(
        df.groupby("risk_level")["risk_score"]
        .agg(["count", "min", "max", "mean", "std"])
        .to_string()
    )

print("\n12. CORRELATIONS WITH RISK SCORE")
numeric = df.select_dtypes(include="number")
if "risk_score" in numeric.columns:
    print(
        numeric.corr()["risk_score"]
        .sort_values(ascending=False)
        .to_string()
    )

print("\n13. CONSTANT AND NEAR-CONSTANT FEATURES")
for col in df.columns:
    unique = df[col].nunique(dropna=True)
    if unique <= 1:
        print(f"{col}: {unique} unique value(s)")

print("\n14. POSSIBLE RISK LABEL RELATIONSHIP")
if {"risk_score", "risk_level"}.issubset(df.columns):
    print(
        pd.crosstab(
            df["risk_level"],
            pd.qcut(
                df["risk_score"],
                q=5,
                duplicates="drop"
            )
        ).to_string()
    )

print("\n15. REPORT EXPORT")

report_path = OUTPUT_DIR / "primary_dataset_detailed_report.txt"

with open(report_path, "w", encoding="utf-8") as f:
    f.write("PRIMARY DATASET DETAILED REPORT\n\n")
    f.write(f"Shape: {df.shape}\n\n")
    f.write("COLUMNS:\n")
    f.write(str(list(df.columns)))
    f.write("\n\nSTATISTICS:\n")
    f.write(df.describe(include="all").to_string())
    f.write("\n\nMISSING VALUES:\n")
    f.write(missing.to_string())
    f.write("\n\nRISK DISTRIBUTION:\n")

    if "risk_level" in df.columns:
        f.write(df["risk_level"].value_counts().to_string())

print("Report saved to:", report_path)
print("\nINSPECTION COMPLETED")
