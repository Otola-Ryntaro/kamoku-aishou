"""Check the published score tables and count groups with complete assessments."""

import csv
import json
from itertools import combinations, permutations
from pathlib import Path


DATA = Path(__file__).resolve().parents[1] / "data"
FACTORS = (
    ("revenue_erosion_35", 35),
    ("complaint_overlap_25", 25),
    ("modality_disadvantage_25", 25),
    ("contract_friction_15", 15),
)
TIERS = ((85, "特に大きい"), (65, "大きい"), (35, "中程度"), (10, "小さい"), (0, "ごく小さい"))


def read_csv(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def by_direction(rows, expected):
    indexed = {(row["from_id"], row["to_id"]): row for row in rows}
    if set(indexed) != expected or len(indexed) != len(rows):
        raise ValueError("Missing, duplicate or unexpected direction")
    return indexed


def validate_score(row, reverse):
    status = row["status"]
    if status != reverse["status"]:
        raise ValueError("Status differs between directions")
    if status == "unassessed":
        numeric_fields = ("rejection_score", "reverse_score", "asymmetry_gap", "breakdown")
        if any(row[field] is not None for field in numeric_fields):
            raise ValueError("Unassessed directions require null scores, difference and factors")
        if row["mall_judgment"] != "未評価":
            raise ValueError("Unassessed direction has a score tier")
        return
    if status != "assessed":
        raise ValueError(f"Unexpected assessment status: {status}")

    factors = row["breakdown"]
    if not isinstance(factors, dict) or set(factors) != {name for name, _ in FACTORS}:
        raise ValueError("Incomplete or unexpected factors")
    for name, limit in FACTORS:
        value = factors[name]
        if type(value) is not int or not 0 <= value <= limit:
            raise ValueError(f"Invalid {name}")

    score = row["rejection_score"]
    other = reverse["rejection_score"]
    if any(type(value) is not int for value in (score, other, row["reverse_score"], row["asymmetry_gap"])):
        raise ValueError("Assessed directions require integer scores and difference")
    if (sum(factors.values()), other, abs(score - other)) != (score, row["reverse_score"], row["asymmetry_gap"]):
        raise ValueError("Inconsistent sum, reverse score or difference")
    if row["mall_judgment"] != next(label for minimum, label in TIERS if score >= minimum):
        raise ValueError("Inconsistent score tier")


def validate_csv(row, exported):
    values = {
        "from_name": row["from_name"],
        "to_name": row["to_name"],
        "rejection_score_0_100": row["rejection_score"],
        "reverse_score_0_100": row["reverse_score"],
        "asymmetry_gap": row["asymmetry_gap"],
        "mall_judgment": row["mall_judgment"],
        "quantitative_rationale": row["rationale"],
        "status": row["status"],
    }
    for number, (name, _) in enumerate(FACTORS, 1):
        values[f"f{number}_{name}"] = row["breakdown"][name] if row["breakdown"] is not None else None
    for key, value in values.items():
        if exported[key] != ("" if value is None else str(value)):
            raise ValueError(f"CSV and JSON differ in {key}")


def report_coverage(names, scores):
    assessed = [row["rejection_score"] for row in scores.values() if row["status"] == "assessed"]
    print(f"{len(names)} departments; {len(scores)} directions: "
          f"{len(assessed)} assessed, {len(scores) - len(assessed)} unassessed.")
    if assessed:
        print(f"Mean directional score over {len(assessed)} assessed directions: {sum(assessed) / len(assessed):.1f}")
    else:
        print("Mean directional score unavailable: no assessed directions.")

    for size in (2, 4, 6):
        total = complete = flagged = 0
        for group in combinations(names, size):
            total += 1
            rows = [scores[pair] for pair in permutations(group, 2)]
            if all(row["status"] == "assessed" for row in rows):
                complete += 1
                if any(row["rejection_score"] >= 65 for row in rows):
                    flagged += 1
        share = f"{flagged}/{complete} ({flagged / complete:.1%})" if complete else "unavailable"
        print(f"{size} departments: {total} groups, {complete} fully assessed, "
              f"{total - complete} incomplete; score >= 65 among fully assessed groups: {share}")


def main():
    departments = read_csv("departments_16_stats.csv")
    names = {row["id"]: row["name"] for row in departments}
    if len(names) != 18 or len(names) != len(departments):
        raise ValueError("Expected 18 distinct departments")
    expected = set(permutations(names, 2))
    scores = by_direction(json.loads((DATA / "rejection_scores_16x16.json").read_text(encoding="utf-8")), expected)
    exported = by_direction(read_csv("rejection_scores_16x16.csv"), expected)
    for direction, row in scores.items():
        try:
            if (row["from_name"], row["to_name"]) != tuple(names[key] for key in direction):
                raise ValueError("Name differs from department table")
            if not row["rationale"].strip():
                raise ValueError("Missing pair note")
            validate_score(row, scores[direction[::-1]])
            validate_csv(row, exported[direction])
        except ValueError as error:
            raise ValueError(f"{direction}: {error}") from error
    report_coverage(names, scores)


if __name__ == "__main__":
    main()
