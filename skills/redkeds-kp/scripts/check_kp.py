#!/usr/bin/env python3
"""Проверяет текст КП: разделы, незаполненные поля, суммы, совпадение со сметой."""
import argparse
import re
import sys
from pathlib import Path

from common import calculate, load_json, load_settings, money

SECTIONS = ["Подход к работе", "Какие у нас есть задачи", "Этапы работ", "Как мы будем работать",
            "Стоимость работ", "Тайминг", "Про нас", "Кто будет работать", "Контакты"]
NEED = {"условия оплаты": r"оплат", "исключения («не входит»)": r"не вход|не включ",
        "НДС": r"НДС", "раунды правок": r"правок|раунд|итерац", "срок действия цены": r"актуальн|действ"}
MONEY = re.compile(r"^\D{0,3}(\d{1,3}(?:[ \u00a0\u202f]\d{3})+|\d+)(?:,(\d{1,2}))?\s*(?:₽|руб\.?|р\.)?$")


def parse_money(cell):
    m = MONEY.match(re.sub(r"[*_]", "", cell).strip())
    if not m:
        return None
    return int(re.sub(r"\D", "", m[1])) + (int(m[2].ljust(2, "0")) / 100 if m[2] else 0)


def price_tables(text):
    """Таблицы со столбцом стоимости: список строк (название, сумма)."""
    for block in re.findall(r"(?:^\|.*\n?)+", text, re.M):
        rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in block.strip().split("\n")]
        col = next((i for i, h in enumerate(rows[0]) if "тоимость" in h), None)
        if col is not None:
            yield [(re.sub(r"[*_]", "", r[0]), parse_money(r[col]) if col < len(r) else None) for r in rows[2:]]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("kp")
    p.add_argument("--estimate", help="JSON сметы для сверки сумм")
    p.add_argument("--settings")
    a = p.parse_args()
    text = Path(a.kp).read_text(encoding="utf-8")
    errors, warns = [], []

    heads = [h.lower() for h in re.findall(r"^#+\s*(.+)$", text, re.M)]
    for s in SECTIONS:
        if not any(s.lower() in h for h in heads):
            warns.append(f"нет раздела «{s}»")
    for f in sorted(set(re.findall(r"\{\{.*?\}\}", text))):
        errors.append(f"не заполнено поле {f}")
    for name, rx in NEED.items():
        if not re.search(rx, text, re.I):
            errors.append(f"не указано: {name}")
    for ch in sorted({c for c in text if ord(c) > 0xFFFF}):
        errors.append(f"эмодзи {ch} сломается при импорте в Google Docs, замените на ⭐️ ✌️ ☀️ или уберите")
    for m in re.findall(r"\b\d+ (?:лет|года?) (?:на рынке|опыта)|(?:уже|плечами) \d+ лет", text):
        warns.append(f"«{m}» устареет: пишите «с 2005 года»")
    for w in ("уникальн", "инновационн", "под ключ", "комплексный подход", "синерги"):
        if re.search(w, text, re.I):
            warns.append(f"штамп «{w}…»")

    tables, nets = list(price_tables(text)), []
    if not tables:
        errors.append("нет таблицы стоимости")
    for t in tables:
        run, net, vat, items = 0, None, None, 0
        for name, val in t:
            low = name.lower()
            if val is None:
                errors.append(f"в таблице стоимости не читается сумма: «{name}»")
            elif low.startswith("итого") and re.search(r"с (уч[её]том )?ндс", low):
                if net is not None and vat is not None and abs(net + vat - val) > 1:
                    errors.append(f"«{name}» {money(val)}, а должно быть {money(net + vat)}")
            elif low.startswith("итого"):
                net = val
                nets.append(val)
                if items and abs(run - val) > 1:
                    errors.append(f"«{name}» {money(val)}, а сумма строк {money(run)}")
            elif low.startswith("ндс"):
                vat = val
                rate = re.search(r"(\d+)\s*%", name)
                if net and rate and abs(net * int(rate[1]) / 100 - val) > 1:
                    errors.append(f"«{name}» {money(val)}, а должно быть {money(net * int(rate[1]) / 100)}")
            else:
                run += val
                items += 1
        if net is None:
            warns.append("в таблице стоимости нет строки «Итого без НДС»")

    if a.estimate:
        calc = calculate(load_json(a.estimate), load_settings(a.settings))
        if not any(abs(n - calc["net"]) <= 1 for n in nets + [sum(nets)]):
            errors.append(f"итог в КП не совпадает со сметой: по смете {money(calc['net'])} без НДС")
        in_kp = [v for t in tables for _, v in t if v is not None]
        for s in calc["stages"]:
            if not any(abs(v - s["total"]) <= 1 for v in in_kp):
                warns.append(f"в КП нет суммы этапа «{s['title']}»: {money(s['total'])}")

    for e in errors:
        print("ОШИБКА:", e)
    for w in warns:
        print("Проверьте:", w)
    print(f"Ошибок: {len(errors)}, предупреждений: {len(warns)}")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
