from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ..config_loader import ConfigurationError
from ..constraints import ConstraintConfigurationError, NoSeatingPlanFound
from ..exporters import OptionalDependencyError
from ..models import SeatCoordinate
from ..services.planner_service import PlanningService
from ..services.rendering import PALETTE, Rect, draw_plan_on_canvas
from .constraint_editor import ConstraintEditorDialog


class ClassroomPlannerWindow(tk.Tk):
    def __init__(self, service: PlanningService) -> None:
        super().__init__()
        self.service = service
        self.title("Plan de classe")
        self.geometry("1400x820")
        self.minsize(1240, 760)
        self.configure(bg=PALETTE["background"])

        self._seat_rects: dict[SeatCoordinate, Rect] = {}
        self._highlighted_seats: set[SeatCoordinate] = set()
        self._selected_seat: SeatCoordinate | None = None
        self._drag_source: SeatCoordinate | None = None
        self._drag_overlay: int | None = None

        self.status_var = tk.StringVar(value="")
        self.plan_stats_var = tk.StringVar(value="")

        self._configure_styles()
        self._build_layout()
        self._bind_canvas_events()

        try:
            self.service.generate_new_plan()
        except (ConfigurationError, NoSeatingPlanFound) as exc:
            messagebox.showerror("Chargement impossible", str(exc), parent=self)
            self.after(50, self.destroy)
            return

        self._refresh_everything()

    def _configure_styles(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Main.TFrame", background=PALETTE["background"])
        style.configure("Card.TFrame", background=PALETTE["panel"])
        style.configure("Card.TLabelframe", background=PALETTE["panel"], borderwidth=0)
        style.configure(
            "Card.TLabelframe.Label",
            background=PALETTE["panel"],
            foreground=PALETTE["ink"],
            font=("Segoe UI", 10, "bold"),
        )
        style.configure("Title.TLabel", background=PALETTE["background"], foreground=PALETTE["ink"], font=("Segoe UI", 18, "bold"))
        style.configure("Body.TLabel", background=PALETTE["panel"], foreground=PALETTE["ink"], font=("Segoe UI", 10))
        style.configure("Muted.TLabel", background=PALETTE["background"], foreground=PALETTE["muted"], font=("Segoe UI", 10))
        style.configure("Primary.TButton", font=("Segoe UI", 10, "bold"), padding=(12, 9))

    def _build_layout(self) -> None:
        root = ttk.Frame(self, style="Main.TFrame", padding=18)
        root.pack(fill="both", expand=True)

        header = ttk.Frame(root, style="Main.TFrame")
        header.pack(fill="x", pady=(0, 10))
        ttk.Label(header, text="Plan de classe", style="Title.TLabel").pack(anchor="w")

        body = ttk.Frame(root, style="Main.TFrame")
        body.pack(fill="both", expand=True)

        canvas_card = ttk.Frame(body, style="Card.TFrame", padding=14)
        canvas_card.pack(side="left", fill="both", expand=True)
        self.canvas = tk.Canvas(canvas_card, bg=PALETTE["background"], highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        sidebar = ttk.Frame(body, style="Main.TFrame", width=300)
        sidebar.pack(side="right", fill="y", padx=(14, 0))
        sidebar.pack_propagate(False)

        actions = ttk.Frame(sidebar, style="Card.TFrame", padding=12)
        actions.pack(fill="x", pady=(0, 10))
        actions.grid_columnconfigure(0, weight=1)
        actions.grid_columnconfigure(1, weight=1)
        ttk.Button(actions, text="Generer", style="Primary.TButton", command=self._on_generate_plan).grid(row=0, column=0, sticky="ew", padx=(0, 6), pady=(0, 8))
        ttk.Button(actions, text="Contraintes", style="Primary.TButton", command=self._on_edit_constraints).grid(row=0, column=1, sticky="ew", padx=(6, 0), pady=(0, 8))
        ttk.Button(actions, text="Appliquer", style="Primary.TButton", command=self._on_apply_constraints).grid(row=1, column=0, sticky="ew", padx=(0, 6))
        ttk.Button(actions, text="Exporter", style="Primary.TButton", command=self._on_export).grid(row=1, column=1, sticky="ew", padx=(6, 0))

        stats_card = ttk.LabelFrame(sidebar, text="Plan", style="Card.TLabelframe", padding=12)
        stats_card.pack(fill="x", pady=(0, 10))
        ttk.Label(stats_card, textvariable=self.plan_stats_var, style="Body.TLabel", justify="left", wraplength=260).pack(anchor="w")

        constraints_card = ttk.LabelFrame(sidebar, text="Contraintes", style="Card.TLabelframe", padding=12)
        constraints_card.pack(fill="both", expand=False, pady=(0, 10))
        self.constraints_text = tk.Text(
            constraints_card,
            height=13,
            wrap="word",
            bg=PALETTE["panel"],
            fg=PALETTE["ink"],
            relief="flat",
            font=("Consolas", 10),
        )
        self.constraints_text.pack(fill="both", expand=True)

        violations_card = ttk.LabelFrame(sidebar, text="Controle", style="Card.TLabelframe", padding=12)
        violations_card.pack(fill="both", expand=True)
        self.violations_text = tk.Text(
            violations_card,
            wrap="word",
            bg=PALETTE["panel"],
            fg=PALETTE["ink"],
            relief="flat",
            font=("Consolas", 10),
        )
        self.violations_text.pack(fill="both", expand=True)

        ttk.Label(
            sidebar,
            textvariable=self.status_var,
            style="Muted.TLabel",
            wraplength=280,
            justify="left",
        ).pack(anchor="w", pady=(10, 0))

    def _bind_canvas_events(self) -> None:
        self.canvas.bind("<ButtonPress-1>", self._on_canvas_press)
        self.canvas.bind("<B1-Motion>", self._on_canvas_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_canvas_release)

    def _seat_from_point(self, x_position: int, y_position: int) -> SeatCoordinate | None:
        for seat, rect in self._seat_rects.items():
            if rect.left <= x_position <= rect.right and rect.top <= y_position <= rect.bottom:
                return seat
        return None

    def _on_canvas_press(self, event: tk.Event) -> None:
        seat = self._seat_from_point(event.x, event.y)
        if seat is None:
            return
        student = self.service.current_plan_or_raise().seat_assignments.get(seat)
        if student is None:
            return
        self._selected_seat = seat
        self._drag_source = seat
        self._drag_overlay = self.canvas.create_text(
            event.x,
            event.y - 18,
            text=student,
            fill=PALETTE["accent"],
            font=("Segoe UI", 12, "bold"),
        )
        self._refresh_canvas()

    def _on_canvas_drag(self, event: tk.Event) -> None:
        if self._drag_overlay is None:
            return
        self.canvas.coords(self._drag_overlay, event.x, event.y - 18)

    def _on_canvas_release(self, event: tk.Event) -> None:
        if self._drag_source is None:
            return

        source_seat = self._drag_source
        target_seat = self._seat_from_point(event.x, event.y)

        if self._drag_overlay is not None:
            self.canvas.delete(self._drag_overlay)

        self._drag_overlay = None
        self._drag_source = None
        self._selected_seat = None

        if target_seat is not None and target_seat != source_seat:
            self.service.swap_seats(source_seat, target_seat)
            self._highlighted_seats = {seat for violation in self.service.last_violations for seat in violation.seats}
            if self.service.last_violations:
                self.status_var.set("Permutation effectuee. Le plan doit encore etre regularise.")
            else:
                self.status_var.set("Permutation effectuee. Le plan reste conforme.")

        self._refresh_everything()

    def _set_text(self, widget: tk.Text, content: str) -> None:
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", content)
        widget.configure(state="disabled")

    def _set_violations(self, violations) -> None:
        if not violations:
            self._set_text(self.violations_text, "Aucune violation.\nLe plan courant respecte les contraintes actives.")
            return
        content = "\n\n".join(f"{index}. {violation.message}" for index, violation in enumerate(violations, start=1))
        self._set_text(self.violations_text, content)

    def _refresh_canvas(self) -> None:
        self._seat_rects = draw_plan_on_canvas(
            self.canvas,
            self.service.current_plan_or_raise(),
            highlighted_seats=self._highlighted_seats,
            selected_seat=self._selected_seat,
        )

    def _refresh_summary(self) -> None:
        plan = self.service.current_plan_or_raise()
        self.plan_stats_var.set(
            "\n".join(
                [
                    f"{len(plan.assigned_students())} eleves places",
                    f"{plan.empty_seat_count()} places libres",
                ]
            )
        )
        self._set_text(self.constraints_text, "\n".join(self.service.constraint_summary_lines()))

    def _refresh_everything(self, status_message: str | None = None) -> None:
        self._refresh_canvas()
        self._refresh_summary()
        self._set_violations(self.service.last_violations)
        if status_message is not None:
            self.status_var.set(status_message)

    def _on_generate_plan(self) -> None:
        try:
            self.service.generate_new_plan()
        except (ConfigurationError, NoSeatingPlanFound) as exc:
            messagebox.showerror("Generation impossible", str(exc), parent=self)
            return
        self._highlighted_seats = set()
        self._refresh_everything("Nouveau plan genere.")

    def _on_edit_constraints(self) -> None:
        new_config = ConstraintEditorDialog.open(
            self,
            room=self.service.room,
            students=self.service.roster,
            config=self.service.constraints,
        )
        if new_config is None:
            return
        try:
            self.service.update_constraints(new_config, persist=True)
        except (ConfigurationError, ConstraintConfigurationError) as exc:
            messagebox.showerror("Contraintes invalides", str(exc), parent=self)
            return

        self._highlighted_seats = {seat for violation in self.service.last_violations for seat in violation.seats}
        self._refresh_everything("Contraintes mises a jour.")
        self._on_apply_constraints()

    def _on_apply_constraints(self) -> None:
        try:
            violations = self.service.validate_current_plan()
        except NoSeatingPlanFound as exc:
            messagebox.showerror("Validation impossible", str(exc), parent=self)
            return

        self._highlighted_seats = {seat for violation in violations for seat in violation.seats}
        self._refresh_everything("Plan conforme." if not violations else "Le plan courant doit etre corrige.")
        if not violations:
            return

        if messagebox.askyesno(
            "Plan non conforme",
            "Les contraintes ne sont pas toutes respectees.\n\nGenerer automatiquement un plan valide ?",
            parent=self,
        ):
            self._on_generate_plan()

    def _on_export(self) -> None:
        destination = filedialog.asksaveasfilename(
            parent=self,
            title="Exporter le plan",
            initialfile=self.service.default_export_name(),
            defaultextension=".pdf",
            filetypes=[
                ("PDF", "*.pdf"),
                ("PNG", "*.png"),
                ("JPEG", "*.jpg"),
                ("CSV", "*.csv"),
                ("Excel", "*.xlsx"),
            ],
        )
        if not destination:
            return
        try:
            exported_format = self.service.export_current_plan(Path(destination))
        except (OptionalDependencyError, ValueError, OSError) as exc:
            messagebox.showerror("Export impossible", str(exc), parent=self)
            return
        self.status_var.set(f"Export {exported_format} cree : {destination}")
