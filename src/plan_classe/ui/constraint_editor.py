from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from ..models import ColumnRestriction, ConstraintConfig, RoomLayout, SeatCoordinate, SeatLock


class ConstraintEditorDialog(tk.Toplevel):
    def __init__(
        self,
        parent: tk.Misc,
        room: RoomLayout,
        students: list[str],
        config: ConstraintConfig,
    ) -> None:
        super().__init__(parent)
        self.room = room
        self.students = students
        self.result: ConstraintConfig | None = None

        self.title("Contraintes")
        self.geometry("980x760")
        self.minsize(900, 700)
        self.configure(bg="#F7F5EF")
        self.transient(parent)
        self.grab_set()

        self.front_rows_var = tk.StringVar(value=self._format_rows(config.front_rows))
        self.back_rows_var = tk.StringVar(value=self._format_rows(config.back_rows))

        self._build_layout(config)
        self.protocol("WM_DELETE_WINDOW", self._on_cancel)

    @classmethod
    def open(
        cls,
        parent: tk.Misc,
        room: RoomLayout,
        students: list[str],
        config: ConstraintConfig,
    ) -> ConstraintConfig | None:
        dialog = cls(parent, room, students, config)
        dialog.wait_window()
        return dialog.result

    def _build_layout(self, config: ConstraintConfig) -> None:
        container = ttk.Frame(self, padding=18)
        container.pack(fill="both", expand=True)

        ttk.Label(container, text="Modifier les contraintes", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        ttk.Label(
            container,
            text="Tout se fait ici. Les changements seront appliques et enregistres pour les prochains lancements.",
            foreground="#5F6B73",
        ).pack(anchor="w", pady=(4, 14))

        notebook = ttk.Notebook(container)
        notebook.pack(fill="both", expand=True)

        lists_tab = ttk.Frame(notebook, padding=14)
        relations_tab = ttk.Frame(notebook, padding=14)
        advanced_tab = ttk.Frame(notebook, padding=14)
        notebook.add(lists_tab, text="Listes")
        notebook.add(relations_tab, text="Relations")
        notebook.add(advanced_tab, text="Colonnes / places")

        self._build_lists_tab(lists_tab, config)
        self._build_relations_tab(relations_tab, config)
        self._build_advanced_tab(advanced_tab, config)

        footer = ttk.Frame(container)
        footer.pack(fill="x", pady=(14, 0))
        ttk.Button(footer, text="Annuler", command=self._on_cancel).pack(side="right")
        ttk.Button(footer, text="Enregistrer et appliquer", command=self._on_submit).pack(side="right", padx=(0, 8))

    def _build_lists_tab(self, parent: ttk.Frame, config: ConstraintConfig) -> None:
        row_frame = ttk.Frame(parent)
        row_frame.pack(fill="x", pady=(0, 14))

        ttk.Label(row_frame, text="Rangees devant (ex: 1,2)").grid(row=0, column=0, sticky="w")
        ttk.Entry(row_frame, textvariable=self.front_rows_var, width=18).grid(row=1, column=0, sticky="w", padx=(0, 16))
        ttk.Label(row_frame, text="Rangees au fond (ex: 3,4)").grid(row=0, column=1, sticky="w")
        ttk.Entry(row_frame, textvariable=self.back_rows_var, width=18).grid(row=1, column=1, sticky="w")

        picker_frame = ttk.Frame(parent)
        picker_frame.pack(fill="both", expand=True)

        self.absent_listbox = self._create_student_listbox(
            picker_frame,
            "Absents",
            config.absent_students,
            column=0,
        )
        self.front_listbox = self._create_student_listbox(
            picker_frame,
            "Eleves devant",
            config.front_students,
            column=1,
        )
        self.back_listbox = self._create_student_listbox(
            picker_frame,
            "Eleves au fond",
            config.back_students,
            column=2,
        )

    def _build_relations_tab(self, parent: ttk.Frame, config: ConstraintConfig) -> None:
        ttk.Label(
            parent,
            text="Une ligne par paire. Format : Nom A | Nom B",
            foreground="#5F6B73",
        ).pack(anchor="w", pady=(0, 10))

        row = ttk.Frame(parent)
        row.pack(fill="both", expand=True)

        left = ttk.LabelFrame(row, text="Interdits cote a cote", padding=10)
        left.pack(side="left", fill="both", expand=True, padx=(0, 8))
        right = ttk.LabelFrame(row, text="Obliges cote a cote", padding=10)
        right.pack(side="left", fill="both", expand=True, padx=(8, 0))

        self.not_adjacent_text = tk.Text(left, wrap="word", font=("Consolas", 10), height=22, relief="flat")
        self.not_adjacent_text.pack(fill="both", expand=True)
        self.not_adjacent_text.insert("1.0", self._format_pairs(config.not_adjacent))

        self.must_adjacent_text = tk.Text(right, wrap="word", font=("Consolas", 10), height=22, relief="flat")
        self.must_adjacent_text.pack(fill="both", expand=True)
        self.must_adjacent_text.insert("1.0", self._format_pairs(config.must_be_adjacent))

    def _build_advanced_tab(self, parent: ttk.Frame, config: ConstraintConfig) -> None:
        ttk.Label(
            parent,
            text="Colonnes : Nom | allowed=left,center | forbidden=right",
            foreground="#5F6B73",
        ).pack(anchor="w")
        ttk.Label(
            parent,
            text="Places verrouillees : Nom | row=1 | column=left | seat=1",
            foreground="#5F6B73",
        ).pack(anchor="w", pady=(0, 10))

        top = ttk.LabelFrame(parent, text="Restrictions de colonnes", padding=10)
        top.pack(fill="both", expand=True, pady=(0, 10))
        self.column_text = tk.Text(top, wrap="word", font=("Consolas", 10), height=12, relief="flat")
        self.column_text.pack(fill="both", expand=True)
        self.column_text.insert("1.0", self._format_column_restrictions(config))

        bottom = ttk.LabelFrame(parent, text="Places verrouillees", padding=10)
        bottom.pack(fill="both", expand=True)
        self.locked_text = tk.Text(bottom, wrap="word", font=("Consolas", 10), height=12, relief="flat")
        self.locked_text.pack(fill="both", expand=True)
        self.locked_text.insert("1.0", self._format_locked_seats(config))

    def _create_student_listbox(
        self,
        parent: ttk.Frame,
        title: str,
        selected_students: frozenset[str],
        column: int,
    ) -> tk.Listbox:
        frame = ttk.LabelFrame(parent, text=title, padding=10)
        frame.grid(row=0, column=column, sticky="nsew", padx=(0 if column == 0 else 8, 0))
        parent.grid_columnconfigure(column, weight=1)
        parent.grid_rowconfigure(0, weight=1)

        listbox = tk.Listbox(
            frame,
            selectmode="multiple",
            exportselection=False,
            height=18,
            relief="flat",
            font=("Segoe UI", 10),
        )
        listbox.pack(fill="both", expand=True)
        for index, student in enumerate(self.students):
            listbox.insert("end", student)
            if student in selected_students:
                listbox.selection_set(index)
        return listbox

    def _selected_students(self, listbox: tk.Listbox) -> frozenset[str]:
        return frozenset(listbox.get(index) for index in listbox.curselection())

    def _format_rows(self, rows: frozenset[int]) -> str:
        return ",".join(str(value) for value in sorted(rows))

    def _format_pairs(self, pairs: tuple[tuple[str, str], ...]) -> str:
        return "\n".join(f"{left} | {right}" for left, right in pairs)

    def _format_column_restrictions(self, config: ConstraintConfig) -> str:
        lines = []
        for student, restriction in sorted(config.column_restrictions.items()):
            allowed = ",".join(sorted(restriction.allowed))
            forbidden = ",".join(sorted(restriction.forbidden))
            lines.append(f"{student} | allowed={allowed} | forbidden={forbidden}")
        return "\n".join(lines)

    def _format_locked_seats(self, config: ConstraintConfig) -> str:
        lines = []
        for lock in config.locked_seats:
            lines.append(
                f"{lock.student} | row={lock.seat.row} | column={lock.seat.column} | seat={lock.seat.seat_index}"
            )
        return "\n".join(lines)

    def _parse_rows(self, raw_value: str, label: str) -> frozenset[int]:
        if not raw_value.strip():
            raise ValueError(f"{label} ne peut pas etre vide.")
        try:
            return frozenset(int(chunk.strip()) for chunk in raw_value.split(",") if chunk.strip())
        except ValueError as exc:
            raise ValueError(f"{label} doit contenir des nombres separes par des virgules.") from exc

    def _parse_pairs(self, widget: tk.Text, label: str) -> tuple[tuple[str, str], ...]:
        pairs: list[tuple[str, str]] = []
        for line_number, raw_line in enumerate(widget.get("1.0", "end").splitlines(), start=1):
            line = raw_line.strip()
            if not line:
                continue
            parts = [part.strip() for part in line.split("|")]
            if len(parts) != 2 or not parts[0] or not parts[1]:
                raise ValueError(f"{label}, ligne {line_number} : utiliser 'Nom A | Nom B'.")
            pairs.append((parts[0], parts[1]))
        return tuple(pairs)

    def _parse_column_restrictions(self) -> dict[str, ColumnRestriction]:
        restrictions: dict[str, ColumnRestriction] = {}
        for line_number, raw_line in enumerate(self.column_text.get("1.0", "end").splitlines(), start=1):
            line = raw_line.strip()
            if not line:
                continue
            parts = [part.strip() for part in line.split("|") if part.strip()]
            if len(parts) < 2:
                raise ValueError(
                    f"Restrictions de colonnes, ligne {line_number} : syntaxe attendue 'Nom | allowed=... | forbidden=...'."
                )
            student = parts[0]
            allowed: set[str] = set()
            forbidden: set[str] = set()
            for part in parts[1:]:
                if "=" not in part:
                    raise ValueError(f"Restrictions de colonnes, ligne {line_number} : '{part}' est invalide.")
                key, value = [chunk.strip().lower() for chunk in part.split("=", 1)]
                values = {item.strip().lower() for item in value.split(",") if item.strip()}
                if key == "allowed":
                    allowed = values
                elif key == "forbidden":
                    forbidden = values
                else:
                    raise ValueError(f"Restrictions de colonnes, ligne {line_number} : cle inconnue '{key}'.")
            restrictions[student] = ColumnRestriction(
                allowed=frozenset(allowed),
                forbidden=frozenset(forbidden),
            )
        return restrictions

    def _parse_locked_seats(self) -> tuple[SeatLock, ...]:
        locks: list[SeatLock] = []
        for line_number, raw_line in enumerate(self.locked_text.get("1.0", "end").splitlines(), start=1):
            line = raw_line.strip()
            if not line:
                continue
            parts = [part.strip() for part in line.split("|") if part.strip()]
            if len(parts) != 4:
                raise ValueError(
                    f"Places verrouillees, ligne {line_number} : syntaxe attendue 'Nom | row=1 | column=left | seat=1'."
                )
            student = parts[0]
            values: dict[str, str] = {}
            for part in parts[1:]:
                if "=" not in part:
                    raise ValueError(f"Places verrouillees, ligne {line_number} : '{part}' est invalide.")
                key, value = [chunk.strip().lower() for chunk in part.split("=", 1)]
                values[key] = value
            try:
                locks.append(
                    SeatLock(
                        student=student,
                        seat=SeatCoordinate(
                            row=int(values["row"]),
                            column=values["column"],
                            seat_index=int(values["seat"]),
                        ),
                    )
                )
            except (KeyError, ValueError) as exc:
                raise ValueError(f"Places verrouillees, ligne {line_number} : informations incompletes.") from exc
        return tuple(locks)

    def _on_submit(self) -> None:
        try:
            config = ConstraintConfig(
                front_rows=self._parse_rows(self.front_rows_var.get(), "Rangees devant"),
                back_rows=self._parse_rows(self.back_rows_var.get(), "Rangees au fond"),
                absent_students=self._selected_students(self.absent_listbox),
                not_adjacent=self._parse_pairs(self.not_adjacent_text, "Interdits cote a cote"),
                must_be_adjacent=self._parse_pairs(self.must_adjacent_text, "Obliges cote a cote"),
                front_students=self._selected_students(self.front_listbox),
                back_students=self._selected_students(self.back_listbox),
                column_restrictions=self._parse_column_restrictions(),
                locked_seats=self._parse_locked_seats(),
            )
        except ValueError as exc:
            messagebox.showerror("Contraintes invalides", str(exc), parent=self)
            return

        self.result = config
        self.destroy()

    def _on_cancel(self) -> None:
        self.result = None
        self.destroy()
