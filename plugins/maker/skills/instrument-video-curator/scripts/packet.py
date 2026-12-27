"""Optional ReportLab supplement. Use only a generated single-instrument packet JSON."""
import argparse
from html import escape
from pathlib import Path

from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Table, Paragraph, Spacer

from feed import canonical, read, required


def supplement(data):
    styles = getSampleStyleSheet()
    def paragraph(value, style="BodyText"):
        return Paragraph(escape(value), styles[style])

    flow = [paragraph("Watch makers | " + required(data, "name"), "Heading1"),
            paragraph("Scan or click to open the original. Check each method against your written plan."),
            Spacer(1, 12)]
    for row in data["clips"]:
        _, _, url = canonical(row["url"])
        if row["status"] not in ("listing", "watched"):
            raise ValueError("Unreleased clip")
        note = ("Listing only. Video content unreviewed." if row["status"] == "listing"
                else required(row, "segment") + " - " + required(row, "notes"))
        qr = QrCodeWidget(url, barWidth=88, barHeight=88)
        image = Drawing(88, 88)
        image.add(qr)
        lines = [paragraph(row["step"] + " / " + row["title"], "Heading3"),
                 paragraph(row["creator"] + " - " + row["checked"]),
                 paragraph(row["question"]), paragraph(note),
                 Paragraph(f'<link href="{escape(url)}"><u>{escape(url)}</u></link>', styles["BodyText"])]
        flow.append(Table([[image, lines]], colWidths=[100, 325], style=[
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LINEABOVE", (0, 0), (-1, -1), 0.5, "#777777"),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10)]))
    if not data["clips"]:
        flow.append(paragraph("No released links. Search for " + data["term"]))
    return flow


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("packet", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    if args.output.exists():
        p.error("Choose a new output file")
    SimpleDocTemplate(str(args.output)).build(supplement(read(args.packet)))
