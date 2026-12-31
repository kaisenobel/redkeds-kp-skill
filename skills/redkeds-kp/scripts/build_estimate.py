#!/usr/bin/env python3
"""Собирает смету REDKEDS (xlsx с формулами) из JSON и печатает таблицу для КП."""
import argparse
import re

from common import ROOT, calculate, load_json, load_settings, money

RED, GREY, MID, LIGHT = "E00000", "CCCCCC", "B7B7B7", "EFEFEF"
RUB = '#,##0.00" руб."'


class F(str):
    """Формула. Обычные строки из JSON формулами не становятся, даже если начинаются с «=»."""


def sheet_name(st, i, used):
    name = re.sub(r"[\[\]:*?/\\']", " ", st.get("sheet") or f"Этап {i}").strip()[:31]
    if name in used:
        name = f"{name[:27]} ({i})"
    used.add(name)
    return name


def build(est, calc, settings, out):
    from openpyxl import Workbook
    from openpyxl.drawing.image import Image
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = Workbook()

    def put(ws, ref, value, bold=False, fill=None, color="000000", fmt=None, right=False):
        c = ws[ref]
        c.value = str(value) if isinstance(value, F) else value
        if isinstance(value, str) and value.startswith("=") and not isinstance(value, F):
            c.data_type = "s"
        c.font = Font(name="Arial", size=10, bold=bold, color=color)
        c.alignment = Alignment(wrap_text=True, vertical="top", horizontal="right" if right else None)
        if fill:
            c.fill = PatternFill("solid", fgColor=fill)
        if fmt:
            c.number_format = fmt

    def band(ws, row, fill):
        for col in "BCDE":
            ws[f"{col}{row}"].fill = PatternFill("solid", fgColor=fill)

    def head(ws):
        ws.sheet_view.showGridLines = False
        for col, w in {"A": 4, "B": 78, "C": 18, "D": 12, "E": 22}.items():
            ws.column_dimensions[col].width = w
        put(ws, "B3", "Protocol agreement of contractual cost / cost estimate")
        put(ws, "B4", "Протокол согласования договорной цены / Смета")
        logo = ROOT / "assets" / "logo.png"
        if logo.exists():
            im = Image(str(logo))
            im.width, im.height = 223, 36
            ws.add_image(im, "D3")
        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToHeight = 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True

    main = wb.active
    main.title = "Итого"
    head(main)
    put(main, "B6", f"Клиент: {est['client']}", bold=True)
    put(main, "B7", f"Проект: {est['project']}")
    put(main, "B9", f"Менеджер клиента: {est.get('client_manager', '')}")
    put(main, "B10", f"Менеджер агентства: {est.get('agency_manager') or settings.get('contact', {}).get('name', '')}")
    for col, t in zip("BCDE", ("Наименование работ", "Срок", "Часы", "Стоимость")):
        put(main, f"{col}11", t, color="FFFFFF", fill=RED, right=col in "DE")

    rates_row = {}
    used, sheets = {"Итого", "Ставки"}, []
    for i, st in enumerate(calc["stages"], 1):
        sheets.append(wb.create_sheet(sheet_name(st, i, used)))
    rs = wb.create_sheet("Ставки")
    head(rs)
    put(rs, "B6", "Специалист", color="FFFFFF", fill=RED)
    put(rs, "C6", "Ставка, руб./час", color="FFFFFF", fill=RED)
    roles_used = {r[0] for s in calc["stages"] for r in s["roles"]}
    for n, (role, rate) in enumerate(((k, v) for k, v in settings["rates"].items() if k in roles_used), 7):
        put(rs, f"B{n}", role)
        put(rs, f"C{n}", rate, fmt=RUB)
        rates_row[role] = n

    first = 12
    vat_row = first + len(calc["stages"]) + 2
    for i, (st, ws) in enumerate(zip(calc["stages"], sheets)):
        head(ws)
        for r, src in ((6, 6), (7, 7), (9, 9), (10, 10)):
            put(ws, f"B{r}", F(f"='Итого'!B{src}"), bold=r == 6)
        for col, t in zip("BCDE", ("Наименование услуги", "Ставка", "Часы, шт.", "Стоимость")):
            put(ws, f"{col}12", t, color="FFFFFF", fill=RED, right=col in "CDE")
        band(ws, 13, MID)
        band(ws, 14, LIGHT)
        put(ws, "B13", st["title"], bold=True, fill=MID)
        scope = ";\n".join(f"— {x}" for x in st.get("scope", []))
        text = scope + (".\n\n" if scope else "") + (f"Результат: {st['result']}." if st.get("result") else "")
        put(ws, "B14", text, fill=LIGHT)
        put(ws, "D14", st.get("duration", ""), fill=LIGHT)
        # Excel не подбирает высоту сам, считаем строки
        ws.row_dimensions[14].height = 14 * max(2, sum(1 + len(p) // 82 for p in text.split("\n"))) + 6
        row = 15
        for name, _, hours in st["roles"]:
            put(ws, f"B{row}", F(f"='Ставки'!B{rates_row[name]}"))
            put(ws, f"C{row}", F(f"='Ставки'!C{rates_row[name]}"), fmt=RUB)
            put(ws, f"D{row}", hours)
            put(ws, f"E{row}", F(f"=C{row}*D{row}"), fmt=RUB)
            row += 1
        last_role = row - 1
        for name, price, qty in st["costs"]:
            put(ws, f"B{row}", name)
            put(ws, f"C{row}", price, fmt=RUB)
            put(ws, f"D{row}", qty)
            put(ws, f"E{row}", F(f"=C{row}*D{row}"), fmt=RUB)
            row += 1
        put(ws, "E13", F(f"=SUM(E15:E{row - 1})"), bold=True, fill=MID, fmt=RUB)
        put(ws, f"B{row}", "Итого часов:", bold=True)
        put(ws, f"D{row}", F(f"=SUM(D15:D{last_role})") if st["roles"] else 0, bold=True)
        for r, label, f in ((row + 1, "Итого (до НДС):", F("=E13")),
                            (row + 2, "Итого (с учётом НДС):", F(f"=E{row + 1}*(1+'Итого'!$E${vat_row})"))):
            band(ws, r, GREY)
            put(ws, f"B{r}", label, bold=True, fill=GREY)
            put(ws, f"E{r}", f, bold=True, fill=GREY, fmt=RUB)
        m = first + i
        put(main, f"B{m}", st["title"], bold=True)
        put(main, f"C{m}", st.get("duration", ""))
        put(main, f"D{m}", F(f"='{ws.title}'!D{row}"))
        put(main, f"E{m}", F(f"='{ws.title}'!E13"), fmt=RUB)

    end = first + len(calc["stages"]) - 1
    t = end + 1
    for r, label, f in ((t, "Итого (до НДС):", F(f"=SUM(E{first}:E{end})")),
                        (t + 1, "НДС:", F(f"=E{t}*E{vat_row}")),
                        (t + 3, "Итого (с учётом НДС):", F(f"=E{t}+E{t + 1}"))):
        band(main, r, GREY)
        put(main, f"B{r}", label, bold=True, fill=GREY)
        put(main, f"E{r}", f, bold=True, fill=GREY, fmt=RUB)
    put(main, f"C{t}", est.get("duration", ""), bold=True, fill=GREY)
    put(main, f"D{t}", F(f"=SUM(D{first}:D{end})"), bold=True, fill=GREY)
    put(main, f"B{vat_row}", "Ставка НДС")
    put(main, f"E{vat_row}", calc["vat"], color="0000FF", fmt="0%")
    terms = [f"Стоимость актуальна на {est['date']} и в течение следующего месяца"] if est.get("date") else []
    for n, x in enumerate(terms + est.get("terms", []), t + 5):
        put(main, f"B{n}", f"— {x}")
        main.row_dimensions[n].height = 14 * (1 + len(x) // 82) + 2
    wb.save(out)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("estimate")
    p.add_argument("-o", "--out", default="estimate.xlsx")
    p.add_argument("--settings")
    p.add_argument("--dry-run", action="store_true", help="только посчитать, без xlsx")
    a = p.parse_args()
    est, settings = load_json(a.estimate), load_settings(a.settings)
    calc = calculate(est, settings)
    print("| Работы | Срок | Стоимость, ₽ |\n| --- | --- | --- |")
    for s in calc["stages"]:
        print(f"| {s['title']} | {s.get('duration', '')} | {money(s['total'])} |")
    print(f"| **Итого без НДС** | {est.get('duration', '')} | **{money(calc['net'])}** |")
    print(f"| НДС {calc['vat'] * 100:g}% | | {money(calc['vat_sum'])} |")
    print(f"| **Итого с НДС** | | **{money(calc['gross'])}** |")
    print(f"\nЧасов: {sum(s['hours'] for s in calc['stages']):g}")
    if not a.dry_run:
        build(est, calc, settings, a.out)
        print(f"Смета: {a.out}")


if __name__ == "__main__":
    main()
