from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING

from ..models import ColumnRestriction, SeatCoordinate

if TYPE_CHECKING:
    from .engine import ConstraintContext


@dataclass(frozen=True)
class ConstraintViolation:
    rule_name: str
    message: str
    students: tuple[str, ...] = ()
    seats: tuple[SeatCoordinate, ...] = ()

    def dedupe_key(self) -> tuple[object, ...]:
        return (
            self.rule_name,
            self.message,
            tuple(sorted(self.students)),
            tuple(sorted(self.seats)),
        )


class ConstraintRule(ABC):
    name: str

    @abstractmethod
    def check_candidate(
        self,
        student: str,
        seat: SeatCoordinate,
        assignments: dict[str, SeatCoordinate],
        context: "ConstraintContext",
    ) -> list[ConstraintViolation]:
        raise NotImplementedError

    @abstractmethod
    def check_complete(
        self,
        assignments: dict[str, SeatCoordinate],
        context: "ConstraintContext",
    ) -> list[ConstraintViolation]:
        raise NotImplementedError


class LockedSeatRule(ConstraintRule):
    name = "locked_seat"

    def check_candidate(
        self,
        student: str,
        seat: SeatCoordinate,
        assignments: dict[str, SeatCoordinate],
        context: "ConstraintContext",
    ) -> list[ConstraintViolation]:
        violations: list[ConstraintViolation] = []
        locked_seat = context.locked_by_student.get(student)
        if locked_seat and locked_seat != seat:
            violations.append(
                ConstraintViolation(
                    rule_name=self.name,
                    message=(
                        f"{student} doit rester sur la place verrouillee "
                        f"{locked_seat.label(context.room)}."
                    ),
                    students=(student,),
                    seats=(seat, locked_seat),
                )
            )

        seat_owner = context.locked_by_seat.get(seat)
        if seat_owner and seat_owner != student:
            violations.append(
                ConstraintViolation(
                    rule_name=self.name,
                    message=(
                        f"La place {seat.label(context.room)} est verrouillee pour {seat_owner}."
                    ),
                    students=(student, seat_owner),
                    seats=(seat,),
                )
            )
        return violations

    def check_complete(
        self,
        assignments: dict[str, SeatCoordinate],
        context: "ConstraintContext",
    ) -> list[ConstraintViolation]:
        violations: list[ConstraintViolation] = []
        for student, seat in context.locked_by_student.items():
            assigned_seat = assignments.get(student)
            if assigned_seat != seat:
                violations.append(
                    ConstraintViolation(
                        rule_name=self.name,
                        message=(
                            f"{student} n'est pas sur la place verrouillee "
                            f"{seat.label(context.room)}."
                        ),
                        students=(student,),
                        seats=(seat,),
                    )
                )
        return violations


class FrontRowRule(ConstraintRule):
    name = "front_rows"

    def check_candidate(
        self,
        student: str,
        seat: SeatCoordinate,
        assignments: dict[str, SeatCoordinate],
        context: "ConstraintContext",
    ) -> list[ConstraintViolation]:
        if student in context.config.front_students and seat.row not in context.config.front_rows:
            return [
                ConstraintViolation(
                    rule_name=self.name,
                    message=(
                        f"{student} doit etre dans les rangees avant "
                        f"{sorted(context.config.front_rows)}."
                    ),
                    students=(student,),
                    seats=(seat,),
                )
            ]
        return []

    def check_complete(
        self,
        assignments: dict[str, SeatCoordinate],
        context: "ConstraintContext",
    ) -> list[ConstraintViolation]:
        violations: list[ConstraintViolation] = []
        for student in context.config.front_students:
            seat = assignments.get(student)
            if seat and seat.row not in context.config.front_rows:
                violations.append(
                    ConstraintViolation(
                        rule_name=self.name,
                        message=(
                            f"{student} doit etre devant, mais est place en rangee {seat.row}."
                        ),
                        students=(student,),
                        seats=(seat,),
                    )
                )
        return violations


class BackRowRule(ConstraintRule):
    name = "back_rows"

    def check_candidate(
        self,
        student: str,
        seat: SeatCoordinate,
        assignments: dict[str, SeatCoordinate],
        context: "ConstraintContext",
    ) -> list[ConstraintViolation]:
        if student in context.config.back_students and seat.row not in context.config.back_rows:
            return [
                ConstraintViolation(
                    rule_name=self.name,
                    message=(
                        f"{student} doit etre dans les rangees du fond "
                        f"{sorted(context.config.back_rows)}."
                    ),
                    students=(student,),
                    seats=(seat,),
                )
            ]
        return []

    def check_complete(
        self,
        assignments: dict[str, SeatCoordinate],
        context: "ConstraintContext",
    ) -> list[ConstraintViolation]:
        violations: list[ConstraintViolation] = []
        for student in context.config.back_students:
            seat = assignments.get(student)
            if seat and seat.row not in context.config.back_rows:
                violations.append(
                    ConstraintViolation(
                        rule_name=self.name,
                        message=(
                            f"{student} doit etre au fond, mais est place en rangee {seat.row}."
                        ),
                        students=(student,),
                        seats=(seat,),
                    )
                )
        return violations


class ColumnRestrictionRule(ConstraintRule):
    name = "column_restrictions"

    def check_candidate(
        self,
        student: str,
        seat: SeatCoordinate,
        assignments: dict[str, SeatCoordinate],
        context: "ConstraintContext",
    ) -> list[ConstraintViolation]:
        restriction = context.config.column_restrictions.get(student, ColumnRestriction())
        violations: list[ConstraintViolation] = []
        if restriction.allowed and seat.column not in restriction.allowed:
            violations.append(
                ConstraintViolation(
                    rule_name=self.name,
                    message=(
                        f"{student} doit etre place dans les colonnes "
                        f"{sorted(restriction.allowed)}."
                    ),
                    students=(student,),
                    seats=(seat,),
                )
            )
        if restriction.forbidden and seat.column in restriction.forbidden:
            violations.append(
                ConstraintViolation(
                    rule_name=self.name,
                    message=(
                        f"{student} ne peut pas etre place dans la colonne {seat.column}."
                    ),
                    students=(student,),
                    seats=(seat,),
                )
            )
        return violations

    def check_complete(
        self,
        assignments: dict[str, SeatCoordinate],
        context: "ConstraintContext",
    ) -> list[ConstraintViolation]:
        violations: list[ConstraintViolation] = []
        for student, restriction in context.config.column_restrictions.items():
            seat = assignments.get(student)
            if seat is None:
                continue
            if restriction.allowed and seat.column not in restriction.allowed:
                violations.append(
                    ConstraintViolation(
                        rule_name=self.name,
                        message=(
                            f"{student} doit etre place dans {sorted(restriction.allowed)}."
                        ),
                        students=(student,),
                        seats=(seat,),
                    )
                )
            if restriction.forbidden and seat.column in restriction.forbidden:
                violations.append(
                    ConstraintViolation(
                        rule_name=self.name,
                        message=(
                            f"{student} ne peut pas etre place dans la colonne {seat.column}."
                        ),
                        students=(student,),
                        seats=(seat,),
                    )
                )
        return violations


class NotAdjacentRule(ConstraintRule):
    name = "not_adjacent"

    def check_candidate(
        self,
        student: str,
        seat: SeatCoordinate,
        assignments: dict[str, SeatCoordinate],
        context: "ConstraintContext",
    ) -> list[ConstraintViolation]:
        violations: list[ConstraintViolation] = []
        for other_student in context.not_adjacent_map.get(student, frozenset()):
            other_seat = assignments.get(other_student)
            if other_seat and other_seat in context.adjacent_seats[seat]:
                violations.append(
                    ConstraintViolation(
                        rule_name=self.name,
                        message=f"{student} ne peut pas etre cote a cote avec {other_student}.",
                        students=(student, other_student),
                        seats=(seat, other_seat),
                    )
                )
        return violations

    def check_complete(
        self,
        assignments: dict[str, SeatCoordinate],
        context: "ConstraintContext",
    ) -> list[ConstraintViolation]:
        violations: list[ConstraintViolation] = []
        seen_pairs: set[frozenset[str]] = set()
        for student, others in context.not_adjacent_map.items():
            for other_student in others:
                pair = frozenset((student, other_student))
                if pair in seen_pairs:
                    continue
                seen_pairs.add(pair)
                first_seat = assignments.get(student)
                second_seat = assignments.get(other_student)
                if first_seat and second_seat and second_seat in context.adjacent_seats[first_seat]:
                    violations.append(
                        ConstraintViolation(
                            rule_name=self.name,
                            message=(
                                f"{student} et {other_student} sont places cote a cote "
                                "alors que c'est interdit."
                            ),
                            students=(student, other_student),
                            seats=(first_seat, second_seat),
                        )
                    )
        return violations


class MustBeAdjacentRule(ConstraintRule):
    name = "must_be_adjacent"

    def check_candidate(
        self,
        student: str,
        seat: SeatCoordinate,
        assignments: dict[str, SeatCoordinate],
        context: "ConstraintContext",
    ) -> list[ConstraintViolation]:
        violations: list[ConstraintViolation] = []
        occupied_seats = set(assignments.values())
        for other_student in context.must_adjacent_map.get(student, frozenset()):
            other_seat = assignments.get(other_student)
            if other_seat:
                if other_seat not in context.adjacent_seats[seat]:
                    violations.append(
                        ConstraintViolation(
                            rule_name=self.name,
                            message=f"{student} doit etre cote a cote avec {other_student}.",
                            students=(student, other_student),
                            seats=(seat, other_seat),
                        )
                    )
                continue

            partner_domain = context.allowed_seats_by_student[other_student]
            future_support = [
                adjacent_seat
                for adjacent_seat in context.adjacent_seats[seat]
                if adjacent_seat not in occupied_seats and adjacent_seat in partner_domain
            ]
            if not future_support:
                violations.append(
                    ConstraintViolation(
                        rule_name=self.name,
                        message=(
                            f"{student} doit etre place avec {other_student}, "
                            "mais aucune place adjacente compatible ne reste."
                        ),
                        students=(student, other_student),
                        seats=(seat,),
                    )
                )
        return violations

    def check_complete(
        self,
        assignments: dict[str, SeatCoordinate],
        context: "ConstraintContext",
    ) -> list[ConstraintViolation]:
        violations: list[ConstraintViolation] = []
        seen_pairs: set[frozenset[str]] = set()
        for student, others in context.must_adjacent_map.items():
            for other_student in others:
                pair = frozenset((student, other_student))
                if pair in seen_pairs:
                    continue
                seen_pairs.add(pair)
                first_seat = assignments.get(student)
                second_seat = assignments.get(other_student)
                if not first_seat or not second_seat:
                    continue
                if second_seat not in context.adjacent_seats[first_seat]:
                    violations.append(
                        ConstraintViolation(
                            rule_name=self.name,
                            message=f"{student} et {other_student} doivent etre cote a cote.",
                            students=(student, other_student),
                            seats=(first_seat, second_seat),
                        )
                    )
        return violations
