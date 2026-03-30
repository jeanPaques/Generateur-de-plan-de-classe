from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import messagebox

from .config_loader import ConfigurationError
from .constraints import ConstraintConfigurationError, NoSeatingPlanFound
from .services.planner_service import PlanningService
from .ui.main_window import ClassroomPlannerWindow


def main(project_root: Path | None = None) -> None:
    root = project_root or Path(__file__).resolve().parents[2]
    try:
        service = PlanningService(root)
    except (ConfigurationError, ConstraintConfigurationError, NoSeatingPlanFound) as exc:
        fallback_root = tk.Tk()
        fallback_root.withdraw()
        messagebox.showerror("Chargement impossible", str(exc), parent=fallback_root)
        fallback_root.destroy()
        return
    window = ClassroomPlannerWindow(service)
    window.mainloop()
