"""Build the PDF: a short summary of one analysis, or the full report for a patient's record."""

import base64
import io
from datetime import datetime
from pathlib import Path

import numpy as np
from fpdf import FPDF
from PIL import Image

from backend.database import PatientReport, User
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
EARLIER_NOTE = (
    "These are earlier results of this model, not confirmed diagnoses. A different result does not "
    "prove that a tumor has healed or that a new one has grown."
)
TEAL, INK, GREY, LINE = (11, 107, 124), (19, 42, 58), (77, 100, 116), (213, 224, 231)
NEON = (57, 255, 20)
BOX_PANEL = "Tumor box"
MARGIN, WIDTH = 16, 178  # millimetres on an A4 page
FONTS = Path(__file__).resolve().parents[1] / "fonts"
MAX_EARLIER = 8  # keeps the report short. The patient page lists all of them


def _open(encoded: str) -> Image.Image:
    return Image.open(io.BytesIO(base64.b64decode(encoded))).convert("RGBA")


class Document(FPDF):
    def __init__(self) -> None:
        super().__init__(format="A4")
        # Latin, Greek and Cyrillic, plus Hindi and Bengali for names.
        for name in ("NotoSans", "NotoSansDevanagari", "NotoSansBengali"):
            self.add_font(name, fname=FONTS / f"{name}-Regular.ttf")
            self.add_font(name, "B", FONTS / f"{name}-Bold.ttf")
        self.set_fallback_fonts(["NotoSansDevanagari", "NotoSansBengali"])
        self.set_text_shaping(True)  # joins letters correctly in Indian scripts
        self.set_margins(MARGIN, MARGIN)
        self.set_auto_page_break(True, 20)

    def write_in(self, size: float, colour: tuple, bold: bool = False) -> None:
        self.set_font("NotoSans", "B" if bold else "", size)
        self.set_text_color(*colour)

    def footer(self) -> None:
        self.set_y(-15)
        self.write_in(8.5, GREY)
        self.cell(0, 5, f"{DISCLAIMER}  Page {self.page_no()}", align="C")

    def line_of(self, text: str, height: float = 6) -> None:
        self.multi_cell(0, height, text, align="L", new_x="LMARGIN", new_y="NEXT")

    def title_line(self, text: str) -> None:
        self.write_in(11.5, INK, bold=True)
        self.line_of(text, 7)

    def pairs(self, pairs: list[tuple[str, str]]) -> None:
        """Names and values in two columns."""
        half = WIDTH / 2
        for start in range(0, len(pairs), 2):
            top, bottom = self.get_y(), 0.0
            for column, (name, value) in enumerate(pairs[start : start + 2]):
                self.set_xy(MARGIN + column * half, top)
                self.write_in(9.5, GREY)
                self.cell(33, 5.4, name)
                self.write_in(9.5, INK)
                self.multi_cell(half - 36, 5.4, value or "Not given", align="L", new_y="NEXT")
                bottom = max(bottom, self.get_y())
            self.set_xy(MARGIN, bottom)


def build_report(
    grey: np.ndarray,
    result: PipelineResult,
    warnings: list[str],
    user: User,
    time: datetime,
    model_version: str,
    report: PatientReport | None = None,
    earlier: list[PatientReport] | None = None,
    source: str = "",
) -> bytes:
    """With `report`, the PDF also names the patient and lists the earlier results."""
    pdf = Document()
    pdf.set_title("NeuroScanDX report" if report else "NeuroScanDX analysis summary")
    pdf.add_page()

    pdf.write_in(17, TEAL, bold=True)
    pdf.line_of("NeuroScanDX", 8)
    pdf.write_in(10.5, GREY)
    pdf.line_of(f"Patient report {report.id}" if report else "Summary for one brain MRI slice", 5.5)
    pdf.ln(1.5)
    pdf.set_fill_color(251, 231, 181)
    pdf.write_in(9.5, (74, 53, 0), bold=True)
    pdf.multi_cell(0, 7, f" {DISCLAIMER}", fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    if report:
        patient = report.patient
        pdf.title_line("Patient")
        pdf.pairs(
            [
                ("Name", patient.name),
                ("Patient number", patient.number),
                ("Age at the scan", "" if report.age is None else f"{report.age} years"),
                ("Sex", patient.sex.capitalize()),
                ("Weight", f"{report.weight_kg:g} kg" if report.weight_kg else ""),
                ("Recommended by", report.referred_by),
                ("Scan date", f"{report.exam_date:%d %b %Y}"),
                ("Area scanned", report.body_part),
            ]
        )
        pdf.write_in(9.5, GREY)
        pdf.cell(33, 5.4, "Conditions")
        pdf.write_in(9.5, INK)
        pdf.line_of(report.conditions or "Not given", 5.4)
        pdf.ln(3)

    _draw_pictures(pdf, grey, result)

    pdf.write_in(18, INK, bold=True)
    pdf.line_of(CLASS_TITLES[result.label], 8.5)
    pdf.write_in(10.5, GREY)
    pdf.line_of(f"The model's best match, with {format_probability(result.confidence)} confidence")
    pdf.set_text_color(150, 70, 0)
    for warning in warnings:
        pdf.line_of(warning)
    pdf.ln(2.5)
    _draw_scores(pdf, result.probabilities)

    if earlier:
        pdf.title_line("Earlier results for this patient")
        for old in earlier[:MAX_EARLIER]:
            area = f", outlined area {old.tumor_share:.1%} of the image" if old.tumor_share else ""
            pdf.write_in(9.5, INK)
            pdf.line_of(
                f"{old.exam_date:%d %b %Y}: {CLASS_TITLES[old.label]}, "
                f"{format_probability(old.confidence)} confidence{area} (report {old.id})",
                5.4,
            )
        pdf.write_in(9, GREY)
        if len(earlier) > MAX_EARLIER:
            pdf.line_of(
                f"{len(earlier) - MAX_EARLIER} older results are in the patient's record.", 5
            )
        pdf.line_of(EARLIER_NOTE, 4.8)
        pdf.ln(2.5)

    pdf.title_line("Analysis")
    area = "None" if result.mask is None else f"{result.mask.mean():.1%} of the image"
    pdf.pairs(
        [
            ("Analyzed by", f"{user.name} ({user.role})"),
            ("Clinic or college", user.clinic.name if user.clinic else user.institution),
            ("Date and time", f"{time:%d %b %Y, %H:%M} (UTC{time:%z})"),
            ("Outlined area", area),
            ("Model version", model_version),
        ]
    )
    if source:
        pdf.write_in(9.5, GREY)
        pdf.cell(33, 5.4, "MRI machine")
        pdf.write_in(9.5, INK)
        pdf.line_of(source, 5.4)
    pdf.ln(2.5)
    pdf.write_in(8.5, GREY)
    pdf.line_of(LIMITS, 4.6)
    return bytes(pdf.output())


def _draw_pictures(pdf: Document, grey: np.ndarray, result: PipelineResult) -> None:
    """Pictures of equal size, with their names below."""
    scan = _open(render_scan(grey))
    panels = [("Scan", scan)]
    boxes = find_boxes(result.mask)
    if boxes:
        outline = Image.alpha_composite(scan, _open(render_mask(result.mask)))
        panels.append(("Tumor outline", outline))
    panels.append(("Heatmap", Image.alpha_composite(scan, _open(render_heatmap(result.heatmap)))))
    if boxes:
        panels.append((BOX_PANEL, scan))
    gap = 4
    side = (WIDTH - gap * 3) / 4 if boxes else 50
    top = pdf.get_y()
    for index, (name, image) in enumerate(panels):
        left = MARGIN + index * (side + gap)
        pdf.set_fill_color(0, 0, 0)
        pdf.rect(left, top, side, side, style="F")
        pdf.image(image.convert("RGB"), left, top, side, side, keep_aspect_ratio=True)
        if name == BOX_PANEL:
            _draw_boxes(pdf, boxes, grey.shape, CLASS_TITLES[result.label], (left, top, side))
        pdf.set_xy(left, top + side + 0.5)
        pdf.write_in(8.5, GREY)
        pdf.cell(side, 5, name, align="C")
    pdf.set_xy(MARGIN, top + side + 8)


def _draw_boxes(
    pdf: Document, boxes: list[Box], shape: tuple, title: str, frame: tuple[float, float, float]
) -> None:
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
    pdf.write_in(6.5, (6, 33, 10), bold=True)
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


def _draw_scores(pdf: Document, probabilities: dict[str, float]) -> None:
    pdf.title_line("All four options")
    for name, probability in sorted(probabilities.items(), key=lambda item: -item[1]):
        pdf.write_in(9.5, INK)
        pdf.cell(48, 5.4, CLASS_TITLES[name])
        x, y = pdf.get_x(), pdf.get_y() + 1.6
        pdf.set_fill_color(*LINE)
        pdf.rect(x, y, 100, 2.4, style="F")
        pdf.set_fill_color(*TEAL)
        if probability > 0.001:
            pdf.rect(x, y, 100 * probability, 2.4, style="F")
        pdf.set_x(x + 104)
        pdf.cell(20, 5.4, format_probability(probability), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2.5)
