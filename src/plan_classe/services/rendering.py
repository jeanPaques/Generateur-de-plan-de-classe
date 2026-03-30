from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from ..exporters import OptionalDependencyError
from ..models import RoomLayout, SeatCoordinate, SeatingPlan

if TYPE_CHECKING:
    import tkinter as tk


PALETTE = {
    "background": "#ffffff",
    "panel": "#FFFDF9",
    "ink": "#22303C",
    "muted": "#6C7882",
    "accent": "#2C6E91",
    "success": "#3C7A57",
    "danger": "#BC4749",
    "desk": "#D98841",
    "desk_border": "#9C5E2B",
    "front_strip": "#E8E1D5",
    "front_border": "#CDBEA9",
    "left_column": "#D9EAF4",
    "center_column": "#DDEFD3",
    "right_column": "#F7D9D9",
    "empty": "#FFFFFF",
}


@dataclass(frozen=True)
class Rect:
    left: int
    top: int
    right: int
    bottom: int

    @property
    def width(self) -> int:
        return self.right - self.left

    @property
    def height(self) -> int:
        return self.bottom - self.top

    @property
    def center(self) -> tuple[int, int]:
        return ((self.left + self.right) // 2, (self.top + self.bottom) // 2)


@dataclass(frozen=True)
class LayoutGeometry:
    width: int
    height: int
    seat_rects: dict[SeatCoordinate, Rect]
    bench_rects: dict[tuple[int, str], Rect]
    column_rects: dict[str, Rect]
    front_band: Rect
    teacher_desk: Rect
    row_centers: dict[int, int]


def build_geometry(room: RoomLayout) -> LayoutGeometry:
    seat_width = 122
    seat_height = 72
    inner_gap = 12
    aisle_gap = 48
    row_gap = 38
    left_margin = 120
    top_margin = 194
    right_margin = 100
    bottom_margin = 90

    seat_rects: dict[SeatCoordinate, Rect] = {}
    bench_rects: dict[tuple[int, str], Rect] = {}
    column_rects: dict[str, Rect] = {}
    row_centers: dict[int, int] = {}

    current_x = left_margin
    for column in room.columns:
        bench_width = (column.seat_count * seat_width) + ((column.seat_count - 1) * inner_gap)
        column_rects[column.id] = Rect(current_x, top_margin - 70, current_x + bench_width, top_margin - 16)
        for row_index, row in enumerate(room.rows):
            bench_top = top_margin + row_index * (seat_height + row_gap)
            bench_bottom = bench_top + seat_height
            bench_rects[(row, column.id)] = Rect(current_x, bench_top, current_x + bench_width, bench_bottom)
            row_centers[row] = bench_top + (seat_height // 2)
            for seat_index in range(1, column.seat_count + 1):
                seat_left = current_x + (seat_index - 1) * (seat_width + inner_gap)
                seat_rects[SeatCoordinate(row=row, column=column.id, seat_index=seat_index)] = Rect(
                    seat_left,
                    bench_top,
                    seat_left + seat_width,
                    bench_bottom,
                )
        current_x += bench_width + aisle_gap

    teacher_column = room.columns[0]
    width = current_x - aisle_gap + right_margin
    height = top_margin + (len(room.rows) * seat_height) + ((len(room.rows) - 1) * row_gap) + bottom_margin
    front_band = Rect(left_margin - 36, 30, width - right_margin + 24, 148)
    teacher_width = 228
    teacher_left = column_rects[teacher_column.id].left - 6
    teacher_desk = Rect(teacher_left, 72, teacher_left + teacher_width, 128)
    return LayoutGeometry(
        width=width,
        height=height,
        seat_rects=seat_rects,
        bench_rects=bench_rects,
        column_rects=column_rects,
        front_band=front_band,
        teacher_desk=teacher_desk,
        row_centers=row_centers,
    )


def _column_fill(column_id: str) -> str:
    return {
        "left": PALETTE["left_column"],
        "center": PALETTE["center_column"],
        "right": PALETTE["right_column"],
    }.get(column_id, PALETTE["panel"])


def _seat_code(seat: SeatCoordinate) -> str:
    column_code = {"left": "G", "center": "C", "right": "D"}.get(seat.column, seat.column[:1].upper())
    return f"R{seat.row}-{column_code}{seat.seat_index}"


def draw_plan_on_canvas(
    canvas: "tk.Canvas",
    plan: SeatingPlan,
    highlighted_seats: set[SeatCoordinate] | None = None,
    selected_seat: SeatCoordinate | None = None,
) -> dict[SeatCoordinate, Rect]:
    geometry = build_geometry(plan.room)
    highlighted_seats = highlighted_seats or set()

    canvas.delete("all")
    canvas.configure(
        width=geometry.width,
        height=geometry.height,
        background=PALETTE["background"],
        highlightthickness=0,
    )

    canvas.create_rectangle(
        geometry.front_band.left,
        geometry.front_band.top,
        geometry.front_band.right,
        geometry.front_band.bottom,
        fill=PALETTE["front_strip"],
        outline=PALETTE["front_border"],
        width=2,
    )
    canvas.create_text(
        geometry.front_band.left + 24,
        geometry.front_band.top + 22,
        anchor="w",
        text="Zone professeur",
        fill=PALETTE["ink"],
        font=("Segoe UI", 15, "bold"),
    )
    canvas.create_text(
        geometry.front_band.right - 24,
        geometry.front_band.top + 24,
        anchor="e",
        text="Avant de la classe",
        fill=PALETTE["muted"],
        font=("Segoe UI", 10),
    )

    canvas.create_rectangle(
        geometry.teacher_desk.left,
        geometry.teacher_desk.top,
        geometry.teacher_desk.right,
        geometry.teacher_desk.bottom,
        fill=PALETTE["desk"],
        outline=PALETTE["desk_border"],
        width=2,
    )
    canvas.create_text(
        *geometry.teacher_desk.center,
        text="BUREAU PROF",
        fill="white",
        font=("Segoe UI", 14, "bold"),
    )

    for row, center_y in geometry.row_centers.items():
        canvas.create_text(
            58,
            center_y,
            text=f"R{row}",
            fill=PALETTE["ink"],
            font=("Segoe UI", 11, "bold"),
        )

    for column in plan.room.columns:
        rect = geometry.column_rects[column.id]
        canvas.create_text(
            rect.center[0],
            rect.top + 10,
            text=column.label,
            fill=PALETTE["ink"],
            font=("Segoe UI", 12, "bold"),
        )

    for (row, column_id), bench_rect in geometry.bench_rects.items():
        canvas.create_rectangle(
            bench_rect.left - 8,
            bench_rect.top - 8,
            bench_rect.right + 8,
            bench_rect.bottom + 8,
            fill="",
            outline="#D5CCC0",
            width=1,
        )

    for definition in plan.room.seat_definitions:
        seat = definition.coordinate
        rect = geometry.seat_rects[seat]
        student = plan.seat_assignments.get(seat)
        seat_fill = _column_fill(seat.column) if student else PALETTE["empty"]
        outline = PALETTE["accent"]
        outline_width = 2
        if seat in highlighted_seats:
            outline = PALETTE["danger"]
            outline_width = 3
        elif seat == selected_seat:
            outline = PALETTE["success"]
            outline_width = 3

        canvas.create_rectangle(
            rect.left,
            rect.top,
            rect.right,
            rect.bottom,
            fill=seat_fill,
            outline=outline,
            width=outline_width,
        )
        canvas.create_text(
            rect.left + 8,
            rect.top + 8,
            anchor="nw",
            text=_seat_code(seat),
            fill=PALETTE["muted"],
            font=("Segoe UI", 8),
        )
        canvas.create_text(
            rect.center[0],
            rect.center[1] + 6,
            text=student or "Vide",
            width=rect.width - 12,
            fill=PALETTE["ink"],
            font=("Segoe UI", 11, "bold" if student else "normal"),
        )

    return geometry.seat_rects


def _load_font(size: int, bold: bool = False):
    from PIL import ImageFont

    font_candidates: list[str] = [
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",
    ]
    for candidate in font_candidates:
        if Path(candidate).exists() or "/" not in candidate:
            try:
                return ImageFont.truetype(candidate, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def create_plan_image(plan: SeatingPlan, scale: int = 2):
    try:
        from PIL import Image, ImageDraw
    except ImportError as exc:
        raise OptionalDependencyError(
            "Pillow est requis pour exporter une image ou un PDF."
        ) from exc

    geometry = build_geometry(plan.room)
    image = Image.new("RGB", (geometry.width * scale, geometry.height * scale), PALETTE["background"])
    draw = ImageDraw.Draw(image)

    title_font = _load_font(24 * scale, bold=True)
    subtitle_font = _load_font(12 * scale)
    label_font = _load_font(12 * scale, bold=True)
    seat_font = _load_font(10 * scale)
    name_font = _load_font(12 * scale, bold=True)

    def scaled(rect: Rect) -> Rect:
        return Rect(
            rect.left * scale,
            rect.top * scale,
            rect.right * scale,
            rect.bottom * scale,
        )

    front_band = scaled(geometry.front_band)
    draw.rounded_rectangle(
        (front_band.left, front_band.top, front_band.right, front_band.bottom),
        radius=18 * scale,
        fill=PALETTE["front_strip"],
        outline=PALETTE["front_border"],
        width=2 * scale,
    )
    draw.text((front_band.left + 22 * scale, front_band.top + 18 * scale), "Zone professeur", fill=PALETTE["ink"], font=title_font)
    draw.text((front_band.right - 210 * scale, front_band.top + 22 * scale), "Avant de la classe", fill=PALETTE["muted"], font=subtitle_font)

    desk = scaled(geometry.teacher_desk)
    draw.rounded_rectangle(
        (desk.left, desk.top, desk.right, desk.bottom),
        radius=14 * scale,
        fill=PALETTE["desk"],
        outline=PALETTE["desk_border"],
        width=2 * scale,
    )
    draw.text((desk.left + 36 * scale, desk.top + 18 * scale), "BUREAU PROF", fill="white", font=label_font)

    for row, center_y in geometry.row_centers.items():
        draw.text((22 * scale, (center_y - 8) * scale), f"R{row}", fill=PALETTE["ink"], font=label_font)

    for column in plan.room.columns:
        rect = scaled(geometry.column_rects[column.id])
        label_text = column.label
        bbox = draw.textbbox((0, 0), label_text, font=label_font)
        draw.text(
            (rect.left + ((rect.width - (bbox[2] - bbox[0])) // 2), rect.top + 2 * scale),
            label_text,
            fill=PALETTE["ink"],
            font=label_font,
        )

    for definition in plan.room.seat_definitions:
        seat = definition.coordinate
        rect = scaled(geometry.seat_rects[seat])
        student = plan.seat_assignments.get(seat)
        fill = _column_fill(seat.column) if student else PALETTE["empty"]
        draw.rounded_rectangle(
            (rect.left, rect.top, rect.right, rect.bottom),
            radius=12 * scale,
            fill=fill,
            outline=PALETTE["accent"],
            width=2 * scale,
        )
        draw.text(
            (rect.left + 8 * scale, rect.top + 8 * scale),
            _seat_code(seat),
            fill=PALETTE["muted"],
            font=seat_font,
        )
        name_text = student or "Vide"
        text_bbox = draw.multiline_textbbox((0, 0), name_text, font=name_font, spacing=4 * scale, align="center")
        text_x = rect.left + ((rect.width - (text_bbox[2] - text_bbox[0])) // 2)
        text_y = rect.top + ((rect.height - (text_bbox[3] - text_bbox[1])) // 2) + 10 * scale
        draw.multiline_text((text_x, text_y), name_text, fill=PALETTE["ink"], font=name_font, align="center", spacing=4 * scale)

    return image
