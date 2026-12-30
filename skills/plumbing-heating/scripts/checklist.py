"""The printed list of what is still to measure, ask and decide, with room for handwritten answers.

    python <skill>/scripts/checklist.py houses/<house>/to_check.<lang>.yaml      # -> plans/to_check.html

The YAML is the printed copy, in the owner's language, of the house's TO_CHECK.md; change both together. Format:

    title: ...
    subtitle: ...
    question: Question            # the two column heads
    answer: Answer
    pages:                        # one entry per printed page
      - - {title: "1. Measure", ask: ["**Window F1:** sill height?", ...], note: optional small text}
        - {title: "Tell the builder", tell: ["**Radiators:** ...", ...]}
"""
import html
import re
import sys
from pathlib import Path

import yaml

CSS = """
@page { size: A4 portrait; margin: 11mm 12mm; }
body { font: 11.5pt/1.32 Helvetica, Arial, sans-serif; color: #111; margin: 0; }
h1 { font-size: 18pt; margin: 0 0 1mm; } .sub { font-size: 10pt; color: #333; margin: 0 0 4mm; }
h2 { font-size: 14pt; margin: 0 0 1.5mm; } .gap { margin-top: 7mm; }
section { break-before: page; } section.first { break-before: auto; }
table { width: 100%; border-collapse: collapse; table-layout: fixed; }
tr { break-inside: avoid; } th { font-size: 9.5pt; text-align: left; font-weight: normal; color: #333; padding: 0 1.5mm 1mm; }
td { border-top: 0.25mm solid #999; padding: 1.8mm 1.5mm; vertical-align: top; }
.b { width: 7mm; padding-left: 0; } .a { width: 62mm; } td.a { border-left: 0.25mm solid #ccc; }
u { display: block; width: 4.5mm; height: 4.5mm; border: 0.35mm solid #111; text-decoration: none; }
ul { margin: 1mm 0 0; padding-left: 5mm; } li { margin-bottom: 1mm; }
section:not(.first) td { height: 10mm; padding: 1.2mm 1.5mm; }
"""


def rich(s):
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(s, quote=False))


def block(b, d, gap):
    out = [f'<h2{" class=gap" if gap else ""}>{rich(b["title"])}</h2>']
    if b.get("ask"):
        out.append(f'<table><tr><th class=b></th><th>{rich(d["question"])}</th><th class=a>{rich(d["answer"])}</th></tr>')
        out += [f"<tr><td class=b><u></u></td><td>{rich(q)}</td><td class=a></td></tr>" for q in b["ask"]]
        out.append("</table>")
    if b.get("tell"):
        out.append("<ul>" + "".join(f"<li>{rich(t)}</li>" for t in b["tell"]) + "</ul>")
    if b.get("note"):
        out.append(f'<p class="sub" style="margin: 2mm 0 0">{rich(b["note"])}</p>')
    return "\n".join(out)


def main():
    src = Path(sys.argv[1])
    d = yaml.safe_load(src.read_text(encoding="utf-8"))
    body = []
    for i, page in enumerate(d["pages"]):
        head = f'<h1>{rich(d["title"])}</h1>\n<p class="sub">{rich(d["subtitle"])}</p>\n' if i == 0 else ""
        blocks = "\n".join(block(b, d, gap=j > 0) for j, b in enumerate(page))
        body.append(f'<section{" class=first" if i == 0 else ""}>{head}{blocks}</section>')
    lang = src.suffixes[0].strip(".") if len(src.suffixes) > 1 else "en"
    out = src.parent / "plans" / "to_check.html"
    out.write_text(f'<!DOCTYPE html>\n<html lang="{lang}"><head><meta charset="utf-8"><title>{html.escape(d["title"])}</title>'
                   f'<style>{CSS}</style></head><body>\n' + "\n".join(body) + "\n</body></html>\n", encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
