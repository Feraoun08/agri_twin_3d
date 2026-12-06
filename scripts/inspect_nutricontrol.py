
from pathlib import Path
import json
from datetime import datetime

import pandas as pd
import numpy as np



# CONFIGURATION


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
OUTPUT_DIR = DATA_DIR / "inspection"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

MAX_PREVIEW_ROWS = 5



# DISCOVER PROCESSED FILES ONLY



def discover_files():
    files = []

    site_folders = [
        "Alva_data",
        "Navarra_data",
        "Cartagena_data"
    ]

    for folder_name in site_folders:
        folder = DATA_DIR / folder_name

        if not folder.exists():
            print(f"WARNING: Folder not found: {folder}")
            continue

        files.extend(
            path for path in folder.rglob("*")
            if path.is_file()
            and path.suffix.lower() == ".csv"
        )

    return sorted(files)

    files = []

    for path in DATA_DIR.rglob("*.csv"):
        if OUTPUT_DIR in path.parents:
            continue

        if any(
            parent.name.lower() == "clean_data"
            for parent in path.parents
        ):
            files.append(path)

    return sorted(files)


def identify_site(path):
    for parent in path.parents:
        name = parent.name.lower()

        if name == "alava_data":
            return "Alava"

        if name == "navarra_data":
            return "Navarra"

        if name == "cartagena_data":
            return "Cartagena"

    return "Unknown"



# LOAD CSV


def load_csv(path):
    return pd.read_csv(
        path,
        sep=None,
        engine="python",
        encoding="utf-8",
        
    )



# INSPECT A DATAFRAME


def inspect_file(path):
    df = load_csv(path)

    site = identify_site(path)

    report = {
        "file": str(path.relative_to(ROOT)),
        "site": site,
        "size_mb": round(path.stat().st_size / (1024 ** 2), 3),
        "rows": int(len(df)),
        "columns_count": int(len(df.columns)),
        "memory_mb": round(
            df.memory_usage(deep=True).sum() / (1024 ** 2), 3
        ),
        "duplicate_rows": int(df.duplicated().sum()),
        "columns": [],
        "timestamp_analysis": {},
        "preview": df.head(MAX_PREVIEW_ROWS).astype(str).to_dict(
            orient="records"
        )
    }

    # -----------------------------------------------------
    # COLUMN ANALYSIS
    # -----------------------------------------------------

    for column in df.columns:
        series = df[column]

        detail = {
            "name": str(column),
            "dtype": str(series.dtype),
            "missing": int(series.isna().sum()),
            "missing_percent": round(
                series.isna().mean() * 100, 2
            ),
            "unique_values": int(series.nunique(dropna=True)),
            "constant": series.nunique(dropna=True) <= 1
        }

        if pd.api.types.is_numeric_dtype(series):
            values = series.dropna()

            if not values.empty:
                detail["statistics"] = {
                    "min": float(values.min()),
                    "max": float(values.max()),
                    "mean": float(values.mean()),
                    "median": float(values.median()),
                    "std": (
                        float(values.std())
                        if len(values) > 1 else None
                    )
                }
        else:
            detail["examples"] = [
                str(x) for x in series.dropna().unique()[:5]
            ]

        report["columns"].append(detail)

    # -----------------------------------------------------
    # TIMESTAMP ANALYSIS
    # -----------------------------------------------------

    possible_time_columns = [
        col for col in df.columns
        if any(word in str(col).lower() for word in [
            "date", "time", "timestamp", "datetime"
        ])
    ]

    report["possible_time_columns"] = [
        str(c) for c in possible_time_columns
    ]

    for column in possible_time_columns:

        parsed = pd.to_datetime(
            df[column],
            errors="coerce"
        )

        valid = parsed.dropna()

        if valid.empty:
            continue

        sorted_dates = valid.sort_values()
        differences = sorted_dates.diff().dropna()

        report["timestamp_analysis"][str(column)] = {
            "valid_timestamps": int(len(valid)),
            "invalid_timestamps": int(parsed.isna().sum()),
            "duplicate_timestamps": int(valid.duplicated().sum()),
            "first_timestamp": str(valid.min()),
            "last_timestamp": str(valid.max()),
            "common_intervals": [
                {
                    "interval": str(interval),
                    "count": int(count)
                }
                for interval, count in
                differences.value_counts().head(10).items()
            ]
        }

    return report



# MAIN


def main():

    files = discover_files()

    print("=" * 75)
    print("NUTRICONTROL PROCESSED DATA INSPECTION")
    print("=" * 75)

    print(f"\nFound {len(files)} processed CSV files.\n")

    complete_report = {
        "inspection_date": datetime.now().isoformat(),
        "dataset": "NUTRICONTROL",
        "files_found": len(files),
        "files": [],
        "errors": []
    }

    for path in files:

        print("-" * 75)
        print("FILE:", path.relative_to(ROOT))

        try:
            result = inspect_file(path)

            complete_report["files"].append(result)

            print("Site:", result["site"])
            print(
                f"Shape: {result['rows']} rows x "
                f"{result['columns_count']} columns"
            )
            print("Size:", result["size_mb"], "MB")
            print("Duplicate rows:", result["duplicate_rows"])

            print("\nColumns:")
            for column in result["columns"]:
                print(
                    f"  {column['name']} "
                    f"({column['dtype']}) - "
                    f"Missing: {column['missing_percent']}%"
                )

        except Exception as exc:

            complete_report["errors"].append({
                "file": str(path.relative_to(ROOT)),
                "error": str(exc)
            })

            print("ERROR:", exc)

    # -----------------------------------------------------
    # SAVE JSON
    # -----------------------------------------------------

    json_path = OUTPUT_DIR / "nutricontrol_inspection.json"

    with open(json_path, "w", encoding="utf-8") as file:
        json.dump(
            complete_report,
            file,
            indent=4,
            ensure_ascii=False,
            default=str
        )

    # -----------------------------------------------------
    # SAVE TEXT REPORT
    # -----------------------------------------------------

    text_path = OUTPUT_DIR / "nutricontrol_inspection.txt"

    with open(text_path, "w", encoding="utf-8") as file:

        file.write("NUTRICONTROL INSPECTION REPORT\n")
        file.write(f"Date: {complete_report['inspection_date']}\n")
        file.write(f"Files found: {len(files)}\n")

        for item in complete_report["files"]:

            file.write("\n" + "=" * 70 + "\n")
            file.write(f"FILE: {item['file']}\n")
            file.write(f"SITE: {item['site']}\n")
            file.write(
                f"SHAPE: {item['rows']} x {item['columns_count']}\n"
            )
            file.write(
                f"DUPLICATE ROWS: {item['duplicate_rows']}\n"
            )

            for col in item["columns"]:
                file.write(
                    f"\n{col['name']} ({col['dtype']})\n"
                )
                file.write(
                    f"Missing: {col['missing']} "
                    f"({col['missing_percent']}%)\n"
                )
                file.write(
                    f"Unique values: {col['unique_values']}\n"
                )

                if "statistics" in col:
                    file.write(
                        f"Statistics: {col['statistics']}\n"
                    )

                if "examples" in col:
                    file.write(
                        f"Examples: {col['examples']}\n"
                    )

            file.write(
                "\nTIMESTAMP ANALYSIS:\n"
                + str(item["timestamp_analysis"]) + "\n"
            )

        if complete_report["errors"]:
            file.write("\nERRORS:\n")
            for error in complete_report["errors"]:
                file.write(str(error) + "\n")

    print("\n" + "=" * 75)
    print("INSPECTION COMPLETED")
    print("=" * 75)
    print("JSON:", json_path)
    print("TEXT:", text_path)

    if not files:
        print(
            "\nWARNING: No clean_data CSV files found. "
            "Check the folder structure."
        )


if __name__ == "__main__":
    main()
