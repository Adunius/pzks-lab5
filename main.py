"""Консольний інтерфейс ЛР 5 (ПЗКС): модель векторної системи.

    python main.py                          - інтерактивний режим (порожній рядок - вихід)
    python main.py "a+b*c-d"                - один вираз
    python main.py -f exprs.txt             - вирази з файлу (по одному в рядку)

Параметри системи (за замовчуванням: 2 суматори, 1 блок віднімання, 2 блоки множення-ділення):
    --add N  --sub N  --md N                - кількість пристроїв
    --t "+=1,-=1,*=2,/=4"                   - час виконання операцій (такти)
    --mode dynamic|tiers                    - стратегія керування
    --svg gantt.svg                         - зберегти діаграму Ганта (SVG)
    --sweep                                 - таблиця для різної кількості пристроїв
"""
import sys
from fractions import Fraction
from analyzer import mark_line
from pipeline import process
from ptree import op_text
from simplify import fmt_num
from vector_sim import (Config, simulate, validate, gantt_text, gantt_svg,
                        UnsupportedOp, KIND_TITLE, _f)


def parse_args(argv):
    cfg = Config()
    opts = {"mode": "dynamic", "svg": None, "sweep": False, "file": None, "expr": []}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--add":
            cfg.n_add = int(argv[i + 1]); i += 2
        elif a == "--sub":
            cfg.n_sub = int(argv[i + 1]); i += 2
        elif a == "--md":
            cfg.n_md = int(argv[i + 1]); i += 2
        elif a == "--t":
            for part in argv[i + 1].split(","):
                op, val = part.split("=")
                cfg.times[op.strip()] = Fraction(val.strip())
            i += 2
        elif a == "--mode":
            opts["mode"] = argv[i + 1]; i += 2
        elif a == "--svg":
            opts["svg"] = argv[i + 1]; i += 2
        elif a == "--sweep":
            opts["sweep"] = True; i += 1
        elif a == "-f":
            opts["file"] = argv[i + 1]; i += 2
        else:
            opts["expr"].append(a); i += 1
    return cfg, opts


def show(expr, cfg, mode="dynamic", svg=None, sweep=False):
    rep = process(expr)
    print(f"Вираз: {expr}")
    if rep.lab1_issues:
        print("Вираз некоректний (перевірка з ЛР 1):")
        for line in mark_line(rep._lab1):
            print(line)
        for n, i in enumerate(rep.lab1_issues, 1):
            print(f"{n:>2}. {i}")
        print()
        return None
    if rep.zero_div:
        print("Ділення на нуль - вираз неможливо виконати:")
        for n, (idx, term, den, what) in enumerate(rep.zero_div, 1):
            print(f"{n:>2}. доданок №{idx} «{term}»: {what}, фрагмент «{den}»")
        print()
        return None
    print(f"Спрощений вираз: {rep.simplified}")
    if rep.value is not None or not rep.tier_list:
        print("Обчислень немає: вираз зведено до константи або одного операнда.\n")
        return None
    try:
        s = simulate(rep, cfg, op_text, mode)
    except UnsupportedOp as e:
        print(f"Помилка: {e}. Система має лише суматори, блок віднімання та блоки множення-ділення.\n")
        return None
    validate(s)
    mode_title = "динамічне призначення" if mode == "dynamic" else "синхронно по ярусах"
    print(f"Система: {cfg.describe()}")
    print(f"Стратегія: {mode_title}")
    print(f"Операцій: {len(s.tasks)}, ярусів дерева (ЛР 2): {rep.stats['height']}\n")
    print("Розклад виконання:")
    print(f"  {'Операція':<26}{'Пристрій':<9}{'Початок':>8}{'Кінець':>8}")
    for t in sorted(s.tasks, key=lambda t: (t.start, t.unit.name)):
        print(f"  {t.name + ' = ' + t.text:<26}{t.unit.name:<9}{_f(t.start):>8}{_f(t.end):>8}")
    g = gantt_text(s)
    if g:
        print("\nДіаграма Ганта (кожна клітинка - один такт):")
        print(g)
    print("\nЗавантаження пристроїв:")
    for u in s.units:
        print(f"  {u.name:<5} зайнятий {_f(u.busy):>3} з {_f(s.Tp)} тактів  ({float(u.busy / s.Tp) * 100:5.1f}%)")
    other = "tiers" if mode == "dynamic" else "dynamic"
    s2 = simulate(rep, cfg, op_text, other)
    print("\nПоказники:")
    print(f"  T1 (один пристрій, послідовно) = {_f(s.T1)} тактів")
    print(f"  Tp (ця система)                = {_f(s.Tp)} тактів")
    print(f"  Критичний шлях (мінімум за необмежених пристроїв) = {_f(s.Tinf)} тактів")
    print(f"  Коефіцієнт прискорення S = T1/Tp = {float(s.speedup):.3f}")
    print(f"  Ефективність E = S/N = {float(s.speedup):.3f}/{cfg.n_units()} = {float(s.efficiency):.3f}")
    print(f"  Для порівняння ({'синхронно по ярусах' if other == 'tiers' else 'динамічне призначення'}): Tp = {_f(s2.Tp)}")
    if svg:
        with open(svg, "w", encoding="utf-8") as f:
            f.write(gantt_svg(s, title=expr))
        print(f"Діаграму Ганта збережено: {svg}")
    if sweep:
        print("\nЗалежність від кількості пристроїв (суматори/віднімання/множення-ділення):")
        print(f"  {'Конфігурація':<14}{'N':>3}{'Tp':>8}{'S':>8}{'E':>8}")
        for a, b, m in [(1, 1, 1), (2, 1, 2), (4, 2, 4), (8, 4, 8)]:
            c = Config(a, b, m, dict(cfg.times))
            r = simulate(rep, c, op_text, mode)
            print(f"  {f'{a}/{b}/{m}':<14}{c.n_units():>3}{_f(r.Tp):>8}{float(r.speedup):>8.2f}{float(r.efficiency):>8.2f}")
    print()
    return s


def main(argv):
    cfg, o = parse_args(argv)
    if o["file"]:
        with open(o["file"], encoding="utf-8") as f:
            for line in f:
                line = line.rstrip("\n")
                if line.strip():
                    show(line, cfg, o["mode"], o["svg"], o["sweep"])
    elif o["expr"]:
        show(" ".join(o["expr"]), cfg, o["mode"], o["svg"], o["sweep"])
    else:
        print("Введіть арифметичний вираз (порожній рядок - вихід)")
        while True:
            try:
                s = input("> ")
            except EOFError:
                break
            if not s.strip():
                break
            show(s, cfg, o["mode"], o["svg"], o["sweep"])


if __name__ == "__main__":
    main(sys.argv[1:])
