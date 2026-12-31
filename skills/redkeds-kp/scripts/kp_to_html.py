#!/usr/bin/env python3
"""Переводит КП из Markdown в HTML с логотипом для импорта в Google Docs."""
import argparse
import base64
import html
import re
from pathlib import Path

from common import ROOT


def inline(s):
    s = html.escape(s, quote=True)
    s = re.sub(r"\[([^\]]+)\]\((https?://[^\s)]+)\)", r'<a href="\2">\1</a>', s)
    s = re.sub(r'(?<!["\w/>])(https?://[^\s<]+)', r'<a href="\1">\1</a>', s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<!\*)\*([^*\s][^*]*)\*", r"<i>\1</i>", s)
    return s.replace("&lt;br&gt;", "<br>")


def convert(md):
    out, i, lines = [], 0, md.replace("\r\n", "\n").split("\n")
    item = re.compile(r"\s*(?:[-*]|(\d+)[.)])\s+(.*)")
    while i < len(lines):
        l = lines[i]
        h = re.match(r"(#{1,4})\s+(.*)", l)
        if not l.strip() or re.fullmatch(r"\s*-{3,}\s*", l):
            i += 1
        elif h:
            out.append(f"<h{len(h[1])}>{inline(h[2])}</h{len(h[1])}>")
            i += 1
        elif l.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            out.append('<table border="1" cellpadding="6" style="border-collapse:collapse">')
            for n, r in enumerate(rows):
                if n == 1 and all(re.fullmatch(r":?-+:?", c) for c in r):
                    continue
                cells = (f"<td><b>{inline(c)}</b></td>" if n == 0 else f"<td>{inline(c)}</td>" for c in r)
                out.append("<tr>" + "".join(cells) + "</tr>")
            out.append("</table>")
        elif item.match(l):
            tag = "ol" if item.match(l)[1] else "ul"
            out.append(f"<{tag}>")
            while i < len(lines) and item.match(lines[i]):
                out.append(f"<li>{inline(item.match(lines[i])[2])}</li>")
                i += 1
            out.append(f"</{tag}>")
        else:
            para = [inline(l.strip())]
            i += 1
            while i < len(lines) and lines[i].strip() and not re.match(r"#|\|", lines[i]) and not item.match(lines[i]):
                para.append(inline(lines[i].strip()))
                i += 1
            out.append("<p>" + "<br>".join(para) + "</p>")
    return re.sub(r"<(h\d)>", r"<\1 style=\"font-family:Arial,sans-serif\">", "\n".join(out))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("kp")
    p.add_argument("-o", "--out", default="kp.html")
    a = p.parse_args()
    logo = ROOT / "assets" / "logo.png"
    img = ""
    if logo.exists():
        data = base64.b64encode(logo.read_bytes()).decode()
        img = f'<p><img src="data:image/png;base64,{data}" width="223" height="36" alt="REDKEDS"></p>\n'
    body = convert(Path(a.kp).read_text(encoding="utf-8"))
    Path(a.out).write_text('<!doctype html><html lang="ru"><head><meta charset="utf-8"><title>КП REDKEDS</title></head>'
                           f'<body style="font-family:Arial,sans-serif">\n{img}{body}\n</body></html>\n', encoding="utf-8")
    print(f"Готово: {a.out}")


if __name__ == "__main__":
    main()
