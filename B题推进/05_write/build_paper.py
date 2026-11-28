from pathlib import Path
from xml.sax.saxutils import escape
import csv
import re

from PIL import Image as PILImage
from reportlab.graphics.shapes import Circle, Drawing, Line, Rect, String, Polygon, PolyLine
from reportlab.lib.colors import HexColor, white
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WIN_FONTS = Path("C:/Windows/Fonts")
TTF = ROOT / ".deps/matplotlib/mpl-data/fonts/ttf"
WIDTH = 488
INK = HexColor("#19272F")
SLATE = HexColor("#435360")
BLUE = HexColor("#106B76")
PALE = HexColor("#E9F3F2")
PAPER = HexColor("#F1F4F6")
RULE = HexColor("#C8D5DB")


for family, filename in (
    ("Georgia", "georgia.ttf"), ("Georgia Bold", "georgiab.ttf"),
    ("Georgia Italic", "georgiai.ttf"), ("Georgia Bold Italic", "georgiaz.ttf"),
    ("Arial", "arial.ttf"), ("Arial Bold", "arialbd.ttf"),
):
    pdfmetrics.registerFont(TTFont(family, str(WIN_FONTS / filename)))
pdfmetrics.registerFontFamily("Georgia", normal="Georgia", bold="Georgia Bold",
                              italic="Georgia Italic", boldItalic="Georgia Bold Italic")
pdfmetrics.registerFontFamily("Arial", normal="Arial", bold="Arial Bold", italic="Arial", boldItalic="Arial Bold")
pdfmetrics.registerFont(TTFont("Math", str(TTF / "DejaVuSans.ttf")))


def style(name, font, size, lead, after=0, **kwargs):
    return ParagraphStyle(name, fontName=font, fontSize=size, leading=lead, spaceAfter=after,
                          textColor=INK, **kwargs)


STYLES = {
    "top": style("top", "Arial Bold", 13, 17, 14, alignment=TA_CENTER),
    "hero": style("hero", "Georgia Bold", 27, 31, 12, alignment=TA_CENTER),
    "h1": style("h1", "Georgia Bold", 21, 25, 17),
    "h2": style("h2", "Arial Bold", 11.8, 15, 6, spaceBefore=6),
    "body": style("body", "Georgia", 10.25, 15, 9, allowWidows=0, allowOrphans=0),
    "caption": style("caption", "Arial", 9, 12.4, 10, spaceBefore=5),
    "equation": style("equation", "Math", 12, 17, 10, alignment=TA_CENTER),
    "cell": style("cell", "Arial", 9, 12),
    "th": ParagraphStyle("th", fontName="Arial Bold", fontSize=9, leading=12, textColor=white),
}


def markdown(value):
    value = escape(value)
    value = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", value)
    value = re.sub(r"\*([^*]+)\*", r"<i>\1</i>", value)
    value = re.sub(r"([−≤≥₀-₉ₐ-ₜᵢᵦⱼₕₖΣΔᵦᵢ²₊₁]+)", r'<font name="Math">\1</font>', value)
    return value


def paragraph(value, kind="body"):
    return Paragraph(markdown(value), STYLES[kind])


def table(rows, widths):
    converted = [[paragraph(value, "th" if index == 0 else "cell") for value in row]
                 for index, row in enumerate(rows)]
    result = Table(converted, colWidths=widths, hAlign="LEFT", repeatRows=1)
    result.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BLUE),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [white, PAPER]),
        ("LINEBELOW", (0, -1), (-1, -1), .5, RULE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
    ]))
    return result


def block(drawing, x, y, w, h, title, sub, fill=PALE):
    drawing.add(Rect(x, y, w, h, fillColor=fill, strokeColor=RULE, strokeWidth=.6, rx=3, ry=3))
    drawing.add(String(x+w/2, y+h-15, title, fontName="Arial Bold", fontSize=9.3, fillColor=INK,
                       textAnchor="middle"))
    drawing.add(String(x+w/2, y+8, sub, fontName="Arial", fontSize=8.1, fillColor=SLATE, textAnchor="middle"))


def arrow(drawing, x, y, x2, y2):
    drawing.add(Line(x, y, x2, y2, strokeColor=BLUE, strokeWidth=1))
    if x == x2:
        drawing.add(Polygon([x2-2.8, y2+5, x2, y2, x2+2.8, y2+5], fillColor=BLUE, strokeColor=None))
    elif y == y2:
        drawing.add(Polygon([x2-5, y2-2.8, x2, y2, x2-5, y2+2.8], fillColor=BLUE, strokeColor=None))


def flow():
    diagram = Drawing(WIDTH, 168)
    block(diagram, 0, 126, 151, 36, "Production plan", "Heat route and cast sequence", PAPER)
    block(diagram, 169, 126, 150, 36, "Event records", "Ready, pickup, drop and cast", PAPER)
    block(diagram, 337, 126, 151, 36, "Runway topology", "Five cranes on one track", PAPER)
    for x in [76, 244, 412]:
        arrow(diagram, x, 125, x, 111)
    block(diagram, 0, 72, WIDTH, 38, "Shared task and resource model",
          "Validate timing chains and casting boundaries before fitting rail trajectories")
    for x in [76, 244, 412]:
        arrow(diagram, x, 71, x, 57)
    block(diagram, 0, 18, 151, 38, "Deterministic scheduling", "Position and continuity check", PAPER)
    block(diagram, 169, 18, 150, 38, "Variable times and motion", "Gear profiles and stress replay", PAPER)
    block(diagram, 337, 18, 151, 38, "Disruption repair", "Preserve executed dispatch", PAPER)
    return diagram


def process():
    diagram = Drawing(WIDTH, 130)
    for x, width, label, sub in (
        (0, 105, "Converter", "A, B or C"),
        (128, 105, "Refining", "LF and/or RH"),
        (256, 105, "Casting", "CC1, CC2 or CC3"),
        (384, 104, "Empty return", "Slag, transfer car, repair"),
    ):
        block(diagram, x, 84, width, 36, label, sub)
    for x in [105, 233, 361]:
        arrow(diagram, x+4, 102, x+18, 102)
    diagram.add(Line(18, 59, WIDTH-18, 59, strokeColor=RULE, strokeWidth=1.8))
    diagram.add(String(18, 68, "West", fontName="Arial", fontSize=8.5, fillColor=SLATE))
    diagram.add(String(WIDTH-18, 68, "East", fontName="Arial", fontSize=8.5, fillColor=SLATE, textAnchor="end"))
    for i, (number, rating) in enumerate([(2, 150), (4, 450), (3, 450), (5, 450), (1, 150)]):
        block(diagram, 39+85*i, 10, 64, 34, f"Crane {number}", f"{rating} t", PAPER if rating == 150 else PALE)
        diagram.add(Line(71+85*i, 44, 71+85*i, 59, strokeColor=RULE, strokeWidth=.8))
    return diagram


def buffer_policy():
    path = ROOT/"02_analyse/dispatch_buffer_policy.csv"
    with path.open(encoding="utf-8", newline="") as stream:
        rows = [row for row in csv.DictReader(stream) if row["group"] == "held_out"]
    result = Drawing(WIDTH, 130)
    left, right = 43, 317
    bottom, top = 25, 105
    x = lambda delay: left+(right-left)*delay/20
    y = lambda count: bottom+(top-bottom)*count/256
    result.add(String(0, 118, "Paths out of 256", fontName="Arial Bold", fontSize=8.5, fillColor=SLATE))
    for count in [0, 64, 128, 192, 256]:
        result.add(Line(left, y(count), right, y(count), strokeColor=RULE, strokeWidth=.5))
        result.add(String(left-8, y(count)-2.5, str(count), fontName="Arial", fontSize=8,
                          fillColor=SLATE, textAnchor="end"))
    for row in rows:
        delay = int(row["buffer_min"])
        result.add(String(x(delay), 15, str(delay), fontName="Arial", fontSize=8, fillColor=SLATE,
                          textAnchor="middle"))
    result.add(String((left+right)/2, 1, "Planned hold at start of campaign (min)", fontName="Arial", fontSize=8.3,
                      fillColor=SLATE, textAnchor="middle"))
    for key, label, color, legend_y in (
        ("delivery_deadlines_met", "All delivery windows met", SLATE, 100),
        ("gap_free", "All casting handoffs continuous", BLUE, 61),
    ):
        points = [(x(int(row["buffer_min"])), y(int(row[key]))) for row in rows]
        result.add(PolyLine(points, strokeColor=color, strokeWidth=1.4))
        for i, (px, py) in enumerate(points):
            result.add(Circle(px, py, 2.3, fillColor=color, strokeColor=None))
            if i in [0, 3, 5]:
                result.add(String(px, py+7, rows[i][key], fontName="Arial Bold", fontSize=8, fillColor=color,
                                  textAnchor="middle"))
        result.add(Line(335, legend_y, 351, legend_y, strokeColor=color, strokeWidth=1.2))
        result.add(String(357, legend_y-2.5, label, fontName="Arial", fontSize=8.9, fillColor=color))
    return result


FIGURES = {
    "matched": (ROOT/"02_analyse/figures/matched_cast_starts.png", 210),
    "trajectory": (ROOT/"04_code/figures/rail_witness_20heats.png", 345),
    "motion": (ROOT/"02_analyse/figures/motion_and_variability.png", 180),
    "disrupt": (ROOT/"02_analyse/figures/disruption_strategies.png", 153),
    "sync": (ROOT/"02_analyse/figures/fixed_policy_synchronization.png", 168),
    "shock": (ROOT/"04_code/figures/rolling_recovery_shock8.png", 211),
}


def make_image(name):
    path, max_height = FIGURES[name]
    with PILImage.open(path) as source:
        w, h = source.size
    factor = min(WIDTH/w, max_height/h)
    result = Image(str(path), width=w*factor, height=h*factor, hAlign="CENTER")
    return result


def contents(titles):
    entries = [(t, i) for i, t in enumerate(titles, 1) if i not in (1, 2)]
    row_height = 21
    result = Drawing(WIDTH, row_height*len(entries)+6)
    for row, (title, page) in enumerate(entries):
        y = row_height*(len(entries)-row)-8
        title_width = pdfmetrics.stringWidth(title, "Arial", 10)
        result.add(String(0, y, title, fontName="Arial", fontSize=10, fillColor=INK))
        result.add(Line(title_width+10, y+1, WIDTH-31, y+1, strokeColor=SLATE,
                        strokeDashArray=[1, 3], strokeWidth=.6))
        result.add(String(WIDTH, y, str(page), fontName="Arial", fontSize=10, fillColor=INK, textAnchor="end"))
    return result


def create_pdf(destination):
    pages = [page.strip().split("\n\n") for page in (HERE/"paper.md").read_text(encoding="utf-8").split("\n===\n")]
    titles = [page[0].removeprefix("# ") for page in pages]
    story = []
    for index, page in enumerate(pages):
        if index:
            story.append(PageBreak())
        iterator = iter(page)
        for block_text in iterator:
            if block_text == "@contents":
                story += [contents(titles), Spacer(1, 16)]
            elif block_text.startswith("@equation "):
                story.append(paragraph(block_text[10:], "equation"))
            elif block_text.startswith("@"):
                key = block_text[1:]
                graphic = {"flow": flow, "process": process, "buffer": buffer_policy}.get(key)
                figure = graphic() if graphic else make_image(key)
                caption = next(iterator)
                story.append(KeepTogether([figure, paragraph(caption, "caption")]))
            elif block_text.startswith("|"):
                rows = [[value.strip() for value in row.strip("|").split("|")] for row in block_text.splitlines()]
                widths = [129, 359] if len(rows[0]) == 2 else [202, 143, 143]
                story += [table(rows, widths), Spacer(1, 10)]
            elif block_text.startswith("## "):
                if index == 0:
                    story += [Spacer(1, 19), paragraph(block_text[3:], "hero"), paragraph("Summary", "top")]
                else:
                    story.append(paragraph(block_text[3:], "h2"))
            elif block_text.startswith("# "):
                if index:
                    story.append(paragraph(block_text[2:], "h1"))
            else:
                story.append(paragraph(block_text))

    def furniture(canvas, page):
        canvas.setFillColor(SLATE)
        canvas.setFont("Arial Bold", 8)
        if page.page == 1:
            canvas.drawString(62, 761, "PROBLEM B")
            canvas.drawCentredString(306, 761, "2027 UESTC MATHEMATICAL MODELING COMPETITION")
            canvas.drawRightString(550, 761, "TEAM H095")
        else:
            canvas.drawString(62, 754, "2027 UESTC MATHEMATICAL MODELING COMPETITION")
            canvas.drawRightString(550, 754, "PROBLEM B / TEAM H095")
        canvas.setStrokeColor(RULE)
        canvas.line(62, 744, 550, 744)
        canvas.line(62, 46, 550, 46)
        canvas.setFont("Arial", 8)
        canvas.drawString(62, 31, "Steelmaking Ladle Scheduling")
        canvas.drawRightString(550, 31, str(page.page))

    document = SimpleDocTemplate(str(destination), pagesize=(612, 792), leftMargin=56, rightMargin=56,
                                 topMargin=60, bottomMargin=49,
                                 title="Scheduling Steelmaking Ladles on a Shared Rail", author="Team H095")
    document.build(story, onFirstPage=furniture, onLaterPages=furniture)
    return len(pages)


def main():
    from pypdf import PdfReader

    output = HERE / "Problem_B_H095.pdf"
    expected = create_pdf(output)
    pdf = PdfReader(output)
    if len(pdf.pages) != expected:
        print([page.extract_text().splitlines()[3:7] for page in pdf.pages])
        raise SystemExit(f"Expected {expected} pages, generated {len(pdf.pages)}")
    print(f"{len(pdf.pages)} pages: {output}")


if __name__ == "__main__":
    main()
