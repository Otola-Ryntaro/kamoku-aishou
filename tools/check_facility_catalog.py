"""Check the selectable facility features and the references used by example facilities."""

import csv
import json
from pathlib import Path


DATA = Path(__file__).resolve().parents[1] / "data"
KINDS = {"専門領域", "専門外来", "診療機能"}
REQUIRED_FEATURES = {
    "allergy", "airway_esophagus", "sleep", "smoking_cessation",
    "diagnostic_workup", "treatment_referral",
}


def check_text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must contain text")


def unique_ids(values, field):
    result = set()
    for value in values:
        check_text(value, field)
        if value != value.strip() or value in result:
            raise ValueError(f"Duplicate or untrimmed ID in {field}: {value!r}")
        result.add(value)
    return result


def check_entries(entries, field, text_fields):
    if not isinstance(entries, list) or not entries:
        raise ValueError(f"{field} must be a non-empty list")
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise ValueError(f"{field}[{index}] must be an object")
        for key in text_fields:
            check_text(entry.get(key), f"{field}[{index}].{key}")
    return unique_ids((entry["id"] for entry in entries), field)


def check_catalog(catalog, department_ids):
    features, presets = catalog["features"], catalog["presets"]
    feature_ids = check_entries(features, "features", ("id", "label", "kind", "description", "question"))
    check_entries(presets, "presets", ("id", "label"))
    for feature in features:
        if feature["kind"] not in KINDS:
            raise ValueError(f"Unknown kind for {feature['id']}: {feature['kind']}")
    missing = REQUIRED_FEATURES - feature_ids
    if missing:
        raise ValueError(f"Missing selectable features: {sorted(missing)}")

    for preset in presets:
        for name, valid_ids in (("departments", department_ids), ("features", feature_ids)):
            field = f"{preset['id']}.{name}"
            values = preset.get(name)
            if not isinstance(values, list) or not values:
                raise ValueError(f"{field} must contain at least one ID")
            unknown = unique_ids(values, field) - valid_ids
            if unknown:
                raise ValueError(f"Unknown IDs in {field}: {sorted(unknown)}")


def main():
    with (DATA / "departments_16_stats.csv").open(encoding="utf-8-sig", newline="") as source:
        department_ids = unique_ids((row["id"] for row in csv.DictReader(source)), "department CSV")
    catalog = json.loads((DATA / "facility_catalog.json").read_text(encoding="utf-8"))
    check_catalog(catalog, department_ids)
    print(f"{len(department_ids)} departments, {len(catalog['features'])} features, "
          f"{len(catalog['presets'])} example facilities checked.")


if __name__ == "__main__":
    main()
