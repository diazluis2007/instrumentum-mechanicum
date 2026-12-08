"""Tests of the L3 clone gates (reqs d2a46b, d33e7f): structural clones (rule 5b) and behavioural clones (rule 5c)."""
import json
import tempfile
import unittest
from pathlib import Path

from instrumentum.cli import main
from support import failures, make_repo, run, summaries, valid_files

CFG = {"sources": ["src/*.py", "src/*.sh"], "docs": ["docs/*.md"], "tests": ["tests/test_*.py"]}

PRICE = '''
def total_price(items, rate):
    subtotal = 0
    for item in items:
        if item.quantity > 0:
            subtotal += item.price * item.quantity
        else:
            subtotal -= item.refund
    tax = subtotal * rate
    return round(subtotal + tax, 2)
'''
RENAMED = '''
def order_cost(lines, vat):
    acc = 0
    for line in lines:
        if line.quantity > 0:
            acc += line.price * line.quantity
        else:
            acc -= line.refund
    extra = acc * vat
    return round(acc + extra, 2)
'''
REPORT = '''
def build_report(rows, title):
    header = title.upper().center(40)
    body = [r.name.ljust(20) + str(r.total).rjust(10) for r in rows if r.visible]
    footer = "-" * 40
    lines = [header, footer, *body, footer]
    return "\\n".join(lines)
'''
LONG = '''
def summarize(records, limit):
    seen = set()
    totals = {}
    for record in records:
        if record.key in seen:
            continue
        seen.add(record.key)
        bucket = record.group.lower()
        totals[bucket] = totals.get(bucket, 0) + record.amount
        if len(seen) >= limit:
            break
    ranked = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)
    best = [name for name, amount in ranked if amount > 0]
    return {"groups": best, "count": len(seen), "top": best[:3]}
'''
LONG_PLUS = LONG.replace("def summarize(records, limit):", "def summarize_all(rows, cap):").replace(
    "    ranked = sorted(", "    skipped = len(records) - len(seen)\n    ranked = sorted(")
ALLOW = "\n## Allowed clones (rule 5)\n\n- `{pair}`: generated adapters share this shape on purpose\n"


def tag(fid: str, eff: str = "none", distinct: str = "-") -> str:
    return (f"# [fn:{fid}] thing.compute: computes a thing\n"
            f"#   type: domain · importance: low · effects: {eff} · distinct_from: {distinct} · verification: - · requirement: aa0001\n")


class Case(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.tmp = Path(td.name)

    def clones(self, files: dict, conformance_extra: str = "", cfg: dict | None = None) -> tuple[int, str, str]:
        base = {"instrumentum.json": json.dumps({**CFG, **(cfg or {})}),
                "BASE-CONFORMANCE.md": valid_files()["BASE-CONFORMANCE.md"] + conformance_extra}
        repo = make_repo(self.tmp, files={**base, **files}, git_repo=False)
        return run(["clones"], repo, main=main)

    def behaviour_failures(self, text: str) -> tuple[int, list[str]]:
        """rc of `clones` on one source file and its rule 5c failures."""
        rc, _, err = self.clones({"src/p.py": text})
        return rc, [f for f in failures(err) if "[rule 5c]" in f]


class StructuralTest(Case):
    def test_renamed_clone_fails_and_distinct_code_passes(self):
        # req: d2a46b
        rc, out, err = self.clones({"src/a.py": PRICE, "src/b.py": RENAMED + REPORT})
        found = [f for f in failures(err) if f.startswith("[FAIL] [rule 5b] ")]
        self.assertEqual(len(found), 1, msg=err)
        self.assertIn("src/a.py:total_price", found[0])
        self.assertIn("src/b.py:order_cost", found[0])
        self.assertEqual((rc, summaries(out)["clones"][1]), (1, 1))

    def test_near_miss_clone_fails_despite_distinct_from(self):
        # req: d2a46b
        files = {"src/a.py": tag("cc0a01", distinct="cc0a02") + LONG.lstrip(), "src/b.py": tag("cc0a02", distinct="cc0a01") + LONG_PLUS.lstrip()}
        rc, out, err = self.clones(files)
        self.assertTrue(any(f.startswith("[FAIL] [rule 5b] src/a.py:summarize ~ src/b.py:summarize_all") for f in failures(err)), msg=err)

    def test_allowed_pair_passes_and_stale_allowance_fails(self):
        # req: d2a46b
        allowed = self.clones({"src/a.py": PRICE, "src/b.py": RENAMED}, ALLOW.format(pair="src/a.py:total_price, src/b.py:order_cost"))
        stale = self.clones({"src/a.py": PRICE, "src/b.py": REPORT}, ALLOW.format(pair="src/a.py:total_price, src/b.py:build_report"))
        self.assertEqual((allowed[0], summaries(allowed[1])["clones"][1]), (0, 0), msg=allowed[2])
        self.assertTrue(any(f.startswith("[FAIL] [rule 5] ") for f in failures(stale[2])), msg=stale[2])

    def test_small_units_are_ignored_and_debt_hides_a_pair(self):
        # req: d2a46b
        small = "def a(x):\n    return x + 1\n\n\ndef b(y):\n    return y + 1\n"
        debt = valid_files()["BASE-CONFORMANCE.md"].replace(
            "\nNone.\n", "\n- `clone src/a.py:total_price~src/b.py:order_cost`: kept until the refactor\n", 1)
        rc_small, _, err_small = self.clones({"src/s.py": small})
        rc_debt, out, err = self.clones({"src/a.py": PRICE, "src/b.py": RENAMED, "BASE-CONFORMANCE.md": debt})
        self.assertEqual((rc_small, rc_debt), (0, 0), msg=err_small + err)
        self.assertEqual(summaries(out)["clones"][1], 0)


SUM_LOOP = tag("cc0b01") + '''def sum_loop(xs: list[int]) -> int:
    total = 0
    for x in xs:
        total += x
    result = total
    return result
'''
SUM_BUILTIN = tag("cc0b02") + '''def sum_builtin(values: list[int]) -> int:
    items = list(values)
    count = len(items)
    acc = sum(items)
    assert count >= 0
    return acc
'''
FIRST = tag("cc0b03") + '''def first_or_zero(xs: list[int]) -> int:
    if not xs:
        return 0
    head = xs[0]
    value = head
    return value
'''
LAST = tag("cc0b04") + '''def last_or_zero(xs: list[int]) -> int:
    size = len(xs)
    if size == 0:
        return 0
    tail = xs[size - 1]
    return tail
'''
SPIN = tag("cc0b05") + '''def spin(n: int) -> int:
    k = n
    while k == k:
        k = k
    k = k + 1
    return k
'''
DOUBLE = tag("cc0b06") + '''def double(n: int) -> int:
    k = n
    k = k * 2
    k = k + 0
    k = k - 0
    return k
'''

NO_DEFS = tag("cc0b07") + '''def python_defs(text: str) -> list[str]:
    found = []
    for line in text.splitlines():
        if line.startswith("def "):
            found.append(line[4:].split("(")[0])
    return found
'''
NO_FUNCS = tag("cc0b08") + '''def shell_funcs(text: str) -> list[str]:
    names = []
    rows = text.split("\\n")
    for row in rows:
        if row.endswith("() {"):
            names.append(row[:-4])
    return names
'''


class BehaviouralTest(Case):
    def test_same_behaviour_in_different_code_fails(self):
        # req: d33e7f
        rc, out, err = self.clones({"src/p.py": SUM_LOOP + "\n\n" + SUM_BUILTIN})
        self.assertTrue(any(f.startswith("[FAIL] [rule 5c] src/p.py:sum_loop ~ src/p.py:sum_builtin") for f in failures(err)), msg=err)
        self.assertEqual(rc, 1)

    def test_probe_that_never_reached_the_behaviour_passes(self):
        # req: d33e7f
        # Partitions: agreement on boundary inputs only; one constant answer to every generated input.
        seen = [self.behaviour_failures(a + "\n\n" + b) for a, b in ((FIRST, LAST), (NO_DEFS, NO_FUNCS))]
        self.assertEqual(seen, [(0, [])] * 2)

    def test_unannotated_or_impure_functions_are_not_probed(self):
        # req: d33e7f
        bare = SUM_LOOP.replace("xs: list[int]) -> int", "xs)") + "\n\n" + SUM_BUILTIN.replace("values: list[int]) -> int", "values)")
        impure = SUM_LOOP.replace("effects: none", "effects: read") + "\n\n" + SUM_BUILTIN.replace("effects: none", "effects: read")
        rc_bare, out_bare, err_bare = self.clones({"src/p.py": bare})
        rc_impure, _, err_impure = self.clones({"src/p.py": impure})
        self.assertEqual((rc_bare, rc_impure), (0, 0), msg=err_bare + err_impure)
        self.assertIn("clones: 2 pure functions not probed (no annotations)", out_bare)

    def test_a_function_that_hangs_is_cut_and_never_a_clone(self):
        # req: d33e7f
        rc, out, err = self.clones({"src/p.py": SPIN + "\n\n" + DOUBLE})
        self.assertEqual((rc, [f for f in failures(err) if "[rule 5c]" in f]), (0, []), msg=err)
        self.assertIn("clones", summaries(out))


if __name__ == "__main__":
    unittest.main()
