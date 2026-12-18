"""Small server-side SVG charts (no JavaScript, no external library, works offline and in screenshots)."""
from html import escape

INK, INK2, MUTED, GRID = "#1d1d1f", "#52514e", "#898781", "#e4e2dc"
UP, DOWN, C1, C2 = "#c2410c", "#1f7a5a", "#57068c", "#e08a2e"


def diverging_bars(items, width=600, unit="%", title=""):
    """items: [(label, value)] -> label | value | bar around zero (positive = raises the price)."""
    if not items:
        return ""
    row, lab_x, val_x, bar0 = 30, 250, 318, 330
    h = row * len(items) + 34
    vmax = max(abs(v) for _, v in items) or 1
    span = (width - bar0 - 10) / 2
    zero = bar0 + span
    out = [f'<svg viewBox="0 0 {width} {h}" class="chart" role="img" aria-label="{escape(title)}">',
           f'<line x1="{zero}" y1="8" x2="{zero}" y2="{h - 22}" stroke="{MUTED}" stroke-width="1"/>']
    for i, (lab, v) in enumerate(items):
        y = 12 + i * row
        w = abs(v) / vmax * span
        x = zero if v >= 0 else zero - w
        col = UP if v > 0 else DOWN
        out.append(f'<text x="{lab_x}" y="{y + 15}" text-anchor="end" font-size="12" fill="{INK2}">{escape(lab)}</text>')
        out.append(f'<text x="{val_x}" y="{y + 15}" text-anchor="end" font-size="12" font-weight="600" fill="{col}">{v:+.2f}{unit}</text>')
        out.append(f'<rect x="{x:.1f}" y="{y + 3}" width="{max(w, 1):.1f}" height="18" rx="2" fill="{col}"/>')
    out.append(f'<text x="{zero - 8}" y="{h - 6}" text-anchor="end" font-size="11" fill="{DOWN}">lowers price</text>')
    out.append(f'<text x="{zero + 8}" y="{h - 6}" font-size="11" fill="{UP}">raises price</text></svg>')
    return "".join(out)


def histogram_pair(a, b, labels=("current", "candidate"), lo=0.90, hi=1.10, bins=20, width=560, height=200):
    if not a and not b:
        return ""
    step = (hi - lo) / bins
    def counts(xs):
        c = [0] * bins
        for x in xs:
            c[min(bins - 1, max(0, int((float(x) - lo) / step)))] += 1
        return c
    ca, cb = counts(a), counts(b)
    m = max(ca + cb) or 1
    left, bottom, top = 36, height - 28, 22
    bw = (width - left - 10) / bins
    out = [f'<svg viewBox="0 0 {width} {height}" class="chart" role="img" aria-label="factor distribution">']
    for k in range(0, 5):
        y = bottom - (bottom - top) * k / 4
        out.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width - 10}" y2="{y:.1f}" stroke="{GRID}"/>'
                   f'<text x="{left - 6}" y="{y + 4:.1f}" text-anchor="end" font-size="10" fill="{MUTED}">{round(m * k / 4)}</text>')
    for i in range(bins):
        x = left + i * bw
        for j, (c, col) in enumerate(((ca, C1), (cb, C2))):
            hgt = (bottom - top) * c[i] / m
            out.append(f'<rect x="{x + 1 + j * bw / 2:.1f}" y="{bottom - hgt:.1f}" width="{bw / 2 - 1.5:.1f}" height="{hgt:.1f}" fill="{col}"/>')
    for t in (0.90, 0.95, 1.00, 1.05, 1.10):
        x = left + (t - lo) / step * bw
        out.append(f'<text x="{x:.1f}" y="{height - 10}" text-anchor="middle" font-size="10" fill="{INK2}">{t:.2f}</text>')
    out.append(f'<rect x="{width - 230}" y="4" width="10" height="10" fill="{C1}"/><text x="{width - 216}" y="13" font-size="11" fill="{INK2}">{escape(labels[0])}</text>'
               f'<rect x="{width - 120}" y="4" width="10" height="10" fill="{C2}"/><text x="{width - 106}" y="13" font-size="11" fill="{INK2}">{escape(labels[1])}</text></svg>')
    return "".join(out)


def grouped_bars(groups, series_labels, width=560, height=240, fmt="{:+.1f}%"):
    """groups: [(group label, [v_series1, v_series2])] values in percent."""
    if not groups:
        return ""
    vals = [v for _, vs in groups for v in vs if v is not None]
    vmax = max(abs(v) for v in vals) or 1
    left, top, bottom = 40, 30, height - 44
    mid = (top + bottom) / 2
    gw = (width - left - 10) / len(groups)
    out = [f'<svg viewBox="0 0 {width} {height}" class="chart" role="img">',
           f'<line x1="{left}" y1="{mid}" x2="{width - 10}" y2="{mid}" stroke="{MUTED}"/>']
    cols = [C1, C2]
    for i, (g, vs) in enumerate(groups):
        for j, v in enumerate(vs):
            if v is None:
                continue
            bw = gw * 0.32
            x = left + i * gw + gw * 0.16 + j * bw
            h = abs(v) / vmax * (mid - top)
            y = mid - h if v >= 0 else mid
            out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw - 2:.1f}" height="{max(h, 1):.1f}" fill="{cols[j]}"/>')
            out.append(f'<text x="{x + bw / 2 - 1:.1f}" y="{(y - 4) if v >= 0 else (y + h + 12):.1f}" text-anchor="middle" font-size="10" fill="{INK}">{fmt.format(v)}</text>')
        out.append(f'<text x="{left + i * gw + gw / 2:.1f}" y="{height - 10}" text-anchor="middle" font-size="11" fill="{INK2}">{escape(g)}</text>')
    for j, lab in enumerate(series_labels):
        out.append(f'<rect x="{width - 260 + j * 130}" y="4" width="10" height="10" fill="{cols[j]}"/>'
                   f'<text x="{width - 246 + j * 130}" y="13" font-size="11" fill="{INK2}">{escape(lab)}</text>')
    out.append("</svg>")
    return "".join(out)


def hbars(items, width=560, fmt="{:.3f}", thresholds=()):
    """items: [(label, value, status)] e.g. PSI per feature."""
    if not items:
        return ""
    row, left = 26, 200
    vmax = max([v for _, v, _ in items] + [t for t, _ in thresholds] + [0.01])
    h = row * len(items) + 24
    span = width - left - 60
    colors = {"STABLE": "#1f7a5a", "SHIFT": "#e08a2e", "DRIFT": "#c2410c"}
    out = [f'<svg viewBox="0 0 {width} {h}" class="chart" role="img">']
    for t, lab in thresholds:
        x = left + t / vmax * span
        out.append(f'<line x1="{x:.1f}" y1="4" x2="{x:.1f}" y2="{h - 16}" stroke="{MUTED}" stroke-dasharray="3 3"/>'
                   f'<text x="{x:.1f}" y="{h - 4}" text-anchor="middle" font-size="10" fill="{MUTED}">{escape(lab)}</text>')
    for i, (lab, v, st) in enumerate(items):
        y = 6 + i * row
        out.append(f'<text x="{left - 8}" y="{y + 14}" text-anchor="end" font-size="12" fill="{INK2}">{escape(lab)}</text>'
                   f'<rect x="{left}" y="{y + 2}" width="{max(v / vmax * span, 1):.1f}" height="16" rx="2" fill="{colors.get(st, C1)}"/>'
                   f'<text x="{left + v / vmax * span + 6:.1f}" y="{y + 15}" font-size="11" fill="{INK}">{fmt.format(v)} {st}</text>')
    out.append("</svg>")
    return "".join(out)
