"""Rend `docs/rapport.md` en `docs/rapport.pdf` (livrable du TD 10), avec FPDF2.

Source unique : le Markdown. Ce script n'ajoute aucun contenu, il met en page.

    python scripts/rapport.py

Polices : Cambria (corps) et Calibri (titres), lues dans C:/Windows/Fonts (ou FONT_DIR).
Elles sont proprietaires Microsoft : ni commitees, ni redistribuees ; seul le PDF l'est,
avec la police incorporee. Sur une machine sans ces polices, definir FONT_DIR vers un dossier
qui contient Cambria*.ttf et Calibri*.ttf.

Exemplaire remis au jury : le depot est public, les numeros etudiants n'y sont donc jamais
ecrits. RAPPORT_EQUIPE remplace la ligne d'equipe et RAPPORT_OUT choisit le fichier de sortie,
le temps d'un rendu :

    RAPPORT_EQUIPE="..." RAPPORT_OUT=~/Desktop/rapport.pdf python scripts/rapport.py
"""

import os
import re
import sys
from pathlib import Path

from fpdf import FPDF
from fpdf.fonts import FontFace

RACINE = Path(__file__).resolve().parent.parent
SRC = RACINE / "docs" / "rapport.md"
OUT = Path(os.environ.get("RAPPORT_OUT") or RACINE / "docs" / "rapport.pdf")

ENCRE = (0, 19, 41)      # bleu nuit EFREI
OR = (212, 164, 55)      # or des filets
GRIS = (90, 96, 104)
FOND_TETE = (242, 244, 248)


def _sans_bitmaps(font, dest: Path) -> None:
    """Enregistre la police sans ses tables bitmap (EBLC, EBDT, EBSC).

    Les polices Windows embarquent des bitmaps pour l'écran, que fpdf2 2.8 refuse
    (« EBLC+EBDT color font is not supported »). Les contours vectoriels suffisent au PDF.
    """
    for table in ("EBLC", "EBDT", "EBSC"):
        if table in font:
            del font[table]
    font.save(str(dest))


def _font_dir() -> Path:
    d = os.environ.get("FONT_DIR")
    if d:
        return Path(d)
    win = Path("C:/Windows/Fonts")
    if (win / "cambria.ttc").exists():
        # extrait Cambria du .ttc vers un cache, a cote du PDF
        cache = RACINE / "docs" / ".fonts-cache"
        cache.mkdir(parents=True, exist_ok=True)
        from fontTools.ttLib import TTCollection, TTFont

        if not (cache / "Cambria.ttf").exists():
            _sans_bitmaps(TTCollection(str(win / "cambria.ttc")).fonts[0], cache / "Cambria.ttf")
        paires = [("cambriab.ttf", "Cambria-Bold.ttf"), ("cambriai.ttf", "Cambria-Italic.ttf"),
                  ("cambriaz.ttf", "Cambria-BoldItalic.ttf"), ("calibrib.ttf", "Calibri-Bold.ttf"),
                  ("calibri.ttf", "Calibri.ttf")]
        for s, d2 in paires:
            if not (cache / d2).exists():
                _sans_bitmaps(TTFont(str(win / s)), cache / d2)
        return cache
    raise SystemExit("Polices introuvables : definir FONT_DIR (Cambria*.ttf, Calibri*.ttf).")


class Rapport(FPDF):
    def header(self):
        if self.page_no() == 1:
            return
        self.set_y(9)  # au-dessus du filet : sinon l'en-tete tombe sur le premier titre
        self.set_font("Cambria", "", 8)
        self.set_text_color(*GRIS)
        self.cell(0, 6, "La gazette - Rapport technique M2Ops", align="L")
        self.cell(0, 6, f"{self.page_no()}", align="R", new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(*OR)
        self.set_line_width(0.4)
        self.line(self.l_margin, 16, self.w - self.r_margin, 16)
        self.set_y(22)

    def footer(self):
        if self.page_no() == 1:
            return
        self.set_y(-14)
        self.set_font("Cambria", "I", 8)
        self.set_text_color(*GRIS)
        self.cell(0, 6, "github.com/Adam-Blf/Projet-M2OPS", align="C")


def _register(pdf: Rapport, d: Path):
    pdf.add_font("Cambria", "", str(d / "Cambria.ttf"))
    pdf.add_font("Cambria", "B", str(d / "Cambria-Bold.ttf"))
    pdf.add_font("Cambria", "I", str(d / "Cambria-Italic.ttf"))
    pdf.add_font("Cambria", "BI", str(d / "Cambria-BoldItalic.ttf"))
    pdf.add_font("Calibri", "B", str(d / "Calibri-Bold.ttf"))
    pdf.add_font("Calibri", "", str(d / "Calibri.ttf"))


_SEG = re.compile(r"(\*\*.+?\*\*|\*.+?\*|`.+?`)")


def _write_rich(pdf: Rapport, text: str, h=5.6):
    """Ecrit un paragraphe en gerant **gras**, *italique*, `code` (rendu en italique)."""
    pdf.set_text_color(0, 0, 0)
    for part in _SEG.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            pdf.set_font("Cambria", "B", 10.5)
            pdf.write(h, part[2:-2])
        elif part.startswith("`") and part.endswith("`"):
            pdf.set_font("Cambria", "I", 10.5)
            pdf.write(h, part[1:-1])
        elif part.startswith("*") and part.endswith("*"):
            pdf.set_font("Cambria", "I", 10.5)
            pdf.write(h, part[1:-1])
        else:
            pdf.set_font("Cambria", "", 10.5)
            pdf.write(h, part)
    pdf.ln(h + 2.2)


def _cover(pdf: Rapport, titre, sous_titre, intro):
    pdf.add_page()
    pdf.set_y(34)
    pdf.set_draw_color(*OR)
    pdf.set_line_width(1.2)
    pdf.line(pdf.l_margin, 32, pdf.l_margin + 40, 32)
    pdf.ln(4)
    pdf.set_font("Calibri", "B", 38)
    pdf.set_text_color(*ENCRE)
    pdf.cell(0, 18, titre, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Calibri", "B", 18)
    pdf.set_text_color(*GRIS)
    pdf.multi_cell(0, 9, sous_titre, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(8)
    for para in intro:
        _write_rich(pdf, para)


def _plain(cell: str) -> str:
    """Retire les marques Markdown inline : les tableaux sont rendus en texte simple."""
    return cell.replace("**", "").replace("`", "").replace("*", "")


def _table(pdf: Rapport, rows):
    header, *body = rows
    pdf.ln(1)
    pdf.set_font("Cambria", "", 9.5)
    pdf.set_text_color(0, 0, 0)
    pdf.set_draw_color(210, 214, 220)
    pdf.set_line_width(0.2)
    with pdf.table(
        width=pdf.epw, text_align="LEFT", line_height=5.0,
        headings_style=FontFace(
            emphasis="BOLD", color=(255, 255, 255), fill_color=ENCRE),
    ) as table:
        r = table.row()
        for c in header:
            r.cell(_plain(c))
        for line in body:
            r = table.row()
            for c in line:
                r.cell(_plain(c))
    pdf.ln(3)


def _flush_para(pdf, buf):
    if buf:
        _write_rich(pdf, " ".join(buf))
        buf.clear()


def render():
    font_dir = _font_dir()
    pdf = Rapport(orientation="P", unit="mm", format="A4")
    pdf.set_margins(20, 20, 20)
    pdf.set_auto_page_break(True, margin=18)
    _register(pdf, font_dir)
    pdf.set_font("Cambria", "", 10.5)

    texte = SRC.read_text(encoding="utf-8")
    if os.environ.get("RAPPORT_EQUIPE"):
        texte = re.sub(r"^Équipe : .*?\. ", os.environ["RAPPORT_EQUIPE"].rstrip(".") + ". ",
                       texte, count=1, flags=re.M)
    lines = texte.splitlines()
    # couverture : premier # (titre), premier ## (sous-titre), paragraphes jusqu'au premier ---
    titre = sous_titre = None
    intro, i = [], 0
    while i < len(lines):
        ln = lines[i].rstrip()
        if ln.startswith("# ") and titre is None:
            titre = ln[2:].strip()
        elif ln.startswith("## ") and sous_titre is None:
            sous_titre = ln[3:].strip()
        elif ln.strip() == "---":
            i += 1
            break
        elif ln.strip():
            if intro and lines[i - 1].strip():  # meme paragraphe : on recolle les lignes
                intro[-1] += " " + ln.strip()
            else:
                intro.append(ln.strip())
        i += 1
    _cover(pdf, titre, sous_titre, intro)

    # Sommaire : enchaine sous l'intro, sur la page de couverture (pas de page a moitie vide).
    sections = [ln[3:].strip() for ln in lines[i:] if ln.startswith("## ")]
    pdf.ln(4)
    pdf.set_draw_color(*OR)
    pdf.set_line_width(0.3)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.l_margin + 25, pdf.get_y())
    pdf.ln(5)
    pdf.set_font("Calibri", "B", 15)
    pdf.set_text_color(*ENCRE)
    pdf.multi_cell(0, 8, "Sommaire", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    for sec in sections:
        pdf.set_text_color(*OR)
        pdf.set_font("Cambria", "", 11)
        x = pdf.get_x()
        pdf.cell(5, 7, chr(0x2022))
        pdf.set_x(x + 6)
        pdf.set_text_color(0, 0, 0)
        pdf.set_font("Cambria", "B" if sec[0].isdigit() else "I", 11)
        pdf.multi_cell(0, 7, sec, new_x="LMARGIN", new_y="NEXT")
    pdf.add_page()

    buf, table_rows = [], None
    for ln in lines[i:]:
        s = ln.rstrip()
        if s.startswith("|"):  # ligne de tableau
            cells = [c.strip() for c in s.strip("|").split("|")]
            if set("".join(cells)) <= set("-: "):  # ligne de separation
                continue
            (table_rows := table_rows or []).append(cells)
            continue
        if table_rows is not None:  # fin du tableau
            _flush_para(pdf, buf)
            _table(pdf, table_rows)
            table_rows = None
        if not s.strip():
            _flush_para(pdf, buf)
        elif s.strip() == "---":
            _flush_para(pdf, buf)
            pdf.ln(1)
            pdf.set_draw_color(*OR)
            pdf.set_line_width(0.3)
            pdf.line(pdf.l_margin, pdf.get_y(), pdf.l_margin + 25, pdf.get_y())
            pdf.ln(4)
        elif s.startswith("## "):
            _flush_para(pdf, buf)
            if pdf.will_page_break(30):  # pas de titre orphelin en bas de page
                pdf.add_page()
            pdf.ln(2)
            pdf.set_font("Calibri", "B", 16)
            pdf.set_text_color(*ENCRE)
            pdf.multi_cell(0, 8, s[3:].strip(), new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1.5)
        elif s.startswith("### "):
            _flush_para(pdf, buf)
            pdf.ln(1)
            pdf.set_font("Calibri", "B", 12.5)
            pdf.set_text_color(*ENCRE)
            pdf.multi_cell(0, 7, s[4:].strip(), new_x="LMARGIN", new_y="NEXT")
        elif s.startswith("- "):
            _flush_para(pdf, buf)
            pdf.set_font("Cambria", "", 10.5)
            pdf.set_text_color(*OR)
            x = pdf.get_x()
            pdf.cell(5, 5.6, chr(0x2022))
            pdf.set_x(x + 5)
            saved = pdf.get_x()
            pdf.set_xy(saved, pdf.get_y())
            _write_rich(pdf, s[2:].strip())
        elif re.match(r"\d+\.\s", s):
            _flush_para(pdf, buf)
            _write_rich(pdf, s.strip())
        else:
            buf.append(s.strip())
    _flush_para(pdf, buf)
    if table_rows is not None:
        _table(pdf, table_rows)

    OUT.write_bytes(pdf.output())
    print(f"ecrit {OUT} ({OUT.stat().st_size // 1024} Ko, {pdf.page_no()} pages)")


if __name__ == "__main__":
    sys.exit(render())
