"""Utilidades compartidas para armar informes .docx sobre la plantilla Duoc UC ya usada en la EP2."""
import copy

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt


def set_text(par, text):
    """Reemplaza el texto de un párrafo conservando el formato de su primer run."""
    if par.runs:
        par.runs[0].text = text
        for r in par.runs[1:]:      # fuera restos de tabulaciones y números de página de la plantilla
            r._element.getparent().remove(r._element)
    else:
        par.add_run(text)


def set_cell(cell, text):
    set_text(cell.paragraphs[0], text)
    for p in cell.paragraphs[1:]:
        p._element.getparent().remove(p._element)


def drop_after(doc, index):
    """Elimina del cuerpo todo lo que sigue al párrafo `index` (deja la sección final)."""
    body = doc.element.body
    pars = doc.paragraphs
    start = pars[index]._element
    drop = False
    for el in list(body):
        if el is start:
            drop = True
            continue
        if drop and el.tag != qn("w:sectPr"):
            body.remove(el)


def _borders(tbl):
    tblPr = tbl._tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{edge}")
        e.set(qn("w:val"), "single"); e.set(qn("w:sz"), "4"); e.set(qn("w:color"), "BFC3CC")
        b.append(e)
    tblPr.append(b)


def shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear"); sh.set(qn("w:color"), "auto"); sh.set(qn("w:fill"), hexcolor)
    tcPr.append(sh)


class Writer:
    def __init__(self, doc, body_pt=10):
        self.doc, self.pt = doc, body_pt

    def h1(self, text):
        return self.doc.add_paragraph(text, style="Heading 1")

    def h2(self, text):
        return self.doc.add_paragraph(text, style="Heading 2")

    def p(self, text, bold_lead=None, size=None, align=None, italic=False, space_after=4):
        par = self.doc.add_paragraph()
        if bold_lead:
            r = par.add_run(bold_lead); r.bold = True; r.font.size = Pt(size or self.pt)
        r = par.add_run(text); r.font.size = Pt(size or self.pt); r.italic = italic
        par.paragraph_format.space_after = Pt(space_after)
        par.paragraph_format.space_before = Pt(0)
        if align == "j":
            par.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        return par

    def bullet(self, text, lead=None):
        par = self.p(text, bold_lead=("• " + lead) if lead else None, space_after=2)
        if not lead:
            par.runs[0].text = "• " + text
        par.paragraph_format.left_indent = Cm(0.5)
        return par

    def table(self, rows, widths_cm, size=8.5, header=True):
        t = self.doc.add_table(rows=len(rows), cols=len(rows[0]))
        _borders(t)
        t.autofit = False
        for i, row in enumerate(rows):
            for j, val in enumerate(row):
                c = t.cell(i, j)
                c.width = Cm(widths_cm[j])
                par = c.paragraphs[0]
                par.paragraph_format.space_after = Pt(0)
                r = par.add_run(str(val)); r.font.size = Pt(size)
                if header and i == 0:
                    r.bold = True; shade(c, "E8EAF6")
        sp = self.doc.add_paragraph(); sp.paragraph_format.space_after = Pt(2)
        for r in sp.runs:
            r.font.size = Pt(2)
        return t

    def figure(self, path, width_cm, caption):
        par = self.doc.add_paragraph()
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        par.paragraph_format.space_after = Pt(0)
        par.add_run().add_picture(str(path), width=Cm(width_cm))
        self.p(caption, size=8, align=None, italic=True, space_after=6).alignment = WD_ALIGN_PARAGRAPH.CENTER


def rebuild_toc(doc, first_idx, last_idx, entries, pages):
    """Reescribe las líneas manuales del índice. entries = [(nivel, texto)]; pages = {texto: n}."""
    pars = doc.paragraphs[first_idx:last_idx + 1]
    def clean(el):
        """Deja solo pPr y un run con el rPr del primer run (hay hipervínculos/marcadores en la plantilla)."""
        rpr = next((copy.deepcopy(r) for r in el.iter(qn("w:rPr"))), None)
        for ch in list(el):
            if ch.tag != qn("w:pPr"):
                el.remove(ch)
        run = OxmlElement("w:r")
        if rpr is not None:
            run.append(rpr)
        el.append(run)
        return el

    tpl = {1: clean(copy.deepcopy(pars[0]._element)), 2: clean(copy.deepcopy(pars[1]._element))}
    anchor = pars[0]._element.getprevious()
    for p in pars:
        p._element.getparent().remove(p._element)
    prev = anchor
    from docx.text.paragraph import Paragraph
    for lvl, text in entries:
        el = copy.deepcopy(tpl[lvl])
        prev.addnext(el)
        prev = el
        set_text(Paragraph(el, doc.paragraphs[0]._parent), f"{text}\t{pages.get(text, '')}")
