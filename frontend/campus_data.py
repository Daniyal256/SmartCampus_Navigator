import csv
from pathlib import Path

from core.data_loader import load_campus


E9 = Path(__file__).resolve().parents[1] / "data" / "campuses" / "e9"


def load_e9():
    campus = load_campus(E9)
    with (E9 / "field_checks.csv").open(encoding="utf-8-sig", newline="") as source:
        rows = csv.DictReader(source)
        if not {"edge_id", "outline_review"}.issubset(rows.fieldnames or []):
            raise ValueError("Missing field check columns")
        flagged = {row["edge_id"] for row in rows if (row["outline_review"] or "").strip()}
    if not locations(campus):
        raise ValueError("No E-9 destinations available")
    return campus, flagged


def locations(campus, junctions=False):
    return [key for key, node in campus.nodes.items()
            if junctions or node["kind"] == "destination"]
