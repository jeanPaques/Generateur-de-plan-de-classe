from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property


@dataclass(frozen=True, order=True)
class SeatCoordinate:
    row: int
    column: str
    seat_index: int

    @classmethod
    def from_dict(cls, payload: dict[str, object]) -> "SeatCoordinate":
        return cls(
            row=int(payload["row"]),
            column=str(payload["column"]),
            seat_index=int(payload["seat_index"]),
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "row": self.row,
            "column": self.column,
            "seat_index": self.seat_index,
        }

    def label(self, room: "RoomLayout | None" = None) -> str:
        column_value = self.column
        if room is not None:
            column_value = room.column_by_id(self.column).label
        return f"R{self.row} / {column_value} / P{self.seat_index}"


@dataclass(frozen=True)
class RoomColumn:
    id: str
    label: str
    seat_count: int


@dataclass(frozen=True)
class TeacherDesk:
    anchor: str
    description: str


@dataclass(frozen=True)
class SeatDefinition:
    coordinate: SeatCoordinate
    column_label: str
    bench_capacity: int
    global_index: int


@dataclass(frozen=True)
class RoomLayout:
    name: str
    rows: tuple[int, ...]
    columns: tuple[RoomColumn, ...]
    teacher_desk: TeacherDesk

    def column_by_id(self, column_id: str) -> RoomColumn:
        for column in self.columns:
            if column.id == column_id:
                return column
        raise KeyError(f"Unknown column id: {column_id}")

    def has_seat(self, seat: SeatCoordinate) -> bool:
        return seat in self.seats

    @cached_property
    def seat_definitions(self) -> tuple[SeatDefinition, ...]:
        definitions: list[SeatDefinition] = []
        global_index = 1
        for row in self.rows:
            for column in self.columns:
                for seat_index in range(1, column.seat_count + 1):
                    coordinate = SeatCoordinate(row=row, column=column.id, seat_index=seat_index)
                    definitions.append(
                        SeatDefinition(
                            coordinate=coordinate,
                            column_label=column.label,
                            bench_capacity=column.seat_count,
                            global_index=global_index,
                        )
                    )
                    global_index += 1
        return tuple(definitions)

    @cached_property
    def seats(self) -> tuple[SeatCoordinate, ...]:
        return tuple(definition.coordinate for definition in self.seat_definitions)

    @property
    def seat_count(self) -> int:
        return len(self.seats)


@dataclass(frozen=True)
class ColumnRestriction:
    allowed: frozenset[str] = frozenset()
    forbidden: frozenset[str] = frozenset()


@dataclass(frozen=True)
class SeatLock:
    student: str
    seat: SeatCoordinate


@dataclass(frozen=True)
class ConstraintConfig:
    front_rows: frozenset[int] = frozenset()
    back_rows: frozenset[int] = frozenset()
    absent_students: frozenset[str] = frozenset()
    not_adjacent: tuple[tuple[str, str], ...] = ()
    must_be_adjacent: tuple[tuple[str, str], ...] = ()
    front_students: frozenset[str] = frozenset()
    back_students: frozenset[str] = frozenset()
    column_restrictions: dict[str, ColumnRestriction] = field(default_factory=dict)
    locked_seats: tuple[SeatLock, ...] = ()


@dataclass
class SeatingPlan:
    room: RoomLayout
    seat_assignments: dict[SeatCoordinate, str | None]
    generated_with_seed: int | None = None

    def clone(self) -> "SeatingPlan":
        return SeatingPlan(
            room=self.room,
            seat_assignments=dict(self.seat_assignments),
            generated_with_seed=self.generated_with_seed,
        )

    def student_to_seat(self) -> dict[str, SeatCoordinate]:
        mapping: dict[str, SeatCoordinate] = {}
        for seat, student in self.seat_assignments.items():
            if student:
                mapping[student] = seat
        return mapping

    def seat_for_student(self, student: str) -> SeatCoordinate | None:
        for seat, assigned_student in self.seat_assignments.items():
            if assigned_student == student:
                return seat
        return None

    def assigned_students(self) -> list[str]:
        return [student for student in self.seat_assignments.values() if student]

    def empty_seat_count(self) -> int:
        return sum(1 for student in self.seat_assignments.values() if student is None)

    def swap_seats(self, first: SeatCoordinate, second: SeatCoordinate) -> None:
        self.seat_assignments[first], self.seat_assignments[second] = (
            self.seat_assignments.get(second),
            self.seat_assignments.get(first),
        )

    def rows_as_table(self) -> list[dict[str, object]]:
        table: list[dict[str, object]] = []
        for definition in self.room.seat_definitions:
            table.append(
                {
                    "row": definition.coordinate.row,
                    "column": definition.coordinate.column,
                    "column_label": definition.column_label,
                    "seat_index": definition.coordinate.seat_index,
                    "seat_label": definition.coordinate.label(self.room),
                    "student": self.seat_assignments.get(definition.coordinate),
                }
            )
        return table
