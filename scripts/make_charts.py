"""Draws the two README charts as plain SVG (no extra libraries): docs/img/latency.svg and docs/img/accuracy.svg.
Numbers come from docs/research/voice/phase2-results.md (V07 offline chain, V04 real-voice STT). Edit DATA below and re-run: python scripts/make_charts.py
Colors: validated categorical slots 1-3 (blue, orange, aqua) on a white card, direct labels on every bar (the orange and aqua are below 3:1 contrast, so labels carry the meaning)."""
from pathlib import Path
OUT = Path(__file__).resolve().parent.parent/"docs/img"; OUT.mkdir(parents=True, exist_ok=True)
INK, MUTED, GRID, CARD, EDGE = "#191919", "#666666", "#e6e6e6", "#ffffff", "#dcdcdc"
BLUE, ORANGE, AQUA, WAIT = "#257de0", "#f47230", "#00b894", "#c4c4c4"
FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
def head(w, h, title, desc):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-labelledby="t d" font-family="{FONT}">'
            f'<title id="t">{title}</title><desc id="d">{desc}</desc><rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="14" fill="{CARD}" stroke="{EDGE}"/>')
def text(x, y, s, size=13, fill=INK, weight=400, anchor="start"):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" text-anchor="{anchor}">{s}</text>'
def legend(items, x, y):
    out, cx = [], x
    for color, label in items:
        out.append(f'<rect x="{cx}" y="{y-10}" width="12" height="12" rx="3" fill="{color}"/>' + text(cx+18, y, label, 12.5, MUTED)); cx += 18 + 7.2*len(label) + 22
    return "".join(out)

# ---------- chart 1: time to first sound, stacked ----------
DATA_LAT = {"English": [("wait", 0.90), ("stt", 0.25), ("llm", 0.33), ("tts", 0.06)], "Hindi": [("wait", 0.90), ("stt", 1.28), ("llm", 0.60), ("tts", 0.07)]}
COL = {"wait": WAIT, "stt": BLUE, "llm": ORANGE, "tts": AQUA}
W, H, X0, X1, MAXS = 760, 330, 120, 690, 3.2
sx = lambda s: X0 + (X1-X0)*s/MAXS
svg = [head(W, H, "Time from end of speech to first sound", "Stacked bars: English 1.5 seconds, Hindi 2.9 seconds, split into waiting, speech to text, AI and voice."),
       text(28, 38, "How fast does the robot answer?", 20, INK, 700), text(28, 60, "Seconds from the end of your sentence to the first sound. Everything runs offline on a MacBook (M4).", 13, MUTED),
       legend([(WAIT, "Waiting for you to finish"), (BLUE, "Speech to text"), (ORANGE, "AI reply"), (AQUA, "Voice")], 28, 90)]
for t in range(0, 4):   # recessive grid
    svg.append(f'<line x1="{sx(t)}" y1="108" x2="{sx(t)}" y2="248" stroke="{GRID}" stroke-width="1"/>' + text(sx(t), 266, f"{t} s", 12, MUTED, anchor="middle"))
for row, (lang, segs) in enumerate(DATA_LAT.items()):
    y = 122 + row*62; total = sum(v for _, v in segs); svg.append(text(28, y+24, lang, 15, INK, 600)); cid = f"c{row}"
    svg.append(f'<clipPath id="{cid}"><rect x="{X0}" y="{y}" width="{sx(total)-X0}" height="36" rx="6"/></clipPath><g clip-path="url(#{cid})">')
    acc = 0.0
    for k, v in segs:
        x, w = sx(acc), sx(acc+v)-sx(acc); svg.append(f'<rect x="{x:.1f}" y="{y}" width="{max(w-2,1):.1f}" height="36" fill="{COL[k]}"/>')
        if w >= 44: svg.append(text(x+w/2-1, y+23, f"{v:.2f}", 12.5, "#ffffff" if k in ("stt",) else INK, 600, "middle"))
        acc += v
    svg.append("</g>" + text(sx(total)+10, y+24, f"{total:.1f} s", 15, INK, 700))
svg.append(text(28, 300, "English: wait 0.90 + speech to text 0.25 + AI 0.33 + voice 0.06 = 1.54 s   |   Hindi: 0.90 + 1.28 + 0.60 + 0.07 = 2.85 s", 11.5, MUTED))
svg.append(text(28, 318, "The 0.9 s wait is the end-of-speech rule (can be shortened). Hindi is slower because it needs the large speech model.", 11.5, MUTED)); svg.append("</svg>")
(OUT/"latency.svg").write_text("".join(svg))

# ---------- chart 2: word errors by model, English vs Hindi ----------
DATA_ACC = [("base", "0.09 s, 0.2 GB", 7.2, 96.0), ("small", "0.27 s, 0.4 GB", 3.9, 37.1), ("large-v3-turbo", "1.2 s, 0.8 GB", 1.0, 14.5)]
W, H = 760, 400; PX0, PX1, PY0, PY1 = 70, 730, 110, 300; sy = lambda v: PY1 - (PY1-PY0)*v/100
svg = [head(W, H, "Speech-to-text word errors by model", "Grouped bars: base 7 percent English and 96 percent Hindi, small 4 and 37, large 1 and 14.5."),
       text(28, 38, "How well does it understand you?", 20, INK, 700), text(28, 60, "Word errors on my own voice, 20 sentences per language (lower is better).", 13, MUTED),
       legend([(BLUE, "English"), (ORANGE, "Hindi")], 28, 90)]
for v in (0, 25, 50, 75, 100): svg.append(f'<line x1="{PX0}" y1="{sy(v)}" x2="{PX1}" y2="{sy(v)}" stroke="{GRID}" stroke-width="1"/>' + text(PX0-10, sy(v)+4, f"{v}%", 11.5, MUTED, anchor="end"))
gw = (PX1-PX0)/len(DATA_ACC)
for i, (name, sub, en, hi) in enumerate(DATA_ACC):
    cx = PX0 + gw*(i+0.5)
    for j, (val, col) in enumerate(((en, BLUE), (hi, ORANGE))):
        bx = cx - 50 + j*52; h = max(PY1-sy(val), 2)
        svg.append(f'<path d="M{bx},{PY1} V{PY1-h+4} Q{bx},{PY1-h} {bx+4},{PY1-h} H{bx+44} Q{bx+48},{PY1-h} {bx+48},{PY1-h+4} V{PY1} Z" fill="{col}"/>' + text(bx+24, PY1-h-7, f"{val:g}%", 13, INK, 700, "middle"))
    svg.append(text(cx, 324, name, 14, INK, 600, "middle") + text(cx, 342, sub, 11.5, MUTED, anchor="middle"))
svg.append(text(28, 376, "English is fine on small models; Hindi needs the large one (or a cloud service). Not measured on a Raspberry Pi yet: base or small should fit, large-v3-turbo likely not.", 11.5, MUTED)); svg.append("</svg>")
(OUT/"accuracy.svg").write_text("".join(svg)); print("wrote", [p.name for p in OUT.glob("*.svg")])

# ---------- chart 3: speech-to-text rebuilt 21 Dec (auto language mode, 40 real test clips) ----------
DATA_FIX = [("English", 6.0, 3.5), ("Hindi", 21.9, 7.9)]   # word errors %, before -> after (STATUS.md, 21 Dec evening)
W, H = 760, 360; PX0, PX1, PY0, PY1 = 70, 730, 110, 270; MAXV = 25; sy = lambda v: PY1 - (PY1-PY0)*v/MAXV
svg = [head(W, H, "Word errors before and after the 21 Dec speech-to-text rebuild", "English 6.0 to 3.5 percent, Hindi 21.9 to 7.9 percent."),
       text(28, 38, "Did the speech-to-text rebuild help?", 20, INK, 700), text(28, 60, "Auto language mode, word errors on 40 real test clips, 20 per language (lower is better).", 13, MUTED),
       legend([(WAIT, "Before (19 Dec)"), (BLUE, "After (21 Dec)")], 28, 90)]
for v in (0, 5, 10, 15, 20, 25): svg.append(f'<line x1="{PX0}" y1="{sy(v)}" x2="{PX1}" y2="{sy(v)}" stroke="{GRID}" stroke-width="1"/>' + text(PX0-10, sy(v)+4, f"{v}%", 11.5, MUTED, anchor="end"))
gw = (PX1-PX0)/len(DATA_FIX)
for i, (name, before, after) in enumerate(DATA_FIX):
    cx = PX0 + gw*(i+0.5)
    for j, (val, col) in enumerate(((before, WAIT), (after, BLUE))):
        bx = cx - 50 + j*52; h = max(PY1-sy(val), 2)
        svg.append(f'<path d="M{bx},{PY1} V{PY1-h+4} Q{bx},{PY1-h} {bx+4},{PY1-h} H{bx+44} Q{bx+48},{PY1-h} {bx+48},{PY1-h+4} V{PY1} Z" fill="{col}"/>' + text(bx+24, PY1-h-7, f"{val:g}%", 13, INK, 700, "middle"))
    svg.append(text(cx, 294, name, 14, INK, 600, "middle"))
svg.append(text(28, 330, "Language picked right on 20/20 English and 20/20 Hindi clean clips; on 18 real live clips 14/18. Small test set, laptop mic is noisier.", 11.5, MUTED)); svg.append("</svg>")
(OUT/"stt_rebuild.svg").write_text("".join(svg)); print("wrote", [p.name for p in OUT.glob("*.svg")])
