from __future__ import annotations

import csv
from pathlib import Path

from ..exporters import OptionalDependencyError
from ..models import SeatingPlan


def export_csv(plan: SeatingPlan, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["row", "column", "column_label", "seat_index", "seat_label", "student"],
        )
        writer.writeheader()
        writer.writerows(plan.rows_as_table())


def export_excel(plan: SeatingPlan, destination: Path) -> None:
    try:
        from openpyxl import Workbook
    except ImportError as exc:
        raise OptionalDependencyError("openpyxl est requis pour exporter un fichier Excel.") from exc

    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "Plan"
    worksheet.append(["row", "column", "column_label", "seat_index", "seat_label", "student"])

    for row in plan.rows_as_table():
        worksheet.append(
            [
                row["row"],
                row["column"],
                row["column_label"],
                row["seat_index"],
                row["seat_label"],
                row["student"],
            ]
        )

    for column_letter in ("A", "B", "C", "D", "E", "F"):
        worksheet.column_dimensions[column_letter].width = 18

    destination.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(destination)
