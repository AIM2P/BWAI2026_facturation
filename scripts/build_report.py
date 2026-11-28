"""Construit docs/RAPPORT.pdf à partir de docs/RAPPORT.md (Markdown -> HTML -> PDF via Microsoft Edge headless).

Usage (Windows) : python -m scripts.build_report
Prérequis : pip install markdown ; Microsoft Edge installé (présent par défaut sous Windows 11).
"""
import subprocess
import tempfile
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
EDGE_CANDIDATES = [Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
                   Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe")]

CSS = """
@page { size: A4; margin: 13mm 15mm 13mm 15mm; }
body { font-family: 'Segoe UI', Arial, sans-serif; font-size: 9.2pt; line-height: 1.33; color: #1b2a41; }
h1 { font-size: 18pt; color: #12304f; margin: 0 0 4px; }
h2 { font-size: 12.5pt; color: #1f7f84; border-bottom: 1.5px solid #cfe3e4; padding-bottom: 2px; margin: 14px 0 6px; }
p { margin: 5px 0; }
ul, ol { margin: 4px 0 6px 18px; padding: 0; } li { margin: 2px 0; }
blockquote { margin: 8px 0; padding: 6px 10px; background: #f0f7f7; border-left: 3px solid #1f7f84; font-size: 9.5pt; }
blockquote p { margin: 2px 0; }
table { border-collapse: collapse; width: 100%; margin: 6px 0 8px; font-size: 8.8pt; page-break-inside: avoid; }
th, td { border: 1px solid #d6dee9; padding: 3px 6px; vertical-align: top; text-align: left; }
th { background: #eef2f8; }
code { font-family: Consolas, monospace; font-size: 8.8pt; background: #f1f4f8; padding: 0 2px; border-radius: 2px; }
table.fig { width: 84%; margin: 6px auto 0; }
table.fig, table.fig td { border: none; padding: 0 4px; vertical-align: top; }
table.fig img { width: 100%; border: 1px solid #d6dee9; }
img.w80 { display: block; width: 64%; margin: 8px auto 0; border: 1px solid #d6dee9; }
img.w50 { display: block; width: 50%; margin: 6px auto 0; border: 1px solid #d6dee9; }
table.fig2 { width: 100%; margin: 6px auto 0; } table.fig2, table.fig2 td { border: none; padding: 0 4px; vertical-align: top; }
table.fig2 img { width: 100%; border: 1px solid #d6dee9; }
.figure { break-inside: avoid; page-break-inside: avoid; }
p.caption { font-size: 8.5pt; color: #4a5d78; font-style: italic; margin: 3px 4% 10px; }
hr { border: none; page-break-after: always; }
"""


def main():
    md_text = (DOCS / "RAPPORT.md").read_text(encoding="utf-8")
    body = markdown.markdown(md_text, extensions=["tables", "sane_lists"])
    html = f"<!doctype html><html lang='fr'><head><meta charset='utf-8'><title>Rapport NOVA FACTURE</title>" \
           f"<style>{CSS}</style></head><body>{body}</body></html>"
    html_path = DOCS / "RAPPORT.html"  # à côté des captures pour que les chemins relatifs fonctionnent
    html_path.write_text(html, encoding="utf-8")
    edge = next((p for p in EDGE_CANDIDATES if p.exists()), None)
    if edge is None:
        print("Edge introuvable : ouvrez docs/RAPPORT.html dans un navigateur et imprimez en PDF.")
        return
    pdf = DOCS / "RAPPORT.pdf"
    with tempfile.TemporaryDirectory() as profile:
        subprocess.run([str(edge), "--headless=new", "--disable-gpu", f"--user-data-dir={profile}",
                        "--no-pdf-header-footer", f"--print-to-pdf={pdf}", html_path.as_uri()],
                       check=True, timeout=120, capture_output=True)
    print("écrit", pdf)


if __name__ == "__main__":
    main()
