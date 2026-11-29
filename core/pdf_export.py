"""
DairyTrack – Dependency-free PDF 1.4 Tabular Report Generator.

Generates clean, paginated Landscape A4 PDF reports directly from structured
report payloads built by core.reports.build_report() without requiring external
Python packages.
"""

from django.utils import timezone


_PAGE_W = 842.0
_PAGE_H = 595.0
_MARGIN_L = 32.0
_MARGIN_R = 32.0
_MARGIN_T = 36.0
_MARGIN_B = 34.0
_CONTENT_W = _PAGE_W - _MARGIN_L - _MARGIN_R


def _pdf_safe_text(val) -> str:
    """Convert arbitrary text to ASCII/WinAnsi-safe PDF string literal content."""
    s = "" if val is None else str(val)
    replacements = {
        "\u2014": "-",
        "\u2013": "-",
        "\u2192": "->",
        "\u00b7": "|",
        "\u2022": "*",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u00a0": " ",
    }
    for src, dst in replacements.items():
        s = s.replace(src, dst)
    s = s.encode("ascii", errors="replace").decode("ascii")
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _fit_text(text: str, max_width_pt: float, font_size: float) -> str:
    """Truncate text with ellipsis if estimated Helvetica width exceeds cell width."""
    s = _pdf_safe_text(text)
    # Approximate average glyph width for Helvetica ~ 0.52 * font_size
    char_w = font_size * 0.52
    max_chars = max(3, int((max_width_pt - 6.0) / char_w))
    raw_len = len(str(text or ""))
    if raw_len <= max_chars:
        return s
    trimmed = str(text)[: max(1, max_chars - 2)] + ".."
    return _pdf_safe_text(trimmed)


class _PdfBuilder:
    def __init__(self, coop_name: str, report: dict):
        self.coop_name = coop_name
        self.report = report
        self.pages = []
        self.ops = []
        self.y = _PAGE_H - _MARGIN_T
        self._new_page(first=True)

    def _new_page(self, first=False):
        if self.ops:
            self.pages.append("\n".join(self.ops))
        self.ops = []
        self.y = _PAGE_H - _MARGIN_T

        if first:
            # Top dark green header bar
            self._rect(_MARGIN_L, self.y - 44, _CONTENT_W, 44, fill=(0.086, 0.396, 0.204))
            self._text(_MARGIN_L + 12, self.y - 18, self.coop_name, size=13, bold=True, color=(1, 1, 1))
            self._text(_MARGIN_L + 12, self.y - 34, self.report.get("report_title", "Report"), size=10, bold=False, color=(0.86, 0.99, 0.90))

            period_lbl = f"Period: {self.report.get('period_start')} to {self.report.get('period_end')}"
            farmer = self.report.get("farmer")
            if farmer:
                period_lbl += f" | Farmer: {farmer['full_name']} ({farmer['farmer_code']})"
            gen_lbl = f"Generated: {timezone.localtime().strftime('%Y-%m-%d %H:%M NPT')}"

            self._text(_PAGE_W - _MARGIN_R - 230, self.y - 18, period_lbl, size=8.5, bold=True, color=(1, 1, 1))
            self._text(_PAGE_W - _MARGIN_R - 230, self.y - 34, gen_lbl, size=8, bold=False, color=(0.86, 0.99, 0.90))
            self.y -= 56
        else:
            self._text(_MARGIN_L, self.y - 10, f"{self.coop_name} - {self.report.get('report_title', '')}", size=9, bold=True, color=(0.28, 0.33, 0.41))
            self._line(_MARGIN_L, self.y - 15, _PAGE_W - _MARGIN_R, self.y - 15, color=(0.88, 0.91, 0.94))
            self.y -= 26

    def _ensure_space(self, needed_h: float):
        if self.y - needed_h < _MARGIN_B + 16:
            self._new_page(first=False)
            return True
        return False

    def _rect(self, x, y, w, h, fill=None, stroke=None, line_w=0.5):
        if fill:
            self.ops.append(f"{fill[0]:.3f} {fill[1]:.3f} {fill[2]:.3f} rg")
        if stroke:
            self.ops.append(f"{line_w:.2f} w {stroke[0]:.3f} {stroke[1]:.3f} {stroke[2]:.3f} RG")
        op = "B" if (fill and stroke) else ("f" if fill else "S")
        self.ops.append(f"{x:.2f} {y:.2f} {w:.2f} {h:.2f} re {op}")

    def _line(self, x1, y1, x2, y2, color=(0.85, 0.88, 0.91), line_w=0.5):
        self.ops.append(f"{line_w:.2f} w {color[0]:.3f} {color[1]:.3f} {color[2]:.3f} RG {x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S")

    def _text(self, x, y, text, size=9, bold=False, color=(0.06, 0.09, 0.16), already_safe=False):
        font = "F2" if bold else "F1"
        safe = text if already_safe else _pdf_safe_text(text)
        self.ops.append(
            f"BT /{font} {size:.1f} Tf {color[0]:.3f} {color[1]:.3f} {color[2]:.3f} rg {x:.2f} {y:.2f} Td ({safe}) Tj ET"
        )

    def draw_summary_cards(self):
        cards = self.report.get("summary_cards") or []
        if not cards:
            return
        self._ensure_space(46)
        n = len(cards)
        gap = 8.0
        card_w = (_CONTENT_W - gap * (n - 1)) / n
        card_h = 38.0
        y0 = self.y - card_h
        for idx, c in enumerate(cards):
            x = _MARGIN_L + idx * (card_w + gap)
            self._rect(x, y0, card_w, card_h, fill=(0.97, 0.98, 0.99), stroke=(0.85, 0.88, 0.92))
            val_str = ""
            if c.get("currency"):
                val_str += f"{c['currency']} "
            val_str += str(c.get("value", ""))
            if c.get("unit"):
                val_str += f" {c['unit']}"
            self._text(x + 8, y0 + 21, _fit_text(val_str, card_w - 12, 10.5), size=10.5, bold=True, already_safe=True)
            self._text(x + 8, y0 + 8, _fit_text(c.get("label", ""), card_w - 12, 7.5), size=7.5, bold=False, color=(0.35, 0.41, 0.50), already_safe=True)
        self.y = y0 - 12

    def draw_notes(self):
        notes = self.report.get("meta_notes") or []
        for note in notes:
            self._ensure_space(16)
            self._text(_MARGIN_L, self.y - 9, _fit_text(note, _CONTENT_W, 8.2), size=8.2, color=(0.28, 0.33, 0.41), already_safe=True)
            self.y -= 14
        if notes:
            self.y -= 4

    def _compute_col_widths(self, columns, rows):
        weights = []
        for i, col in enumerate(columns):
            max_len = len(str(col))
            for r in rows[:40]:
                if i < len(r):
                    max_len = max(max_len, len(str(r[i] or "")))
            weights.append(max(6, min(28, max_len + 2)))
        total_w = sum(weights)
        return [_CONTENT_W * (w / total_w) for w in weights]

    def draw_table(self, title, subtitle, columns, rows, totals_row=None, empty_message="No records."):
        self._ensure_space(56)
        self._text(_MARGIN_L, self.y - 11, title, size=10.5, bold=True, color=(0.086, 0.396, 0.204))
        self.y -= 15
        if subtitle:
            self._text(_MARGIN_L, self.y - 8, _fit_text(subtitle, _CONTENT_W, 8), size=8, color=(0.40, 0.45, 0.53), already_safe=True)
            self.y -= 12

        if not rows:
            self._rect(_MARGIN_L, self.y - 22, _CONTENT_W, 22, fill=(0.98, 0.98, 0.99), stroke=(0.88, 0.91, 0.94))
            self._text(_MARGIN_L + 10, self.y - 14, empty_message, size=8.5, color=(0.40, 0.45, 0.53))
            self.y -= 32
            return

        widths = self._compute_col_widths(columns, rows)
        row_h = 17.5
        hdr_h = 20.0

        def _draw_header():
            y_hdr = self.y - hdr_h
            self._rect(_MARGIN_L, y_hdr, _CONTENT_W, hdr_h, fill=(0.94, 0.96, 0.98), stroke=(0.82, 0.86, 0.90))
            cx = _MARGIN_L
            for idx, col in enumerate(columns):
                self._text(cx + 4, y_hdr + 6, _fit_text(col, widths[idx], 7.5), size=7.5, bold=True, color=(0.25, 0.30, 0.38), already_safe=True)
                cx += widths[idx]
            self.y = y_hdr

        _draw_header()

        for r_idx, row in enumerate(rows):
            if self._ensure_space(row_h):
                _draw_header()
            y_row = self.y - row_h
            bg = (0.985, 0.992, 0.996) if (r_idx % 2 == 1) else (1.0, 1.0, 1.0)
            self._rect(_MARGIN_L, y_row, _CONTENT_W, row_h, fill=bg, stroke=(0.91, 0.93, 0.95))
            cx = _MARGIN_L
            for c_idx in range(len(columns)):
                val = row[c_idx] if c_idx < len(row) else ""
                self._text(cx + 4, y_row + 5.5, _fit_text(val, widths[c_idx], 8), size=8, bold=False, already_safe=True)
                cx += widths[c_idx]
            self.y = y_row

        if totals_row:
            if self._ensure_space(row_h + 2):
                _draw_header()
            y_tot = self.y - row_h
            self._rect(_MARGIN_L, y_tot, _CONTENT_W, row_h, fill=(0.94, 0.99, 0.96), stroke=(0.73, 0.90, 0.80))
            cx = _MARGIN_L
            for c_idx in range(len(columns)):
                val = totals_row[c_idx] if c_idx < len(totals_row) else ""
                self._text(cx + 4, y_tot + 5.5, _fit_text(val, widths[c_idx], 8), size=8, bold=True, color=(0.086, 0.396, 0.204), already_safe=True)
                cx += widths[c_idx]
            self.y = y_tot

        self.y -= 12

    def build(self) -> bytes:
        if self.ops:
            self.pages.append("\n".join(self.ops))
        if not self.pages:
            self.pages.append("")

        total_pages = len(self.pages)
        # Append footer on every page
        final_streams = []
        for idx, stream in enumerate(self.pages, start=1):
            footer = (
                f"0.5 w 0.880 0.910 0.940 RG {_MARGIN_L:.2f} 24.00 m {_PAGE_W - _MARGIN_R:.2f} 24.00 l S\n"
                f"BT /F1 7.5 Tf 0.450 0.500 0.580 rg {_MARGIN_L:.2f} 13.00 Td (DairyTrack Reports & Analytics) Tj ET\n"
                f"BT /F1 7.5 Tf 0.450 0.500 0.580 rg {_PAGE_W - _MARGIN_R - 55:.2f} 13.00 Td (Page {idx} of {total_pages}) Tj ET"
            )
            final_streams.append((stream + "\n" + footer).encode("ascii"))

        # Assemble PDF 1.4 objects
        # 1: Catalog, 2: Pages, 3: F1 Helvetica, 4: F2 Helvetica-Bold, then (Page, Content) pairs
        objects = []
        objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")

        page_obj_nums = [5 + 2 * i for i in range(total_pages)]
        kids_str = " ".join(f"{n} 0 R" for n in page_obj_nums)
        objects.append(f"2 0 obj\n<< /Type /Pages /Kids [{kids_str}] /Count {total_pages} >>\nendobj\n".encode("ascii"))

        objects.append(b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>\nendobj\n")
        objects.append(b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>\nendobj\n")

        for i, stream_bytes in enumerate(final_streams):
            p_num = 5 + 2 * i
            c_num = p_num + 1
            page_obj = (
                f"{p_num} 0 obj\n"
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {_PAGE_W:.0f} {_PAGE_H:.0f}] "
                f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {c_num} 0 R >>\n"
                f"endobj\n"
            ).encode("ascii")
            content_obj = (
                f"{c_num} 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
                + stream_bytes
                + b"\nendstream\nendobj\n"
            )
            objects.append(page_obj)
            objects.append(content_obj)

        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = [0]
        for obj in objects:
            offsets.append(len(out))
            out.extend(obj)

        xref_pos = len(out)
        out.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
        out.extend(b"0000000000 65535 f \n")
        for off in offsets[1:]:
            out.extend(f"{off:010d} 00000 n \n".encode("ascii"))

        out.extend(
            f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
        )
        return bytes(out)


def generate_report_pdf(coop_name: str, report: dict) -> bytes:
    """Render a structured DairyTrack report payload into PDF bytes."""
    builder = _PdfBuilder(coop_name, report)
    builder.draw_summary_cards()
    builder.draw_notes()

    if report.get("include_comparison") and report.get("comparison"):
        comp = report["comparison"]
        comp_rows = [
            ["Morning", str(comp["morning"]["count"]), comp["morning"]["litres_str"], f"{comp['morning']['share_pct']}%", comp["morning"]["payable_str"]],
            ["Evening", str(comp["evening"]["count"]), comp["evening"]["litres_str"], f"{comp['evening']['share_pct']}%", comp["evening"]["payable_str"]],
        ]
        comp_tot = ["Total", str(comp["total"]["count"]), comp["total"]["litres_str"], f"{comp['total']['share_pct']}%", comp["total"]["payable_str"]]
        builder.draw_table(
            "Morning vs Evening Comparison",
            "Session breakdown of collection entries, total litres, share, and payable NPR",
            ["Session", "Collections", "Total Litres (L)", "Volume Share", "Total Payable (NPR)"],
            comp_rows,
            totals_row=comp_tot,
        )

    for sec in report.get("sections") or []:
        builder.draw_table(
            sec.get("title", "Report Data"),
            sec.get("subtitle", ""),
            sec.get("columns", []),
            sec.get("rows", []),
            totals_row=sec.get("totals_row"),
            empty_message=sec.get("empty_message", "No records found."),
        )

    return builder.build()

