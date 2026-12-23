"""Draws an invoice on A4. Ours has the Afrivexis head; a merchant's has the merchant's own name. It gets the answer of `invoices.view` or `sales.view`, so the PDF and the page always say the same."""
from __future__ import annotations

from datetime import UTC, datetime, time
from pathlib import Path
from typing import Any

from fpdf import FPDF
from fpdf.enums import XPos, YPos

ASSETS = Path(__file__).parent / "assets"
NAVY, INK, SOFT, LINE, MIST, GOLD = (6, 34, 90), (20, 33, 58), (84, 98, 124), (214, 222, 235), (243, 245, 249), (224, 161, 27)
STAMPS = {"Draft": (154, 91, 0), "Paid": (22, 120, 72), "Cancelled": (168, 31, 45)}
LEFT, RIGHT, WIDE = 18, 192, 174


class Paper(FPDF):
    foot = ""
    brand: dict[str, Any] = {}  # noqa: RUF012 - set for each paper before it is drawn

    def header(self) -> None:
        self.set_fill_color(*NAVY)
        if self.page_no() == 1 and not self.brand.get("ours"):  # no Afrivexis mark, so nobody thinks that we ask for the money
            self.set_font("head", size=19)
            lines = self.multi_cell(WIDE, 9, self.brand["name"], dry_run=True, output="LINES")[:2]
            h = 16 + 9 * len(lines)
            self.rect(0, 0, 210, h, "F")
            self.set_fill_color(*GOLD)
            self.rect(0, h, 210, 1.2, "F")
            self.set_text_color(255, 255, 255)
            for i, t in enumerate(lines):
                self.text(LEFT, 15 + 9 * i, t)
            self.set_y(h + 13)
        elif self.page_no() == 1:
            self.rect(0, 0, 210, 34, "F")
            self.image(ASSETS / "mark.png", 17, 8, 18, alt_text="Afrivexis")
            self.set_text_color(255, 255, 255)
            self.set_font("head", size=19)
            self.text(39, 18, "Afrivexis")
            self.set_font("body", size=9.5)
            self.text(39, 24.5, "Connecting Africa to Opportunity")
            self.image(ASSETS / "band.png", 0, 34, 280, 3.5, alt_text="")  # wider than the page, so the weave keeps its shape
            self.set_y(48)
        else:
            self.rect(0, 0, 210, 8, "F")
            self.set_y(18)

    def footer(self) -> None:
        self.set_y(-18)
        self.set_draw_color(*LINE)
        self.line(LEFT, self.get_y(), RIGHT, self.get_y())
        self.set_y(-15)
        self.set_font("body", size=8)
        self.set_text_color(*SOFT)
        self.cell(WIDE - 30, 5, self.foot)
        self.cell(30, 5, f"Page {self.page_no()} of {{nb}}", align="R")

    def words(self, x: float, w: float, text: str, size: float = 9.5, font: str = "body", bold: bool = False, colour: tuple[int, int, int] = INK, h: float = 5, align: str = "L") -> None:
        self.set_x(x)
        self.set_font(font, "B" if bold else "", size)
        self.set_text_color(*colour)
        self.multi_cell(w, h, text, align=align, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    def room(self, h: float) -> None:
        if self.get_y() + h > self.page_break_trigger:
            self.add_page()


def pairs(p: Paper, x: float, w: float, rows: list[list[str]], label: float = 32) -> None:
    for k, v in rows:
        p.room(6)
        y = p.get_y()
        p.words(x, label, k, colour=SOFT)
        p.set_y(y)
        p.words(x + label, w - label, v, bold=True)


def draw(v: dict[str, Any]) -> bytes:
    p = Paper(format="A4")
    p.brand = v["brand"]
    p.add_font("head", fname=ASSETS / "Lexend-SemiBold.ttf")
    p.add_font("body", fname=ASSETS / "NotoSans-Regular.ttf")
    p.add_font("body", "B", ASSETS / "NotoSans-Bold.ttf")
    p.set_margins(LEFT, 18, 210 - RIGHT)
    p.set_auto_page_break(True, 24)
    p.set_title(f"{v['title']} {v['number'] or 'draft'}")
    p.set_author(v["seller"]["name"])
    p.set_lang("en-ZA")
    if v["issued_on"]:
        p.set_creation_date(datetime.combine(v["issued_on"], time(12), UTC))
    p.foot = f"{v['seller']['name']} · {v['title']} {v['number'] or 'draft'}" + (f" · {v['foot']}" if v.get("foot") else "")
    p.add_page()

    top = p.get_y()
    p.words(LEFT, 90, v["title"], 24, "head", colour=NAVY, h=11)
    if v["stamp"]:
        colour = STAMPS[v["stamp"]]
        p.set_draw_color(*colour)
        p.set_line_width(0.6)
        y = p.get_y() + 2
        p.set_font("body", "B", 11)
        p.rect(LEFT, y, p.get_string_width(v["stamp"]) + 9, 8, round_corners=True, corner_radius=1.6)
        p.set_y(y + 1.5)
        p.words(LEFT + 3.5, 80, v["stamp"], 11, bold=True, colour=colour)
        p.set_line_width(0.2)
    left = p.get_y()
    p.set_y(top)
    pairs(p, 110, 82, v["facts"])
    p.set_y(max(left, p.get_y()) + 8)

    top, low = p.get_y(), 0.0
    for x, label, who in ((LEFT, "From", v["seller"]), (110, "To", v["buyer"])):
        p.set_y(top)
        p.words(x, 80, label, colour=SOFT)
        p.words(x, 80, who["name"], 11, bold=True, h=6)
        for line in who["lines"]:
            p.words(x, 80, line)
        low = max(low, p.get_y())
    p.set_y(low + 8)

    cols = ((LEFT + 3, 88, "L"), (107, 22, "R"), (129, 28, "R"), (157, 32, "R"))

    def head() -> None:
        p.set_fill_color(*NAVY)
        p.rect(LEFT, p.get_y(), WIDE, 8.5, "F")
        y = p.get_y() + 1.7
        for (x, w, a), t in zip(cols, ("What it is for", "How many", "Price", "Amount"), strict=True):
            p.set_y(y)
            p.words(x, w, t, bold=True, colour=(255, 255, 255), align=a)
        p.set_y(y + 6.8)
    head()
    for i, line in enumerate(v["lines"]):
        p.set_font("body", "", 9.5)
        h = 5 * len(p.multi_cell(88, 5, line["description"], dry_run=True, output="LINES")) + 5
        if p.get_y() + h > p.page_break_trigger:
            p.add_page()
            head()
        y = p.get_y()
        if i % 2:
            p.set_fill_color(*MIST)
            p.rect(LEFT, y, WIDE, h, "F")
        for (x, w, a), t in zip(cols, (line["description"], str(line["quantity"]), line["unit"], line["amount"]), strict=True):
            p.set_y(y + 2.5)
            p.words(x, w, t, align=a)
        p.set_y(y + h)
    p.set_draw_color(*LINE)
    p.line(LEFT, p.get_y(), RIGHT, p.get_y())
    p.room(16 + 6 * len(v["totals"] + v["after"]))
    p.set_y(p.get_y() + 3)
    if v["amounts_note"]:
        y = p.get_y()
        p.words(LEFT + 3, 80, v["amounts_note"], 8.5, colour=SOFT)
        p.set_y(y)

    def row(k: str, a: str, bold: bool = False) -> None:
        y = p.get_y()
        p.words(110, 45, k, colour=INK if bold else SOFT, bold=bold)
        p.set_y(y)
        p.words(150, 39, a, align="R", bold=bold)
        p.set_y(y + 6)
    for k, a in v["totals"]:
        row(k, a)
    y = p.get_y() + 1
    p.set_fill_color(*NAVY)
    p.rect(107, y, RIGHT - 107, 11, "F")
    p.set_fill_color(*GOLD)
    p.rect(107, y, 1.6, 11, "F")
    p.set_y(y + 2.5)
    p.words(112, 40, v["total"][0], 11.5, bold=True, colour=(255, 255, 255), h=6)
    p.set_y(y + 2.5)
    p.words(140, 49, v["total"][1], 11.5, bold=True, colour=(255, 255, 255), h=6, align="R")
    p.set_y(y + 13)
    for i, (k, a) in enumerate(v["after"]):
        row(k, a, i == len(v["after"]) - 1)

    if v["pay"]:
        p.room(22 + 5 * len(v["pay"]))
        p.set_y(p.get_y() + 6)
        p.words(LEFT, WIDE, "How to pay", 12.5, "head", colour=NAVY, h=7)
        p.words(LEFT, WIDE, v["pay_note"], colour=SOFT)
        p.set_y(p.get_y() + 1.5)
        pairs(p, LEFT, WIDE, v["pay"], 36)
        p.set_y(p.get_y() + 2)
        p.words(LEFT, WIDE, v["safe_note"], 8.5, colour=SOFT, h=4.5)
    if v["notes"]:
        p.set_y(p.get_y() + 5)
        for n in v["notes"]:
            p.words(LEFT, WIDE, n)
    return bytes(p.output())
