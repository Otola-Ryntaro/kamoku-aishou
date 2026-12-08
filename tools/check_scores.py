"""Check the two published score tables and reproduce the size effect in the review."""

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


def read_csv(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def by_direction(rows, expected):
    indexed = {(r["from_id"], r["to_id"]): r for r in rows}
    if set(indexed) != expected or len(indexed) != len(rows):
        raise ValueError("Missing, duplicate or unexpected direction")
    return indexed


def main():
    departments = [r["id"] for r in read_csv("departments_16_stats.csv")]
    if len(departments) != 16 or len(set(departments)) != 16:
        raise ValueError("Expected 16 distinct departments")
    expected = set(permutations(departments, 2))
    scores = by_direction(json.loads((DATA / "rejection_scores_16x16.json").read_text(encoding="utf-8")), expected)
    exported = by_direction(read_csv("rejection_scores_16x16.csv"), expected)
    for direction, row in scores.items():
        factors = row["breakdown"]
        if set(factors) != {name for name, _ in FACTORS}:
            raise ValueError(f"Unexpected factors at {direction}")
        other = scores[direction[::-1]]["rejection_score"]
        score = row["rejection_score"]
        if (sum(factors.values()), other, abs(score - other)) != (score, row["reverse_score"], row["asymmetry_gap"]):
            raise ValueError(f"Inconsistent sum, reverse score or difference at {direction}")
        csv_row = exported[direction]
        values = {
            "rejection_score_0_100": score, "reverse_score_0_100": other,
            "asymmetry_gap": row["asymmetry_gap"], "mall_judgment": row["mall_judgment"],
            "quantitative_rationale": row["rationale"], "from_name": row["from_name"], "to_name": row["to_name"],
        }
        for number, (name, limit) in enumerate(FACTORS, 1):
            value = factors[name]
            if type(value) is not int or not 0 <= value <= limit:
                raise ValueError(f"Invalid {name} at {direction}")
            values[f"f{number}_{name}"] = value
        if any(csv_row[key] != str(value) for key, value in values.items()):
            raise ValueError(f"CSV and JSON differ at {direction}")

    print(f"{len(departments)} departments, {len(scores)} directions checked.")
    for size in (2, 4, 6):
        total = flagged = 0
        for group in combinations(departments, size):
            total += 1
            if any(scores[pair]["rejection_score"] >= 65 for pair in permutations(group, 2)):
                flagged += 1
        print(f"{size} departments: {flagged}/{total} groups contain a score >= 65 ({flagged/total:.1%})")


if __name__ == "__main__":
    main()
