
import io
import logging
from html import unescape
from html.parser import HTMLParser

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    PageBreak,
    HRFlowable,
)

logger = logging.getLogger("ats_resume_scorer")


class HTMLToTextParser(HTMLParser):
    """Convert basic HTML into readable text for PDF generation."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()

        if tag in ("script", "style", "head"):
            self.skip_depth += 1
            return

        if self.skip_depth:
            return

        if tag in ("p", "div", "section", "article", "header", "footer",
                   "ul", "ol", "table", "tr", "h1", "h2", "h3",
                   "h4", "h5", "h6", "br"):
            self.parts.append("\n")

        if tag == "li":
            self.parts.append("\n• ")

    def handle_endtag(self, tag):
        tag = tag.lower()

        if tag in ("script", "style", "head") and self.skip_depth:
            self.skip_depth -= 1
            return

        if self.skip_depth:
            return

        if tag in ("p", "div", "section", "article", "tr",
                   "h1", "h2", "h3", "h4", "h5", "h6", "li"):
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip_depth:
            self.parts.append(data)

    def get_text(self):
        text = unescape("".join(self.parts))
        lines = [line.strip() for line in text.splitlines()]
        return "\n".join(line for line in lines if line)


def _safe_paragraph_text(text):
    """Escape text so special characters don't break ReportLab paragraphs."""
    text = (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
    return text or " "


def _make_styles():
    styles = getSampleStyleSheet()

    styles.add(
        ParagraphStyle(
            name="ReportTitleCustom",
            parent=styles["Title"],
            fontName="Helvetica-Bold",
            fontSize=18,
            leading=23,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#17365D"),
            spaceAfter=12,
        )
    )

    styles.add(
        ParagraphStyle(
            name="SectionHeadingCustom",
            parent=styles["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=17,
            textColor=colors.HexColor("#17365D"),
            spaceBefore=12,
            spaceAfter=6,
            keepWithNext=True,
        )
    )

    styles.add(
        ParagraphStyle(
            name="BodyCustom",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=9,
            leading=13,
            alignment=TA_LEFT,
            spaceAfter=5,
            wordWrap="LTR",
        )
    )

    return styles


def generate_combined_pdf(html_docs: dict[str, str]) -> bytes:
    """
    Generate a combined PDF from a dictionary of HTML documents.

    Each dictionary entry becomes a section in the PDF. This implementation
    uses ReportLab and does not require WeasyPrint, GTK, or Pango.
    """
    if not html_docs:
        raise ValueError("No HTML documents were provided for PDF generation.")

    output = io.BytesIO()
    styles = _make_styles()
    story = []

    try:
        for index, (name, html_str) in enumerate(html_docs.items()):
            if index > 0:
                story.append(PageBreak())

            parser = HTMLToTextParser()
            parser.feed(html_str or "")
            parser.close()
            plain_text = parser.get_text()

            title = _safe_paragraph_text(str(name).replace("_", " ").title())
            story.append(Paragraph(title, styles["ReportTitleCustom"]))
            story.append(
                HRFlowable(
                    width="100%",
                    thickness=1,
                    color=colors.HexColor("#D6DFEA"),
                    spaceAfter=10,
                )
            )

            if not plain_text:
                story.append(
                    Paragraph("No report content available.", styles["BodyCustom"])
                )
                continue

            for line in plain_text.splitlines():
                safe_line = _safe_paragraph_text(line)

                # Keep section headings visually distinct.
                if len(line) < 75 and (
                    line.isupper()
                    or line.lower().startswith(
                        ("summary", "skills", "experience", "education",
                         "projects", "recommendations", "ats score",
                         "missing skills", "strengths", "weaknesses")
                    )
                ):
                    story.append(
                        Paragraph(safe_line, styles["SectionHeadingCustom"])
                    )
                else:
                    story.append(Paragraph(safe_line, styles["BodyCustom"]))

        document = SimpleDocTemplate(
            output,
            pagesize=A4,
            rightMargin=18 * mm,
            leftMargin=18 * mm,
            topMargin=18 * mm,
            bottomMargin=18 * mm,
            title="ATS Resume Analysis Report",
            author="ATS Resume Scorer",
        )

        document.build(story)
        result = output.getvalue()

        if not result.startswith(b"%PDF"):
            raise RuntimeError("PDF generation returned invalid PDF data.")

        logger.info("Combined PDF generated successfully (%s bytes)", len(result))
        return result

    except Exception:
        logger.exception("Failed to generate combined PDF")
        raise

    finally:
        output.close()
