"""Build the one-page PDF summary of an analysis."""

import base64
import io
from datetime import datetime

import numpy as np
from fpdf import FPDF
from PIL import Image

from backend.database import User
from backend.schemas.prediction import CLASS_TITLES, DISCLAIMER, format_probability
from backend.services.boxes import Box, find_boxes
from backend.services.inference import PipelineResult
from backend.services.rendering import render_heatmap, render_mask, render_scan

LIMITS = (
    "How far to trust this: in our final test on 1,000 images from one dataset, the system called "
    '16 of 860 tumors "no tumor". It may fail on scans from other sources. The heatmap shows what '
    "influenced the answer. It does not mark the tumor. The outline and box are the model's "
    "estimate and can be in the wrong place, even when the tumor type is right."
)
TEAL, INK, GREY, LINE = (11, 107, 124), (19, 42, 58), (77, 100, 116), (213, 224, 231)
NEON = (57, 255, 20)
BOX_PANEL = "Tumor box"
MARGIN, WIDTH = 16, 178  # millimetres on an A4 page


def _open(encoded: str) -> Image.Image:
    return Image.open(io.BytesIO(base64.b64decode(encoded))).convert("RGBA")


def _plain(text: str) -> str:
    """The PDF's built-in font only covers Western letters. Others become a question mark."""
    return text.encode("latin-1", "replace").decode("latin-1")


class Report(FPDF):
    def footer(self) -> None:
        self.set_y(-16)
        self.set_font("Helvetica", size=9)
        self.set_text_color(*GREY)
        self.cell(0, 5, DISCLAIMER, align="C")

    def title_line(self, text: str) -> None:
        self.set_font("Helvetica", "B", 12)
        self.set_text_color(*INK)
        self.cell(0, 8, text, new_x="LMARGIN", new_y="NEXT")

    def pair(self, name: str, value: str) -> None:
        self.set_font("Helvetica", size=10)
        self.set_text_color(*GREY)
        self.cell(48, 6, name)
        self.set_text_color(*INK)
        self.multi_cell(0, 6, _plain(value), new_x="LMARGIN", new_y="NEXT")


def _draw_boxes(pdf: Report, boxes: list[Box], shape: tuple, title: str, frame: tuple) -> None:
    """Draw neon boxes on a picture that fills the given frame (left, top, side) in millimetres."""
    left, top, side = frame
    height, width = shape
    scale = side / max(height, width)
    left += (side - width * scale) / 2
    top += (side - height * scale) / 2
    pdf.set_draw_color(*NEON)
    pdf.set_line_width(0.6)
    for box in boxes:
        pdf.rect(left + box.x * scale, top + box.y * scale, box.width * scale, box.height * scale)
    pdf.set_font("Helvetica", "B", 7)
    pdf.set_text_color(6, 33, 10)
    pdf.set_fill_color(*NEON)
    tag_width, tag_height = pdf.get_string_width(title) + 2, 3.6
    # Above the largest box, or below it when there is no room above.
    first = boxes[0]
    y = top + first.y * scale - tag_height
    if y < frame[1]:
        y = min(top + (first.y + first.height) * scale, frame[1] + side - tag_height)
    x = min(left + first.x * scale, frame[0] + side - tag_width)
    pdf.rect(x, y, tag_width, tag_height, style="F")
    pdf.text(x + 1, y + 2.7, title)


def build_report(
    grey: np.ndarray,
    result: PipelineResult,
    warnings: list[str],
    user: User,
    time: datetime,
    model_version: str,
) -> bytes:
    pdf = Report(format="A4")
    pdf.set_margins(MARGIN, MARGIN)
    pdf.set_auto_page_break(True, 20)
    pdf.set_title("NeuroScanDX analysis summary")
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(*TEAL)
    pdf.cell(0, 9, "NeuroScanDX", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=11)
    pdf.set_text_color(*GREY)
    pdf.cell(0, 6, "Analysis summary for one brain MRI slice", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    pdf.set_fill_color(251, 231, 181)
    pdf.set_text_color(74, 53, 0)
    pdf.set_font("Helvetica", "B", 10)
    pdf.multi_cell(0, 8, f" {DISCLAIMER}", fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(5)

    # Pictures of equal size, with their names below.
    scan = _open(render_scan(grey))
    panels = [("Scan", scan)]
    if result.mask is not None and result.mask.any():
        outline = Image.alpha_composite(scan, _open(render_mask(result.mask)))
        panels.append(("Tumor outline", outline))
    panels.append(("Heatmap", Image.alpha_composite(scan, _open(render_heatmap(result.heatmap)))))
    boxes = find_boxes(result.mask)
    if boxes:
        panels.append((BOX_PANEL, scan))
    gap = 4
    side = (WIDTH - gap * (len(panels) - 1)) / max(3, len(panels))
    top = pdf.get_y()
    for index, (name, image) in enumerate(panels):
        left = MARGIN + index * (side + gap)
        pdf.set_fill_color(0, 0, 0)
        pdf.rect(left, top, side, side, style="F")
        pdf.image(image.convert("RGB"), left, top, side, side, keep_aspect_ratio=True)
        if name == BOX_PANEL:
            _draw_boxes(pdf, boxes, grey.shape, CLASS_TITLES[result.label], (left, top, side))
        pdf.set_xy(left, top + side + 1)
        pdf.set_font("Helvetica", size=9)
        pdf.set_text_color(*GREY)
        pdf.cell(side, 5, name, align="C")
    pdf.set_xy(MARGIN, top + side + 11)

    pdf.set_font("Helvetica", "B", 20)
    pdf.set_text_color(*INK)
    pdf.cell(0, 9, CLASS_TITLES[result.label], new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=11)
    pdf.set_text_color(*GREY)
    text = f"The model's best match, with {format_probability(result.confidence)} confidence"
    pdf.cell(0, 6, text, new_x="LMARGIN", new_y="NEXT")
    for warning in warnings:
        pdf.set_text_color(150, 70, 0)
        pdf.cell(0, 6, warning, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    pdf.title_line("All four options")
    ranked = sorted(result.probabilities.items(), key=lambda item: -item[1])
    for name, probability in ranked:
        pdf.set_font("Helvetica", size=10)
        pdf.set_text_color(*INK)
        pdf.cell(48, 6, CLASS_TITLES[name])
        x, y = pdf.get_x(), pdf.get_y() + 2
        pdf.set_fill_color(*LINE)
        pdf.rect(x, y, 100, 2.5, style="F")
        pdf.set_fill_color(*TEAL)
        if probability > 0.001:
            pdf.rect(x, y, 100 * probability, 2.5, style="F")
        pdf.set_x(x + 104)
        pdf.cell(20, 6, format_probability(probability), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    pdf.title_line("Details")
    if result.mask is not None:
        pdf.pair("Outlined area", f"{result.mask.mean():.1%} of the image")
    pdf.pair("Analyzed by", f"{user.name} ({user.role})")
    pdf.pair("Clinic or college", user.clinic.name if user.clinic else user.institution)
    pdf.pair("Date and time", f"{time:%d %b %Y, %H:%M} (UTC{time:%z})")
    pdf.pair("Model version", model_version)
    pdf.ln(4)
    pdf.set_font("Helvetica", size=9.5)
    pdf.set_text_color(*GREY)
    pdf.multi_cell(0, 5, LIMITS)
    return bytes(pdf.output())
