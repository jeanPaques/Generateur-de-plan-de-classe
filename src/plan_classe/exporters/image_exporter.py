from __future__ import annotations

from pathlib import Path

from ..models import SeatingPlan
from ..services.rendering import create_plan_image


def export_image(plan: SeatingPlan, destination: Path) -> None:
    image = create_plan_image(plan, scale=2)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.suffix.lower() in {".jpg", ".jpeg"}:
        image = image.convert("RGB")
        image.save(destination, format="JPEG", quality=95)
        return
    image.save(destination, format="PNG")
