"""Utilidades para armar presentaciones sobre la plantilla Duoc UC de la EP2 (mismo estilo visual)."""
import copy

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Pt

INK, GOLD, MUTED, DARK = "1B1B1B", "E5AE38", "6B6B6B", "1B1B1B"


def rgb(h):
    return RGBColor.from_string(h)


class Deck:
    def __init__(self, base):
        self.prs = Presentation(str(base))
        s = self.prs.slides
        self.tpl_logo = copy.deepcopy(next(sh for sh in s[1].shapes if sh.name == "Freeform 2")._element)
        self.tpl_title = copy.deepcopy(next(sh for sh in s[1].shapes if sh.name == "Título")._element)
        self.tpl_card = copy.deepcopy(next(sh for sh in s[1].shapes if sh.name == "Rounded Rectangle 3")._element)
        self.tpl_kpi = copy.deepcopy(next(sh for sh in s[1].shapes if sh.name == "Rounded Rectangle 9")._element)
        self.blank = s[1].slide_layout
        self.first, self.last = s[0], s[len(s) - 1]
        self.middle = [s[i] for i in range(1, len(s) - 1)]

    # ---- portada
    def cover(self, title, subtitle, team, note=None):
        sl = self.first
        for sh in sl.shapes:
            if not sh.has_text_frame:
                continue
            t = sh.text_frame.text
            if t.startswith("Agente de"):
                self._set(sh, title)
            elif t.startswith("Transportes"):
                self._set(sh, subtitle)
            elif t.startswith("Integrantes"):
                self._set(sh, team)
            elif t.startswith("Docente"):
                self._set(sh, note or "Docente: [Nombre del docente]")

    @staticmethod
    def _set(shape, text):
        tf = shape.text_frame
        p = tf.paragraphs[0]
        if p.runs:
            p.runs[0].text = text
            for r in p.runs[1:]:
                r._r.getparent().remove(r._r)
        else:
            p.add_run().text = text
        for extra in tf.paragraphs[1:]:
            extra._p.getparent().remove(extra._p)

    # ---- diapositivas
    def slide(self, title, notes=""):
        sl = self.prs.slides.add_slide(self.blank)
        for ph in list(sl.placeholders):
            ph._element.getparent().remove(ph._element)
        sl.shapes._spTree.append(copy.deepcopy(self.tpl_logo))
        t = copy.deepcopy(self.tpl_title)
        sl.shapes._spTree.append(t)
        title_shape = sl.shapes[-1]
        self._set(title_shape, title)
        if notes:
            sl.notes_slide.notes_text_frame.text = notes
        return sl

    def card(self, sl, x, y, w, h, dark=False):
        el = copy.deepcopy(self.tpl_card)
        sl.shapes._spTree.append(el)
        sh = sl.shapes[-1]
        sh.left, sh.top, sh.width, sh.height = Emu(x), Emu(y), Emu(w), Emu(h)
        if dark:
            sh.fill.solid(); sh.fill.fore_color.rgb = rgb(DARK)
        return sh

    def text(self, sl, x, y, w, h, content, size=24, bold=False, color=INK, align=None, anchor=None, gap=6):
        tb = sl.shapes.add_textbox(Emu(x), Emu(y), Emu(w), Emu(h))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = Emu(0)
        if anchor == "mid":
            tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        items = content if isinstance(content, list) else [content]
        for i, it in enumerate(items):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.space_after = Pt(gap)
            if align == "c":
                p.alignment = PP_ALIGN.CENTER
            r = p.add_run()
            r.text = it
            r.font.size = Pt(size)
            r.font.bold = bold
            r.font.name = "Poppins Bold" if bold else "Poppins"
            r.font.color.rgb = rgb(color)
        return tb

    def panel(self, sl, x, y, w, h, heading, bullets, dark=False, size=26, hsize=34):
        self.card(sl, x, y, w, h, dark)
        self.text(sl, x + 380000, y + 240000, w - 760000, 700000, heading, hsize, True, GOLD)
        self.text(sl, x + 380000, y + 1050000, w - 760000, h - 1250000, ["• " + b for b in bullets], size,
                  False, "FFFFFF" if dark else INK, gap=8)

    def kpi(self, sl, x, y, w, h, big, small, dark=False, bsize=40):
        el = copy.deepcopy(self.tpl_kpi)
        sl.shapes._spTree.append(el)
        sh = sl.shapes[-1]
        sh.left, sh.top, sh.width, sh.height = Emu(x), Emu(y), Emu(w), Emu(h)
        if dark:
            sh.fill.solid(); sh.fill.fore_color.rgb = rgb(DARK)
        self.text(sl, x + 200000, y + 110000, w - 400000, 800000, big, bsize, True, GOLD if dark else INK)
        self.text(sl, x + 200000, y + 110000 + int(bsize * 25000), w - 400000, h - 900000, small, 20, False,
                  "FFFFFF" if dark else MUTED)

    def table(self, sl, x, y, widths, rows, size=19, rowh=640000):
        """Tabla simple con texto (cabecera oscura, filas con línea)."""
        cx = x
        total = sum(widths)
        hdr = sl.shapes.add_shape(1, Emu(x), Emu(y), Emu(total), Emu(560000))
        hdr.fill.solid(); hdr.fill.fore_color.rgb = rgb(DARK); hdr.line.fill.background()
        for j, h in enumerate(rows[0]):
            self.text(sl, cx + 120000, y + 90000, widths[j] - 200000, 450000, h, size - 2, True, "FFFFFF")
            cx += widths[j]
        yy = y + 560000
        for r in rows[1:]:
            cx = x
            for j, v in enumerate(r):
                self.text(sl, cx + 120000, yy + 60000, widths[j] - 220000, rowh - 80000, v, size, j == 0, INK)
                cx += widths[j]
            ln = sl.shapes.add_connector(1, Emu(x), Emu(yy + rowh), Emu(x + total), Emu(yy + rowh))
            ln.line.color.rgb = rgb("D9D9D9")
            yy += rowh

    def image(self, sl, path, x, y, w=None, h=None):
        return sl.shapes.add_picture(str(path), Emu(x), Emu(y), Emu(w) if w else None, Emu(h) if h else None)

    # ---- cierre
    def finish(self, out, thanks_note=""):
        prs = self.prs
        for sl in self.middle:                       # quita las diapositivas de la EP2
            sldId = next(s for s in prs.slides._sldIdLst if prs.part.related_part(s.rId) is sl.part)
            prs.part.drop_rel(sldId.rId)
            prs.slides._sldIdLst.remove(sldId)
        last = next(s for s in prs.slides._sldIdLst if prs.part.related_part(s.rId) is self.last.part)
        prs.slides._sldIdLst.remove(last)
        prs.slides._sldIdLst.append(last)            # «¡Gracias!» al final
        if thanks_note:
            self.last.notes_slide.notes_text_frame.text = thanks_note
        prs.save(str(out))
