"""Общее для скриптов: настройки и расчёт сметы."""
import difflib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def fail(msg):
    sys.exit("Ошибка: " + msg)


def load_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        fail(f"нет файла {path}")
    except json.JSONDecodeError as e:
        fail(f"{path}: неверный JSON, строка {e.lineno}: {e.msg}")


def load_settings(explicit=None):
    env = os.environ.get("REDKEDS_KP_SETTINGS")
    if explicit or env:
        return load_json(explicit or env)
    for p in (ROOT / "local" / "settings.json", Path.home() / ".redkeds-kp" / "settings.json"):
        if p.exists():
            return load_json(p)
    fail("не найден settings.json со ставками. Скопируйте local/settings.example.json "
         "в local/settings.json и заполните")


def norm(s):
    return " ".join(s.lower().replace("ё", "е").replace("-", " ").split())


def calculate(est, settings):
    """Возвращает этапы с расшифровкой ролей и итоги в рублях."""
    rates = {norm(k): (k, v) for k, v in settings.get("rates", {}).items()}
    stages = []
    for st in est.get("stages") or fail("в смете нет этапов (stages)"):
        roles = []
        for role, hours in st.get("roles", {}).items():
            if norm(role) not in rates:
                near = difflib.get_close_matches(norm(role), rates, 3, 0.5)
                hint = ", ".join(rates[n][0] for n in near) or "похожих нет"
                fail(f"нет ставки для роли «{role}» ({st['title']}). Близкие: {hint}")
            name, rate = rates[norm(role)]
            roles.append((name, rate, hours))
        costs = [(c["name"], c["price"], c.get("qty", 1)) for c in st.get("costs", [])]
        if not roles and not costs:
            fail(f"в этапе «{st['title']}» нет ни ролей, ни расходов")
        total = sum(r * h for _, r, h in roles) + sum(p * q for _, p, q in costs)
        stages.append({**st, "roles": roles, "costs": costs, "total": total,
                       "hours": sum(h for *_, h in roles)})
    vat = est.get("vat", settings.get("vat"))
    if vat is None:
        fail("не указана ставка НДС (vat) ни в смете, ни в настройках")
    net = sum(s["total"] for s in stages)
    return {"stages": stages, "vat": vat, "net": net,
            "vat_sum": round(net * vat, 2), "gross": round(net * (1 + vat), 2)}


def money(x):
    s = f"{x:,.2f}" if round(x, 2) != int(x) else f"{int(x):,}"
    return s.replace(",", " ").replace(".", ",")
