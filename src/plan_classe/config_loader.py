from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

from .models import (
    ColumnRestriction,
    ConstraintConfig,
    RoomColumn,
    RoomLayout,
    SeatCoordinate,
    SeatLock,
    TeacherDesk,
)


class ConfigurationError(ValueError):
    """Raised when a configuration file is malformed."""


def _read_json_file(path: Path) -> dict[str, object]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ConfigurationError(f"Fichier de configuration introuvable : {path}") from exc
    except json.JSONDecodeError as exc:
        raise ConfigurationError(f"JSON invalide dans {path} : {exc}") from exc


def load_room_layout(path: Path) -> RoomLayout:
    payload = _read_json_file(path)
    try:
        columns = tuple(
            RoomColumn(
                id=str(column_payload["id"]).strip().lower(),
                label=str(column_payload["label"]).strip(),
                seat_count=int(column_payload["seat_count"]),
            )
            for column_payload in payload["columns"]  # type: ignore[index]
        )
        rows = tuple(int(row_value) for row_value in payload["rows"])  # type: ignore[index]
        teacher_payload = payload["teacher_desk"]  # type: ignore[index]
        teacher_desk = TeacherDesk(
            anchor=str(teacher_payload["anchor"]),
            description=str(teacher_payload["description"]),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ConfigurationError(f"Configuration de salle invalide dans {path}") from exc

    if not rows:
        raise ConfigurationError("La salle doit definir au moins une rangee.")
    if not columns:
        raise ConfigurationError("La salle doit definir au moins une colonne.")
    if len({column.id for column in columns}) != len(columns):
        raise ConfigurationError("La configuration de salle contient des identifiants de colonnes en double.")
    if any(column.seat_count <= 0 for column in columns):
        raise ConfigurationError("Chaque colonne doit contenir au moins une place.")

    return RoomLayout(
        name=str(payload.get("room_name", "Salle de classe")).strip(),
        rows=rows,
        columns=columns,
        teacher_desk=teacher_desk,
    )


def load_student_names(path: Path) -> list[str]:
    try:
        with path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            names = [str(row["name"]).strip() for row in reader if str(row["name"]).strip()]
    except FileNotFoundError as exc:
        raise ConfigurationError(f"Liste d'eleves introuvable : {path}") from exc
    except (KeyError, csv.Error) as exc:
        raise ConfigurationError(f"Structure CSV invalide dans {path}") from exc

    if not names:
        raise ConfigurationError("La liste des eleves est vide.")

    duplicates = [name for name, count in Counter(names).items() if count > 1]
    if duplicates:
        duplicate_text = ", ".join(sorted(duplicates))
        raise ConfigurationError(f"Noms d'eleves dupliques dans le CSV : {duplicate_text}")

    return names


def load_constraints(path: Path) -> ConstraintConfig:
    payload = _read_json_file(path)
    try:
        column_restrictions = {
            str(student_name).strip(): ColumnRestriction(
                allowed=frozenset(str(value).strip().lower() for value in details.get("allowed", [])),
                forbidden=frozenset(str(value).strip().lower() for value in details.get("forbidden", [])),
            )
            for student_name, details in payload.get("column_restrictions", {}).items()
        }
        locked_seats = tuple(
            SeatLock(
                student=str(item["student"]).strip(),
                seat=SeatCoordinate.from_dict(item["seat"]),
            )
            for item in payload.get("locked_seats", [])
        )
        return ConstraintConfig(
            front_rows=frozenset(int(value) for value in payload.get("front_rows", [])),
            back_rows=frozenset(int(value) for value in payload.get("back_rows", [])),
            absent_students=frozenset(str(value).strip() for value in payload.get("absent_students", [])),
            not_adjacent=tuple(
                (str(pair[0]).strip(), str(pair[1]).strip())
                for pair in payload.get("not_adjacent", [])
            ),
            must_be_adjacent=tuple(
                (str(pair[0]).strip(), str(pair[1]).strip())
                for pair in payload.get("must_be_adjacent", [])
            ),
            front_students=frozenset(str(value).strip() for value in payload.get("front_students", [])),
            back_students=frozenset(str(value).strip() for value in payload.get("back_students", [])),
            column_restrictions=column_restrictions,
            locked_seats=locked_seats,
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ConfigurationError(f"Configuration de contraintes invalide dans {path}") from exc


def save_constraints(path: Path, config: ConstraintConfig) -> None:
    payload = {
        "front_rows": sorted(config.front_rows),
        "back_rows": sorted(config.back_rows),
        "absent_students": sorted(config.absent_students),
        "not_adjacent": [list(pair) for pair in config.not_adjacent],
        "must_be_adjacent": [list(pair) for pair in config.must_be_adjacent],
        "front_students": sorted(config.front_students),
        "back_students": sorted(config.back_students),
        "column_restrictions": {
            student: {
                "allowed": sorted(restriction.allowed),
                "forbidden": sorted(restriction.forbidden),
            }
            for student, restriction in sorted(config.column_restrictions.items())
        },
        "locked_seats": [
            {
                "student": lock.student,
                "seat": lock.seat.to_dict(),
            }
            for lock in config.locked_seats
        ],
    }
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
