from __future__ import annotations

from datetime import datetime
from pathlib import Path

from ..config_loader import (
    ConfigurationError,
    load_constraints,
    load_room_layout,
    load_student_names,
    save_constraints,
)
from ..constraints import ConstraintEngine, ConstraintViolation, NoSeatingPlanFound
from ..exporters.image_exporter import export_image
from ..exporters.pdf_exporter import export_pdf
from ..exporters.tabular_exporter import export_csv, export_excel
from ..models import ConstraintConfig, RoomLayout, SeatCoordinate, SeatingPlan
from ..utils import resource_path  


class PlanningService:
    def __init__(self, project_root: Path) -> None:
        self.project_root = project_root
        self.room_path = resource_path("config/room_layout.json")
        self.constraints_path = resource_path("config/constraints.json")
        self.students_path = resource_path("data/students.csv")
        self.room: RoomLayout
        self.roster: list[str]
        self.constraints: ConstraintConfig
        self.engine: ConstraintEngine
        self.current_plan: SeatingPlan | None = None
        self.last_violations: list[ConstraintViolation] = []
        self.reload()

    def reload(self) -> None:
        self.room = load_room_layout(self.room_path)
        self.roster = load_student_names(self.students_path)
        self.constraints = load_constraints(self.constraints_path)
        self.engine = ConstraintEngine(self.room, self.roster, self.constraints)
        self.current_plan = None
        self.last_violations = []

    def generate_new_plan(self) -> SeatingPlan:
        self.current_plan = self.engine.generate_plan()
        self.last_violations = []
        return self.current_plan

    def validate_current_plan(self) -> list[ConstraintViolation]:
        if self.current_plan is None:
            raise NoSeatingPlanFound("Aucun plan n'est actuellement charge.")
        self.last_violations = self.engine.validate_plan(self.current_plan)
        return self.last_violations

    def swap_seats(self, source: SeatCoordinate, target: SeatCoordinate) -> SeatingPlan:
        if self.current_plan is None:
            raise NoSeatingPlanFound("Aucun plan n'est actuellement charge.")
        self.current_plan.swap_seats(source, target)
        self.last_violations = self.engine.validate_plan(self.current_plan)
        return self.current_plan

    def current_plan_or_raise(self) -> SeatingPlan:
        if self.current_plan is None:
            raise NoSeatingPlanFound("Aucun plan n'est actuellement charge.")
        return self.current_plan

    def active_student_count(self) -> int:
        return len(self.engine.context.active_students)

    def empty_seat_count(self) -> int:
        return self.room.seat_count - self.active_student_count()

    def update_constraints(self, constraints: ConstraintConfig, persist: bool = True) -> None:
        new_engine = ConstraintEngine(self.room, self.roster, constraints)
        if persist:
            save_constraints(self.constraints_path, constraints)
        self.constraints = constraints
        self.engine = new_engine
        if self.current_plan is not None:
            self.last_violations = self.engine.validate_plan(self.current_plan)
        else:
            self.last_violations = []

    def constraint_summary_lines(self) -> list[str]:
        config = self.constraints
        column_lines = [
            f"{student}: +{','.join(sorted(restriction.allowed)) or '-'} / -{','.join(sorted(restriction.forbidden)) or '-'}"
            for student, restriction in sorted(config.column_restrictions.items())
        ]
        lock_lines = [
            f"{lock.student} -> {lock.seat.label(self.room)}"
            for lock in config.locked_seats
        ]
        lines = [
            f"Rangees devant : {', '.join(str(value) for value in sorted(config.front_rows))}",
            f"Rangees fond : {', '.join(str(value) for value in sorted(config.back_rows))}",
            f"Absents : {', '.join(sorted(config.absent_students)) if config.absent_students else 'aucun'}",
            f"Eleves devant : {', '.join(sorted(config.front_students)) if config.front_students else 'aucun'}",
            f"Eleves au fond : {', '.join(sorted(config.back_students)) if config.back_students else 'aucun'}",
            "Interdits cote a cote : "
            + ("; ".join(f"{left} / {right}" for left, right in config.not_adjacent) if config.not_adjacent else "aucun"),
            "Obliges cote a cote : "
            + ("; ".join(f"{left} / {right}" for left, right in config.must_be_adjacent) if config.must_be_adjacent else "aucun"),
            "Restrictions de colonnes : "
            + ("; ".join(column_lines) if column_lines else "aucune"),
            "Places verrouillees : " + ("; ".join(lock_lines) if lock_lines else "aucune"),
        ]
        return lines

    def export_current_plan(self, destination: Path) -> str:
        plan = self.current_plan_or_raise()
        suffix = destination.suffix.lower()
        if suffix == ".pdf":
            export_pdf(plan, destination)
            return "PDF"
        if suffix in {".png", ".jpg", ".jpeg"}:
            export_image(plan, destination)
            return "image"
        if suffix == ".csv":
            export_csv(plan, destination)
            return "CSV"
        if suffix == ".xlsx":
            export_excel(plan, destination)
            return "Excel"
        raise ValueError("Format non supporte. Choisir PDF, PNG, JPEG, CSV ou XLSX.")

    def default_export_name(self) -> str:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"plan_classe_{timestamp}"
