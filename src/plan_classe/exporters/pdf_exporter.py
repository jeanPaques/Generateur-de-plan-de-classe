from __future__ import annotations

import io
from pathlib import Path

from ..exporters import OptionalDependencyError
from ..models import SeatingPlan
from ..services.rendering import create_plan_image


def export_pdf(plan: SeatingPlan, destination: Path) -> None:
    try:
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib.utils import ImageReader
        from reportlab.pdfgen import canvas
    except ImportError as exc:
        raise OptionalDependencyError("reportlab est requis pour exporter un PDF.") from exc

    image = create_plan_image(plan, scale=2)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)

    destination.parent.mkdir(parents=True, exist_ok=True)
    pdf = canvas.Canvas(str(destination), pagesize=landscape(A4))
    page_width, page_height = landscape(A4)
    margin = 24
    max_width = page_width - (margin * 2)
    max_height = page_height - (margin * 2)

    scale_ratio = min(max_width / image.width, max_height / image.height)
    render_width = image.width * scale_ratio
    render_height = image.height * scale_ratio
    x_position = (page_width - render_width) / 2
    y_position = (page_height - render_height) / 2

    pdf.drawImage(ImageReader(buffer), x_position, y_position, render_width, render_height)
    pdf.showPage()
    pdf.save()
