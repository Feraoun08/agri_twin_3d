
from pathlib import Path
import json
import warnings
from datetime import datetime

import pandas as pd

warnings.filterwarnings("ignore")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
OUTPUT_DIR = DATA_DIR / "inspection"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

SUPPORTED_EXTENSIONS = {
    ".csv", ".xlsx", ".xls", ".parquet"
}


def load_file(path):
    extension = path.suffix.lower()

    if extension == ".csv":
        errors = []

        for separator in [",", ";", "\t"]:
            for encoding in ["utf-8", "latin1"]:
                try:
                    df = pd.read_csv(
                        path,
                        sep=separator,
                        encoding=encoding,
                        low_memory=False
                    )
                    if len(df.columns) > 1:
                        return df
                except Exception as exc:
                    errors.append(str(exc))

        raise ValueError("Could not read CSV: " + str(errors[-2:]))

    if extension in [".xlsx", ".xls"]:
        return pd.read_excel(path)

    if extension == ".parquet":
        return pd.read_parquet(path)

    raise ValueError(f"Unsupported format: {extension}")


def inspect_dataframe(df, path):
    report = {
        "file": str(path.relative_to(PROJECT_ROOT)),
        "file_size_mb": round(path.stat().st_size / (1024 ** 2), 3),
        "rows": len(df),
        "columns": len(df.columns),
        "memory_mb": round(
            df.memory_usage(deep=True).sum() / (1024 ** 2), 3
        ),
        "duplicate_rows": int(df.duplicated().sum()),
        "column_details": [],
        "datetime_analysis": {},
    }

    for column in df.columns:
        series = df[column]

        detail = {
            "name": str(column),
            "dtype": str(series.dtype),
            "missing_count": int(series.isna().sum()),
            "missing_percent": round(
                series.isna().mean() * 100, 2
            ),
            "unique_values": int(series.nunique(dropna=True)),
            "constant": series.nunique(dropna=True) <= 1,
        }

        if pd.api.types.is_numeric_dtype(series):
            numeric = series.dropna()

            if not numeric.empty:
                detail["statistics"] = {
                    "min": float(numeric.min()),
                    "max": float(numeric.max()),
                    "mean": float(numeric.mean()),
                    "median": float(numeric.median()),
                    "std": (
                        float(numeric.std())
                        if len(numeric) > 1 else None
                    ),
                }
        else:
            detail["sample_values"] = [
                str(value)
                for value in series.dropna().unique()[:5]
            ]

        report["column_details"].append(detail)

    possible_dates = [
        column for column in df.columns
        if any(word in str(column).lower() for word in [
            "date", "time", "timestamp", "datetime"
        ])
    ]

    report["possible_datetime_columns"] = [
        str(column) for column in possible_dates
    ]

    for column in possible_dates:
        parsed = pd.to_datetime(df[column], errors="coerce").dropna()

        if not parsed.empty:
            differences = parsed.sort_values().diff().dropna()

            report["datetime_analysis"][str(column)] = {
                "valid_dates": len(parsed),
                "invalid_dates": int(
                    df[column].notna().sum() - len(parsed)
                ),
                "first_timestamp": str(parsed.min()),
                "last_timestamp": str(parsed.max()),
                "common_intervals": {
                    str(k): int(v)
                    for k, v in differences.value_counts().head(5).items()
                },
            }

    report["preview"] = (
        df.head(5).astype(str).to_dict(orient="records")
    )

    return report


def main():
    report = {
        "inspection_date": datetime.now().isoformat(),
        "data_directory": str(DATA_DIR),
        "files": [],
        "errors": [],
    }

    files = sorted(
        path for path in DATA_DIR.rglob("*")
        if path.is_file()
        and path.suffix.lower() in SUPPORTED_EXTENSIONS
        and OUTPUT_DIR not in path.parents
    )

    print(f"Found {len(files)} supported data files.")

    for path in files:
        print(f"\nInspecting: {path.relative_to(PROJECT_ROOT)}")

        try:
            df = load_file(path)
            result = inspect_dataframe(df, path)
            report["files"].append(result)

            print(f"Shape: {df.shape}")
            print("Columns:", list(df.columns))
            print("Duplicate rows:", result["duplicate_rows"])

        except Exception as exc:
            error = {
                "file": str(path.relative_to(PROJECT_ROOT)),
                "error": str(exc),
            }
            report["errors"].append(error)
            print("ERROR:", exc)

    json_path = OUTPUT_DIR / "dataset_inspection.json"
    text_path = OUTPUT_DIR / "dataset_inspection.txt"

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=4, ensure_ascii=False, default=str)

    with open(text_path, "w", encoding="utf-8") as f:
        for item in report["files"]:
            f.write(f"\n{'=' * 65}\n")
            f.write(f"FILE: {item['file']}\n")
            f.write(f"Shape: {item['rows']} x {item['columns']}\n")
            f.write(f"Size: {item['file_size_mb']} MB\n")
            f.write(f"Memory: {item['memory_mb']} MB\n")
            f.write(f"Duplicate rows: {item['duplicate_rows']}\n")

            for col in item["column_details"]:
                f.write(f"\n{col['name']} ({col['dtype']})\n")
                f.write(
                    f"Missing: {col['missing_count']} "
                    f"({col['missing_percent']}%)\n"
                )
                f.write(f"Unique: {col['unique_values']}\n")

                if "statistics" in col:
                    f.write(f"Statistics: {col['statistics']}\n")
                if "sample_values" in col:
                    f.write(f"Examples: {col['sample_values']}\n")

            f.write(
                f"\nDatetime analysis: {item['datetime_analysis']}\n"
            )

        if report["errors"]:
            f.write("\nERRORS\n")
            for error in report["errors"]:
                f.write(str(error) + "\n")

    print("\nInspection finished.")
    print("JSON:", json_path)
    print("TEXT:", text_path)


if __name__ == "__main__":
    main()
