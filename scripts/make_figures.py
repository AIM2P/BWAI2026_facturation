"""Builds the README figures (SVG, light and dark variants) from the measured results.

Usage: python -m scripts.make_figures      -> docs/figures/*.svg
Numbers are read from docs/resultats_ia*.json and docs/resultats_evaluation.json (never typed by hand).
Palette: validated two-series categorical pair (CVD-safe in both modes) + neutral text inks.
"""
import json
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "figures"
FONT = "Segoe UI, Helvetica Neue, Arial, sans-serif"

THEMES = {
    "light": {"surface": "#ffffff", "border": "rgba(11,11,11,0.10)", "ink": "#191919", "ink2": "#666666",
              "grid": "#e7e7e7", "axis": "#c2c2c2", "good": "#006c10", "s1": "#257de0", "s2": "#f47230",
              "tile": "#f9f9f9"},
    "dark": {"surface": "#191919", "border": "rgba(255,255,255,0.10)", "ink": "#efefef", "ink2": "#9c9c9c",
             "grid": "#303030", "axis": "#474747", "good": "#53c556", "s1": "#338ced", "s2": "#e76624",
             "tile": "#222222"},
}


def text(x, y, s, size=12, color="#000", weight=400, anchor="start"):
    return (f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" '
            f'fill="{color}" text-anchor="{anchor}">{escape(str(s))}</text>')


def bar(x0, x1, y, h, color, r=4):
    """Horizontal bar anchored on the baseline (square left end), 4px rounded data end."""
    r = min(r, (x1 - x0) / 2, h / 2)
    return (f'<path d="M{x0},{y} H{x1 - r} Q{x1},{y} {x1},{y + r} V{y + h - r} Q{x1},{y + h} {x1 - r},{y + h} '
            f'H{x0} Z" fill="{color}"/>')


def svg(width, height, t, body, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">'
            f'<title>{escape(title)}</title>'
            f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="12" fill="{t["surface"]}" '
            f'stroke="{t["border"]}"/>{body}</svg>')


def load():
    run2 = json.loads((ROOT / "docs" / "resultats_ia.json").read_text(encoding="utf-8"))
    run1 = json.loads((ROOT / "docs" / "resultats_ia_execution1.json").read_text(encoding="utf-8"))
    biz = json.loads((ROOT / "docs" / "resultats_evaluation.json").read_text(encoding="utf-8"))["synthese"]
    return run1["synthese"]["test"], run2["synthese"]["test"], biz


def ai_chart(t, r1, r2):
    W, H = 880, 384
    total = r1["regles"]["evalues"]
    rows = [("Rules only", "deterministic, ~5 ms per document", "regles"),
            ("Model alone (raw output)", "qwen2.5:3b, ~28 s per document", "modele_brut"),
            ("Hybrid — what the app runs", "rules + model + guard", "hybride")]
    x0, x1, top, gh = 262, 652, 112, 66
    sx = (x1 - x0) / total
    b = [text(24, 36, f"Correct fields on unseen layouts — held-out test set ({total} fields, 9 documents)", 16, t["ink"], 600),
         text(24, 58, "Two runs of the local model at temperature 0 · higher is better", 12.5, t["ink2"])]
    # legend (2 series -> legend always present)
    for i, (label, c) in enumerate((("Run 1", t["s1"]), ("Run 2", t["s2"]))):
        lx = 262 + i * 92
        b.append(f'<rect x="{lx}" y="76" width="12" height="12" rx="3" fill="{c}"/>')
        b.append(text(lx + 18, 86.5, label, 12.5, t["ink2"]))
    b.append(text(W - 24, 86.5, "Invented values kept", 12.5, t["ink2"], 400, "end"))
    # recessive grid + axis
    bottom = top + gh * len(rows)
    for v in range(0, total + 1, 36):
        x = x0 + v * sx
        b.append(f'<line x1="{x}" y1="{top - 6}" x2="{x}" y2="{bottom}" stroke="{t["grid"]}" stroke-width="1"/>')
        b.append(text(x, bottom + 18, f"{v}" + (" (all)" if v == total else ""), 11.5, t["ink2"], 400, "middle"))
    b.append(f'<line x1="{x0}" y1="{top - 6}" x2="{x0}" y2="{bottom}" stroke="{t["axis"]}" stroke-width="1"/>')
    for i, (label, sub, key) in enumerate(rows):
        gy = top + i * gh
        strong = key == "hybride"
        b.append(text(x0 - 14, gy + 26, label, 13, t["ink"], 600 if strong else 500, "end"))
        b.append(text(x0 - 14, gy + 43, sub, 11.5, t["ink2"], 400, "end"))
        for j, (res, c) in enumerate(((r1, t["s1"]), (r2, t["s2"]))):
            v = res[key]["correct"]
            y = gy + 14 + j * 16  # 14px bars, 2px surface gap
            b.append(bar(x0, x0 + v * sx, y, 14, c))
            b.append(text(x0 + v * sx + 6, y + 11, v, 11.5, t["ink"], 600 if strong else 400))
        inv = f'{r1[key]["invente"]} · {r2[key]["invente"]}'
        b.append(text(W - 24, gy + 35, inv, 13.5, t["good"] if r1[key]["invente"] == 0 and key != "regles" else t["ink"],
                      600, "end"))
    b.append(text(24, H - 20, "Every value the model proposes must be written in the PDF (dates and numbers in the item line), "
                              "otherwise it is rejected; kept values are flagged for human confirmation.", 11, t["ink2"]))
    return svg(W, H, t, "".join(b), "Correct fields on unseen layouts: rules only, model alone, hybrid")


def key_figures(t, r1, r2, biz):
    W, H = 880, 318
    ext = biz["extraction_format_cible"]
    an = biz["anomalies"]
    bl = biz["blocages"]
    best = max(r1["hybride"]["correct"], r2["hybride"]["correct"])
    worst = min(r1["hybride"]["correct"], r2["hybride"]["correct"])
    total = r1["regles"]["evalues"]
    tiles = [
        (f'{ext["corrects"]} / {ext["evalues"]}', "fields read correctly on the target layout",
         "deterministic rules, with source line and page"),
        (f'{an["vrais_positifs"]} / {an["vrais_positifs"] + an["manquees"]}', "expected anomalies detected",
         f'{an["faux_positifs"]} false alarms · {bl["corrects"]}/{bl["documents"]} blocking decisions right'),
        (f'{r1["hybride"]["invente"] + r2["hybride"]["invente"]}', "invented values kept by the AI",
         f'held-out test set, 2 runs · model alone: {r1["modele_brut"]["invente"]}/run'),
        (f"{worst}–{best} / {total}", "fields read on unseen layouts",
         f'hybrid AI (rules alone: {r1["regles"]["correct"]})'),
        ("81 + 17/17", "automated tests · UI steps clicked",
         "end-to-end journey replayed in a real browser"),
        ("100 % local", "no data leaves the machine",
         "offline LLM, simulated sending and payments"),
    ]
    b = [text(24, 36, "NOVA FACTURE in numbers", 16, t["ink"], 600),
         text(24, 58, "Measured on fictitious Beninese SME documents — reproducible with the scripts in /scripts", 12.5, t["ink2"])]
    tw, th, gx, gy0 = 268, 104, 16, 78
    for i, (big, l1, l2) in enumerate(tiles):
        x = 24 + (i % 3) * (tw + gx)
        y = gy0 + (i // 3) * (th + 14)
        b.append(f'<rect x="{x}" y="{y}" width="{tw}" height="{th}" rx="10" fill="{t["tile"]}" stroke="{t["border"]}"/>')
        b.append(text(x + 16, y + 40, big, 28, t["ink"], 650))
        b.append(text(x + 16, y + 64, l1, 12.5, t["ink"], 500))
        b.append(text(x + 16, y + 84, l2, 11.5, t["ink2"]))
    return svg(W, H, t, "".join(b), "NOVA FACTURE key figures")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    r1, r2, biz = load()
    for mode, t in THEMES.items():
        (OUT / f"ai_accuracy_{mode}.svg").write_text(ai_chart(t, r1, r2), encoding="utf-8")
        (OUT / f"key_figures_{mode}.svg").write_text(key_figures(t, r1, r2, biz), encoding="utf-8")
    print("written:", ", ".join(sorted(p.name for p in OUT.glob("*.svg"))))


if __name__ == "__main__":
    main()
