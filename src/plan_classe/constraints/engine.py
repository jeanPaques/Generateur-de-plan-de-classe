from __future__ import annotations

import random
from dataclasses import dataclass

from ..models import ConstraintConfig, RoomLayout, SeatCoordinate, SeatingPlan
from .rules import (
    BackRowRule,
    ColumnRestrictionRule,
    ConstraintRule,
    ConstraintViolation,
    FrontRowRule,
    LockedSeatRule,
    MustBeAdjacentRule,
    NotAdjacentRule,
)


class ConstraintConfigurationError(ValueError):
    """Raised when the configuration cannot produce a valid search space."""


class NoSeatingPlanFound(RuntimeError):
    """Raised when no valid seating plan can satisfy the active constraints."""


@dataclass(frozen=True)
class ConstraintContext:
    room: RoomLayout
    roster: tuple[str, ...]
    active_students: tuple[str, ...]
    config: ConstraintConfig
    all_seats: tuple[SeatCoordinate, ...]
    allowed_seats_by_student: dict[str, tuple[SeatCoordinate, ...]]
    locked_by_student: dict[str, SeatCoordinate]
    locked_by_seat: dict[SeatCoordinate, str]
    adjacent_seats: dict[SeatCoordinate, frozenset[SeatCoordinate]]
    not_adjacent_map: dict[str, frozenset[str]]
    must_adjacent_map: dict[str, frozenset[str]]
    pairwise_students: frozenset[str]


class ConstraintEngine:
    def __init__(
        self,
        room: RoomLayout,
        roster: list[str],
        config: ConstraintConfig,
    ) -> None:
        self.room = room
        self.roster = tuple(roster)
        self.config = config
        self.rules: tuple[ConstraintRule, ...] = (
            LockedSeatRule(),
            FrontRowRule(),
            BackRowRule(),
            ColumnRestrictionRule(),
            NotAdjacentRule(),
            MustBeAdjacentRule(),
        )
        self.context = self._build_context()
        self._rng = random.Random()

    def _build_context(self) -> ConstraintContext:
        self._validate_configuration()
        all_seats = self.room.seats
        active_students = tuple(student for student in self.roster if student not in self.config.absent_students)
        locked_by_student = {lock.student: lock.seat for lock in self.config.locked_seats}
        locked_by_seat = {lock.seat: lock.student for lock in self.config.locked_seats}
        allowed_seats_by_student = self._build_allowed_seats(
            active_students=active_students,
            all_seats=all_seats,
            locked_by_student=locked_by_student,
            locked_by_seat=locked_by_seat,
        )
        adjacent_seats = self._build_adjacency_map(all_seats)
        not_adjacent_map = self._build_relation_map(self.config.not_adjacent)
        must_adjacent_map = self._build_relation_map(self.config.must_be_adjacent)
        pairwise_students = frozenset(
            {
                student
                for student, others in {**not_adjacent_map, **must_adjacent_map}.items()
                if others
            }
            | {student for pair in self.config.not_adjacent + self.config.must_be_adjacent for student in pair}
        )
        return ConstraintContext(
            room=self.room,
            roster=self.roster,
            active_students=active_students,
            config=self.config,
            all_seats=all_seats,
            allowed_seats_by_student=allowed_seats_by_student,
            locked_by_student=locked_by_student,
            locked_by_seat=locked_by_seat,
            adjacent_seats=adjacent_seats,
            not_adjacent_map=not_adjacent_map,
            must_adjacent_map=must_adjacent_map,
            pairwise_students=pairwise_students,
        )

    def _validate_configuration(self) -> None:
        errors: list[str] = []
        roster_set = set(self.roster)
        valid_rows = set(self.room.rows)
        valid_columns = {column.id for column in self.room.columns}

        referenced_students = set(self.config.absent_students)
        referenced_students.update(self.config.front_students)
        referenced_students.update(self.config.back_students)
        referenced_students.update(self.config.column_restrictions.keys())
        referenced_students.update(lock.student for lock in self.config.locked_seats)
        for pair in self.config.not_adjacent + self.config.must_be_adjacent:
            referenced_students.update(pair)

        unknown_students = sorted(student for student in referenced_students if student not in roster_set)
        if unknown_students:
            errors.append("Eleve(s) inconnu(s) dans les contraintes : " + ", ".join(unknown_students))

        invalid_front_rows = sorted(row for row in self.config.front_rows if row not in valid_rows)
        if invalid_front_rows:
            errors.append(f"Rangees avant invalides : {invalid_front_rows}")

        invalid_back_rows = sorted(row for row in self.config.back_rows if row not in valid_rows)
        if invalid_back_rows:
            errors.append(f"Rangees du fond invalides : {invalid_back_rows}")

        overlapping_students = sorted(self.config.front_students & self.config.back_students)
        if overlapping_students:
            errors.append(
                "Les memes eleves ne peuvent pas etre a la fois devant et au fond : "
                + ", ".join(overlapping_students)
            )

        seen_locked_students: set[str] = set()
        seen_locked_seats: set[SeatCoordinate] = set()
        for lock in self.config.locked_seats:
            if lock.student in self.config.absent_students:
                errors.append(f"{lock.student} ne peut pas etre absent et verrouille en meme temps.")
            if not self.room.has_seat(lock.seat):
                errors.append(f"La place verrouillee n'existe pas : {lock.seat.to_dict()}")
            if lock.student in seen_locked_students:
                errors.append(f"{lock.student} est verrouille plus d'une fois.")
            if lock.seat in seen_locked_seats:
                errors.append(f"La place {lock.seat.to_dict()} est verrouillee plus d'une fois.")
            seen_locked_students.add(lock.student)
            seen_locked_seats.add(lock.seat)

        for student, restriction in self.config.column_restrictions.items():
            invalid_allowed = sorted(column for column in restriction.allowed if column not in valid_columns)
            invalid_forbidden = sorted(column for column in restriction.forbidden if column not in valid_columns)
            if invalid_allowed:
                errors.append(f"Colonnes autorisees invalides pour {student} : {invalid_allowed}")
            if invalid_forbidden:
                errors.append(f"Colonnes interdites invalides pour {student} : {invalid_forbidden}")
            overlap = sorted(restriction.allowed & restriction.forbidden)
            if overlap:
                errors.append(f"{student} a des colonnes autorisees/interdites contradictoires : {overlap}")

        contradictory_pairs = {
            frozenset(pair) for pair in self.config.not_adjacent
        } & {frozenset(pair) for pair in self.config.must_be_adjacent}
        if contradictory_pairs:
            formatted = ", ".join(sorted(" / ".join(sorted(pair)) for pair in contradictory_pairs))
            errors.append(f"Contraintes d'adjacence contradictoires : {formatted}")

        for label, pairs in {
            "not_adjacent": self.config.not_adjacent,
            "must_be_adjacent": self.config.must_be_adjacent,
        }.items():
            for first, second in pairs:
                if first == second:
                    errors.append(f"Paire {label} invalide avec le meme eleve : {first}")

        active_count = len(self.roster) - len(self.config.absent_students)
        if active_count > self.room.seat_count:
            errors.append(
                f"Trop d'eleves actifs ({active_count}) pour {self.room.seat_count} places."
            )

        if errors:
            raise ConstraintConfigurationError("\n".join(errors))

    def _build_allowed_seats(
        self,
        active_students: tuple[str, ...],
        all_seats: tuple[SeatCoordinate, ...],
        locked_by_student: dict[str, SeatCoordinate],
        locked_by_seat: dict[SeatCoordinate, str],
    ) -> dict[str, tuple[SeatCoordinate, ...]]:
        allowed_map: dict[str, tuple[SeatCoordinate, ...]] = {}
        for student in active_students:
            candidate_seats = set(all_seats)
            if student in self.config.front_students:
                candidate_seats = {seat for seat in candidate_seats if seat.row in self.config.front_rows}
            if student in self.config.back_students:
                candidate_seats = {seat for seat in candidate_seats if seat.row in self.config.back_rows}
            restriction = self.config.column_restrictions.get(student)
            if restriction and restriction.allowed:
                candidate_seats = {seat for seat in candidate_seats if seat.column in restriction.allowed}
            if restriction and restriction.forbidden:
                candidate_seats = {seat for seat in candidate_seats if seat.column not in restriction.forbidden}
            if student in locked_by_student:
                candidate_seats = {locked_by_student[student]}
            candidate_seats = {
                seat for seat in candidate_seats if locked_by_seat.get(seat, student) == student
            }
            ordered_candidates = tuple(sorted(candidate_seats))
            if not ordered_candidates:
                raise ConstraintConfigurationError(
                    f"{student} n'a aucune place compatible avec les contraintes actives."
                )
            allowed_map[student] = ordered_candidates
        return allowed_map

    def _build_relation_map(
        self,
        pairs: tuple[tuple[str, str], ...],
    ) -> dict[str, frozenset[str]]:
        relation_map: dict[str, set[str]] = {}
        for first, second in pairs:
            relation_map.setdefault(first, set()).add(second)
            relation_map.setdefault(second, set()).add(first)
        return {student: frozenset(others) for student, others in relation_map.items()}

    def _build_adjacency_map(
        self,
        seats: tuple[SeatCoordinate, ...],
    ) -> dict[SeatCoordinate, frozenset[SeatCoordinate]]:
        by_bench: dict[tuple[int, str], list[SeatCoordinate]] = {}
        for seat in seats:
            by_bench.setdefault((seat.row, seat.column), []).append(seat)

        adjacency_map: dict[SeatCoordinate, frozenset[SeatCoordinate]] = {}
        for bench_seats in by_bench.values():
            ordered_bench = sorted(bench_seats, key=lambda seat: seat.seat_index)
            for seat in ordered_bench:
                adjacent = {
                    other
                    for other in ordered_bench
                    if abs(other.seat_index - seat.seat_index) == 1
                }
                adjacency_map[seat] = frozenset(adjacent)
        return adjacency_map

    def _constraint_degree(self, student: str) -> int:
        return len(self.context.not_adjacent_map.get(student, frozenset())) + len(
            self.context.must_adjacent_map.get(student, frozenset())
        )

    def _initial_assignments(self) -> dict[str, SeatCoordinate]:
        assignments: dict[str, SeatCoordinate] = {}
        for student, seat in sorted(self.context.locked_by_student.items()):
            violations = self._check_candidate(student, seat, assignments)
            if violations:
                details = "\n".join(violation.message for violation in violations)
                raise ConstraintConfigurationError(
                    f"La place verrouillee de {student} est incompatible :\n{details}"
                )
            assignments[student] = seat
        return assignments

    def _check_candidate(
        self,
        student: str,
        seat: SeatCoordinate,
        assignments: dict[str, SeatCoordinate],
    ) -> list[ConstraintViolation]:
        if seat in assignments.values():
            return [
                ConstraintViolation(
                    rule_name="seat_uniqueness",
                    message=f"La place {seat.label(self.room)} est deja occupee.",
                    students=(student,),
                    seats=(seat,),
                )
            ]

        if seat not in self.context.allowed_seats_by_student[student]:
            return [
                ConstraintViolation(
                    rule_name="domain",
                    message=f"{student} ne peut pas etre place sur {seat.label(self.room)}.",
                    students=(student,),
                    seats=(seat,),
                )
            ]

        violations: list[ConstraintViolation] = []
        for rule in self.rules:
            violations.extend(rule.check_candidate(student, seat, assignments, self.context))
        return violations

    def _matching_for_students(
        self,
        students: tuple[str, ...],
        occupied_seats: set[SeatCoordinate],
    ) -> dict[str, SeatCoordinate] | None:
        domains = {
            student: [
                seat
                for seat in self.context.allowed_seats_by_student[student]
                if seat not in occupied_seats
            ]
            for student in students
        }
        if any(not domain for domain in domains.values()):
            return None

        for domain in domains.values():
            self._rng.shuffle(domain)

        ordered_students = sorted(
            students,
            key=lambda student: (
                len(domains[student]),
                -self._constraint_degree(student),
                self._rng.random(),
            ),
        )
        seat_to_student: dict[SeatCoordinate, str] = {}

        def try_assign(student: str, visited: set[SeatCoordinate]) -> bool:
            for seat in domains[student]:
                if seat in visited:
                    continue
                visited.add(seat)
                current_owner = seat_to_student.get(seat)
                if current_owner is None or try_assign(current_owner, visited):
                    seat_to_student[seat] = student
                    return True
            return False

        for student in ordered_students:
            if not try_assign(student, set()):
                return None

        return {student: seat for seat, student in seat_to_student.items()}

    def _select_next_student(
        self,
        remaining_students: tuple[str, ...],
        occupied_seats: set[SeatCoordinate],
    ) -> str:
        def score(student: str) -> tuple[int, int, float]:
            domain_size = sum(
                1
                for seat in self.context.allowed_seats_by_student[student]
                if seat not in occupied_seats
            )
            return (domain_size, -self._constraint_degree(student), self._rng.random())

        return min(remaining_students, key=score)

    def _solve_pairwise(
        self,
        assignments: dict[str, SeatCoordinate],
        pairwise_students: tuple[str, ...],
        unary_only_students: tuple[str, ...],
    ) -> dict[str, SeatCoordinate] | None:
        occupied_seats = set(assignments.values())

        if not pairwise_students:
            matching = self._matching_for_students(unary_only_students, occupied_seats)
            if matching is None:
                return None
            solved_assignments = dict(assignments)
            solved_assignments.update(matching)
            return solved_assignments

        student = self._select_next_student(pairwise_students, occupied_seats)
        remaining_pairwise = tuple(other for other in pairwise_students if other != student)
        candidate_seats = [
            seat
            for seat in self.context.allowed_seats_by_student[student]
            if seat not in occupied_seats
        ]
        self._rng.shuffle(candidate_seats)

        for seat in candidate_seats:
            violations = self._check_candidate(student, seat, assignments)
            if violations:
                continue
            assignments[student] = seat
            next_occupied = occupied_seats | {seat}
            remaining_students = remaining_pairwise + unary_only_students
            if remaining_students and self._matching_for_students(remaining_students, next_occupied) is None:
                del assignments[student]
                continue
            result = self._solve_pairwise(assignments, remaining_pairwise, unary_only_students)
            if result is not None:
                return result
            del assignments[student]
        return None

    def generate_plan(self, random_seed: int | None = None) -> SeatingPlan:
        seed = random_seed if random_seed is not None else random.randint(1, 999_999)
        self._rng = random.Random(seed)

        assignments = self._initial_assignments()
        pairwise_students = tuple(
            student
            for student in self.context.active_students
            if student not in assignments and student in self.context.pairwise_students
        )
        unary_only_students = tuple(
            student
            for student in self.context.active_students
            if student not in assignments and student not in self.context.pairwise_students
        )
        solved_assignments = self._solve_pairwise(assignments, pairwise_students, unary_only_students)
        if solved_assignments is None:
            raise NoSeatingPlanFound(
                "Aucun plan de classe ne satisfait les contraintes actives. "
                "Veuillez assouplir la configuration puis relancer la generation."
            )

        seat_map = {seat: None for seat in self.room.seats}
        for student, seat in solved_assignments.items():
            seat_map[seat] = student

        plan = SeatingPlan(room=self.room, seat_assignments=seat_map, generated_with_seed=seed)
        violations = self.validate_plan(plan)
        if violations:
            detail = "\n".join(violation.message for violation in violations)
            raise NoSeatingPlanFound("Le solveur a produit un plan invalide.\n" + detail)
        return plan

    def validate_plan(self, plan: SeatingPlan) -> list[ConstraintViolation]:
        assignments: dict[str, SeatCoordinate] = {}
        violations: list[ConstraintViolation] = []
        active_students = set(self.context.active_students)

        for seat, student in plan.seat_assignments.items():
            if student is None:
                continue
            if seat not in self.context.all_seats:
                violations.append(
                    ConstraintViolation(
                        rule_name="seat_existence",
                        message=f"Place inconnue utilisee dans le plan : {seat.to_dict()}",
                        students=(student,),
                        seats=(seat,),
                    )
                )
                continue
            if student not in self.roster:
                violations.append(
                    ConstraintViolation(
                        rule_name="roster",
                        message=f"{student} ne fait pas partie de la liste de classe.",
                        students=(student,),
                        seats=(seat,),
                    )
                )
                continue
            if student in self.config.absent_students:
                violations.append(
                    ConstraintViolation(
                        rule_name="absence",
                        message=f"{student} est marque absent et ne peut pas etre place.",
                        students=(student,),
                        seats=(seat,),
                    )
                )
                continue
            if student in assignments:
                violations.append(
                    ConstraintViolation(
                        rule_name="duplicate_student",
                        message=f"{student} est assigne plus d'une fois.",
                        students=(student,),
                        seats=(assignments[student], seat),
                    )
                )
                continue
            assignments[student] = seat

        missing_students = sorted(active_students - set(assignments))
        for student in missing_students:
            violations.append(
                ConstraintViolation(
                    rule_name="missing_student",
                    message=f"{student} n'est pas place sur le plan courant.",
                    students=(student,),
                )
            )

        for rule in self.rules:
            violations.extend(rule.check_complete(assignments, self.context))

        deduped: list[ConstraintViolation] = []
        seen_keys: set[tuple[object, ...]] = set()
        for violation in violations:
            key = violation.dedupe_key()
            if key in seen_keys:
                continue
            seen_keys.add(key)
            deduped.append(violation)
        return deduped
