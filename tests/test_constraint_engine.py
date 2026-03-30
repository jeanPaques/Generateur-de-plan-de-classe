from __future__ import annotations

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from plan_classe.config_loader import load_constraints, load_room_layout, load_student_names
from plan_classe.constraints import ConstraintEngine
from plan_classe.models import ColumnRestriction, ConstraintConfig, SeatCoordinate, SeatLock


class ConstraintEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.room = load_room_layout(PROJECT_ROOT / "config" / "room_layout.json")
        cls.students = load_student_names(PROJECT_ROOT / "data" / "students.csv")
        cls.base_constraints = load_constraints(PROJECT_ROOT / "config" / "constraints.json")

    def test_room_contains_expected_number_of_seats(self) -> None:
        self.assertEqual(self.room.seat_count, 28)

    def test_solver_places_all_active_students(self) -> None:
        engine = ConstraintEngine(self.room, self.students, self.base_constraints)
        plan = engine.generate_plan(random_seed=7)
        self.assertEqual(len(plan.assigned_students()), len(self.students))
        self.assertEqual(plan.empty_seat_count(), 4)
        self.assertEqual(engine.validate_plan(plan), [])

    def test_locked_seat_is_respected(self) -> None:
        constraints = ConstraintConfig(
            locked_seats=(
                SeatLock(
                    student="Jean",
                    seat=SeatCoordinate(row=1, column="left", seat_index=1),
                ),
            )
        )
        engine = ConstraintEngine(self.room, self.students, constraints)
        plan = engine.generate_plan(random_seed=19)
        self.assertEqual(plan.seat_for_student("Jean"), SeatCoordinate(1, "left", 1))

    def test_column_restriction_and_absence_are_respected(self) -> None:
        constraints = ConstraintConfig(
            absent_students=frozenset({"Emma"}),
            column_restrictions={
                "Amir": ColumnRestriction(allowed=frozenset({"center"})),
            },
        )
        engine = ConstraintEngine(self.room, self.students, constraints)
        plan = engine.generate_plan(random_seed=23)
        self.assertIsNone(plan.seat_for_student("Emma"))
        self.assertEqual(plan.seat_for_student("Amir").column, "center")

    def test_must_be_adjacent_pair_is_placed_on_same_bench(self) -> None:
        constraints = ConstraintConfig(
            must_be_adjacent=(("Ikram", "Zainab"),),
        )
        engine = ConstraintEngine(self.room, self.students, constraints)
        plan = engine.generate_plan(random_seed=31)
        seat_ikram = plan.seat_for_student("Ikram")
        seat_zainab = plan.seat_for_student("Zainab")
        self.assertIsNotNone(seat_ikram)
        self.assertIsNotNone(seat_zainab)
        assert seat_ikram is not None
        assert seat_zainab is not None
        self.assertEqual(seat_ikram.row, seat_zainab.row)
        self.assertEqual(seat_ikram.column, seat_zainab.column)
        self.assertEqual(abs(seat_ikram.seat_index - seat_zainab.seat_index), 1)


if __name__ == "__main__":
    unittest.main()
