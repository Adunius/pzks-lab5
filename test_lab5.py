"""Автотести ЛР 5. Запуск: python test_lab5.py"""
from fractions import Fraction
from pipeline import process
from ptree import op_text
from vector_sim import Config, simulate, validate, UnsupportedOp

EXPRS = [
    "a+b+c+d+e+f+g+h", "a-b-c-d-e-f-g-h", "a/b/c/d/e/f/g/h",
    "a*(b-4) - 2*b*c - c*d - a*c*d/e/f/g - g-h-i-j",
    "a+(b+c+d+(e+f)+g)+h", "a-((b-c-d)-(e-f)-g)-h",
    "(A+B)+C/D+G+(K/L+M+N)", "a+b*c + k - x",
]

# вираз -> (T1, Tp) для конфігурації за замовчуванням (2 ADD, 1 SUB, 2 MD; + = 1, - = 1, * = 2, / = 4)
EXPECTED = {
    "a+b+c+d": (3, 2),
    "a-b-c-d-e-f-g-h": (7, 4),
    "a+b+c+d+e+f+g+h": (7, 4),
}


def run():
    failed = total = 0

    def check(name, ok, detail=""):
        nonlocal failed, total
        total += 1
        print(("OK   " if ok else "FAIL ") + name)
        if not ok:
            failed += 1
            print("     " + detail)

    cfg = Config()
    for e, (t1, tp) in EXPECTED.items():
        s = simulate(process(e), cfg, op_text)
        check(f"T1={t1}, Tp={tp}: {e}", (s.T1, s.Tp) == (t1, tp), f"отримано {(s.T1, s.Tp)}")

    # інваріанти для всіх виразів та різних конфігурацій
    for e in EXPRS:
        rep = process(e)
        for conf in (Config(), Config(1, 1, 1), Config(8, 8, 8)):
            for mode in ("dynamic", "tiers"):
                try:
                    s = simulate(rep, conf, op_text, mode)
                    validate(s)
                    ok = s.Tp >= s.Tinf and s.Tp <= s.T1 and s.Tp * conf.n_units() >= s.T1
                except AssertionError as ex:
                    ok = False
                    s = None
                if not ok:
                    check(f"розклад {e} {conf.n_add}/{conf.n_sub}/{conf.n_md} {mode}", False, "порушено інваріант")
        check(f"розклад коректний: {e}", True)

    # необмежена кількість пристроїв дає критичний шлях
    for e in ["a+b+c+d+e+f+g+h", "a-b-c-d-e-f-g-h"]:
        s = simulate(process(e), Config(8, 8, 8), op_text)
        check(f"необмежені пристрої: Tp = критичний шлях ({e})", s.Tp == s.Tinf, f"{s.Tp} != {s.Tinf}")

    # один пристрій кожного типу: Tp не менше T1 / (кількість типів), для однотипних = T1
    s = simulate(process("a+b+c+d"), Config(1, 1, 1), op_text)
    check("один суматор: Tp = T1 = 3", s.Tp == s.T1 == 3, f"{s.Tp}, {s.T1}")

    # зміна часу операцій
    cfg2 = Config()
    cfg2.times["*"] = Fraction(5)
    s = simulate(process("a*b"), cfg2, op_text)
    check("час множення 5: Tp = 5", s.Tp == 5, str(s.Tp))

    # динамічне призначення не гірше за синхронне по ярусах
    rep = process("a*(b-4) - 2*b*c - c*d - a*c*d/e/f/g - g-h-i-j")
    d = simulate(rep, Config(), op_text, "dynamic")
    t = simulate(rep, Config(), op_text, "tiers")
    check("динамічне призначення не повільніше за ярусне (М4)", d.Tp <= t.Tp, f"{d.Tp} > {t.Tp}")

    # непідтримувана операція
    try:
        simulate(process("a^2+b"), Config(), op_text)
        check("операція ^ не підтримується системою", False, "помилки не було")
    except UnsupportedOp:
        check("операція ^ не підтримується системою", True)

    print(f"\nУсього: {total}, успішно: {total - failed}, помилок: {failed}")
    return failed


if __name__ == "__main__":
    raise SystemExit(1 if run() else 0)
