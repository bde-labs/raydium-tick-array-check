import contextlib
import io
import json
import os
import sys
import unittest
from typing import Any, Dict, List, Optional, Union

from raydium_tick_array_check import rules
from raydium_tick_array_check.checks import render, run_checks
from raydium_tick_array_check.cli import main
from raydium_tick_array_check.model import parse_snapshot, start_index

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAYDIUM_TOP = "79226673521066979257578248091"
OTHER_TOP = "79226673515401279992447579055"


def snap(**kw: Any) -> Dict[str, Any]:
    doc: Dict[str, Any] = {
        "pool": {"tick_spacing": 10, "tick_current": 0, "sqrt_price_x64": "18446744073709551616"},
        "positions": [{"id": "p1", "tick_lower": -100, "tick_upper": 100}, {"id": "p2", "tick_lower": 0, "tick_upper": 590}],
        "tick_arrays": [{"start_tick_index": -600, "initialized_ticks": [-100]}, {"start_tick_index": 0, "initialized_ticks": [100, 590]}],
    }
    for key, value in kw.items():
        if key in doc["pool"]:
            doc["pool"][key] = value
        else:
            doc[key] = value
    return doc


def load(doc: Any) -> Any:
    parsed, problem = parse_snapshot(json.dumps(doc).encode("ascii"))
    assert parsed is not None, problem
    return parsed


def found(doc: Any) -> List[str]:
    return [f.check for f in run_checks(load(doc))]


def text(doc: Any) -> str:
    return " | ".join(f.message for f in run_checks(load(doc)))


def run(argv: List[str], stdin: Optional[Union[str, bytes]] = None) -> List[Any]:
    out, err = io.StringIO(), io.StringIO()
    saved = sys.stdin
    if stdin is not None:
        raw = stdin if isinstance(stdin, bytes) else stdin.encode("utf-8")
        sys.stdin = io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8")
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(argv)
    finally:
        sys.stdin = saved
    return [code, out.getvalue(), err.getvalue()]


def sample(name: str) -> str:
    return os.path.join(ROOT, "samples", name)


class RaydiumTickArrayTests(unittest.TestCase):
    def test_clean_sample_exits_0(self) -> None:
        code, out, err = run([sample("clean.json")])
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out, "findings: 0 (tick-bounds 0, price-bounds 0, array-start 0, array-coverage 0, array-missing 0)" + chr(10))

    def test_start_index_spacing_1(self) -> None:
        self.assertEqual(start_index(120, 1), 120)
        self.assertEqual(start_index(-1, 1), -60)
        self.assertEqual(start_index(rules.MIN_TICK, 1), -443640)
        self.assertEqual(start_index(rules.MAX_TICK, 1), 443580)

    def test_start_index_spacing_60(self) -> None:
        self.assertEqual(start_index(rules.MIN_TICK, 60), -446400)
        self.assertEqual(start_index(rules.MAX_TICK, 60), 442800)

    def test_tick_off_grid_sample(self) -> None:
        code, out, err = run([sample("tick_off_grid.json")])
        self.assertEqual(code, 1)
        self.assertIn("tick-bounds p1: tick_upper 105 is not a multiple of tick_spacing 10", out)
        self.assertIn("findings: 1 (tick-bounds 1,", out)

    def test_lower_above_upper_sample(self) -> None:
        code, out, err = run([sample("lower_above_upper.json")])
        self.assertEqual(code, 1)
        self.assertIn("tick-bounds p2: tick_lower 200 is not below tick_upper 100", out)
        self.assertIn("findings: 1 (tick-bounds 1,", out)

    def test_price_at_top_sample(self) -> None:
        code, out, err = run([sample("price_at_top.json")])
        self.assertEqual(code, 1)
        self.assertIn("price-bounds pool.sqrt_price_x64:", out)
        self.assertIn("the top is exclusive", out)

    def test_other_program_top_price_is_accepted(self) -> None:
        self.assertEqual(run([sample("price_other_top.json")])[0], 0)
        self.assertEqual(found(snap(sqrt_price_x64=OTHER_TOP)), [])
        self.assertEqual(found(snap(sqrt_price_x64=int(OTHER_TOP))), [])

    def test_price_range_edges(self) -> None:
        self.assertEqual(found(snap(sqrt_price_x64=RAYDIUM_TOP)), ["price-bounds"])
        self.assertEqual(found(snap(sqrt_price_x64=str(rules.MAX_SQRT_PRICE_X64 - 1))), [])
        self.assertEqual(found(snap(sqrt_price_x64=str(rules.MIN_SQRT_PRICE_X64))), [])
        self.assertEqual(found(snap(sqrt_price_x64=str(rules.MIN_SQRT_PRICE_X64 - 1))), ["price-bounds"])
        self.assertEqual(found(snap(sqrt_price_x64="-5")), ["price-bounds"])

    def test_start_off_grid_sample(self) -> None:
        code, out, err = run([sample("start_off_grid.json")])
        self.assertEqual(code, 1)
        self.assertIn("array-start tick_arrays[2]: start_tick_index 30 is not a multiple of the span 600", out)
        self.assertIn("findings: 1 (tick-bounds 0, price-bounds 0, array-start 1,", out)

    def test_tick_outside_array_sample(self) -> None:
        code, out, err = run([sample("tick_outside_array.json")])
        self.assertEqual(code, 1)
        self.assertIn("array-coverage tick_arrays[1].initialized_ticks[1]: tick 600 is outside [0, 600)", out)
        self.assertIn("array-coverage 1, array-missing 0)", out)

    def test_array_missing_sample(self) -> None:
        code, out, err = run([sample("array_missing.json")])
        self.assertEqual(code, 1)
        self.assertIn("array-missing p1: tick_lower -100 needs a tick array that starts at -600", out)
        self.assertIn("array-coverage 0, array-missing 1)", out)

    def test_tick_spacing_range(self) -> None:
        for bad in (0, -10, 65536):
            self.assertEqual(found(snap(tick_spacing=bad))[:1], ["tick-bounds"], str(bad))
        self.assertEqual(found(snap(tick_spacing=0)), ["tick-bounds"])
        self.assertEqual(found(snap(tick_spacing=1, positions=[], tick_arrays=[])), [])
        self.assertEqual(found(snap(tick_spacing=65535, positions=[], tick_arrays=[])), [])

    def test_tick_current_and_position_bounds(self) -> None:
        self.assertEqual(found(snap(tick_current=rules.MAX_TICK + 1)), ["tick-bounds"])
        self.assertEqual(found(snap(tick_current=rules.MIN_TICK)), [])
        wide = [{"id": "w", "tick_lower": rules.MIN_TICK - 4, "tick_upper": rules.MAX_TICK + 4}]
        doc = snap(tick_spacing=1, positions=wide, tick_arrays=[])
        self.assertEqual(found(doc), ["tick-bounds", "tick-bounds"])
        self.assertEqual(found(snap(positions=[{"id": "e", "tick_lower": 50, "tick_upper": 50}])), ["tick-bounds"])

    def test_extreme_ticks_with_spacing_1(self) -> None:
        pos = [{"id": "x", "tick_lower": rules.MIN_TICK, "tick_upper": rules.MAX_TICK}]
        arrays = [{"start_tick_index": -443640, "initialized_ticks": []}, {"start_tick_index": 443580, "initialized_ticks": [rules.MAX_TICK]}]
        self.assertEqual(found(snap(tick_spacing=1, positions=pos, tick_arrays=arrays)), [])

    def test_array_start_rules(self) -> None:
        extra = [{"start_tick_index": 1200, "initialized_ticks": []}]
        base = snap()["tick_arrays"]
        self.assertEqual(found(snap(tick_arrays=base + extra)), [])
        above = [{"start_tick_index": rules.MAX_TICK + 1, "initialized_ticks": []}]
        self.assertEqual(found(snap(tick_arrays=base + above)), ["array-start"])
        below = [{"start_tick_index": -443640 - 600, "initialized_ticks": []}]
        self.assertEqual(found(snap(tick_arrays=base + below)), ["array-start"])
        left = [{"start_tick_index": -443400, "initialized_ticks": []}]
        self.assertEqual(found(snap(tick_arrays=base + left)), [])

    def test_left_edge_start_for_spacing_1(self) -> None:
        arrays = [{"start_tick_index": -443640, "initialized_ticks": [rules.MIN_TICK]}]
        self.assertEqual(found(snap(tick_spacing=1, positions=[], tick_arrays=arrays)), [])

    def test_duplicate_start_reported(self) -> None:
        dup = snap()["tick_arrays"] + [{"start_tick_index": 0, "initialized_ticks": []}]
        self.assertEqual(found(snap(tick_arrays=dup)), ["array-start"])
        self.assertIn("repeats tick_arrays[1]", text(snap(tick_arrays=dup)))

    def test_initialized_tick_rules(self) -> None:
        off = [{"start_tick_index": -600, "initialized_ticks": [-100]}, {"start_tick_index": 0, "initialized_ticks": [105]}]
        self.assertEqual(found(snap(tick_arrays=off)), ["array-coverage"])
        self.assertIn("not a multiple of tick_spacing", text(snap(tick_arrays=off)))
        below = [{"start_tick_index": -600, "initialized_ticks": [-610]}, {"start_tick_index": 0, "initialized_ticks": []}]
        self.assertEqual(found(snap(tick_arrays=below)), ["array-coverage"])

    def test_array_missing_for_each_tick(self) -> None:
        doc = snap(tick_arrays=[])
        self.assertEqual(found(doc), ["array-missing"] * 4)
        self.assertEqual(found(snap(positions=[{"id": "t", "tick_lower": -10, "tick_upper": 10}], tick_arrays=snap()["tick_arrays"])), [])

    def test_array_rules_skip_a_bad_tick_spacing(self) -> None:
        doc = snap(tick_spacing=0, tick_arrays=[{"start_tick_index": 30, "initialized_ticks": [1]}])
        self.assertEqual(found(doc), ["tick-bounds"])

    def test_render_lists_findings_then_counts(self) -> None:
        out = render(run_checks(load(snap(sqrt_price_x64=RAYDIUM_TOP))))
        lines = out.splitlines()
        self.assertTrue(lines[0].startswith("price-bounds pool.sqrt_price_x64: " + RAYDIUM_TOP))
        self.assertEqual(lines[1], "findings: 1 (tick-bounds 0, price-bounds 1, array-start 0, array-coverage 0, array-missing 0)")

    def test_json_integers_and_strings_both_work(self) -> None:
        self.assertEqual(found(snap(sqrt_price_x64=18446744073709551616)), [])
        code, out, err = run(["-"], stdin=json.dumps(snap(tick_spacing=7)))
        self.assertEqual(code, 1)
        self.assertIn("tick-bounds p1: tick_lower -100 is not a multiple of tick_spacing 7", out)

    def test_non_json_exits_2(self) -> None:
        code, out, err = run([sample("not_json.txt")])
        self.assertEqual((code, out), (2, ""))
        self.assertTrue(err.startswith("error: ") and err.endswith(": not JSON (or a number longer than 100 digits)" + chr(10)))

    def test_missing_key_and_bad_types_exit_2(self) -> None:
        self.assertTrue(run([sample("missing_key.json")])[2].endswith(": pool is missing the key tick_current" + chr(10)))
        bad: List[Any] = [[], {"pool": 1}, snap(tick_spacing=True), snap(tick_spacing=1.5), snap(tick_spacing="10"), snap(sqrt_price_x64="1e5"), snap(sqrt_price_x64=""), snap(sqrt_price_x64=[1]), snap(positions={}), snap(positions=[{"id": 5, "tick_lower": 0, "tick_upper": 1}]), snap(tick_arrays=[{"start_tick_index": 0}]), snap(tick_arrays=[{"start_tick_index": 0, "initialized_ticks": ["a"]}])]
        for doc in bad:
            code, out, err = run(["-"], stdin=json.dumps(doc))
            self.assertEqual((code, out), (2, ""), json.dumps(doc))
            self.assertTrue(err.startswith("error: -: "), err)

    def test_long_numbers_and_large_input_exit_2(self) -> None:
        digits = "9" * 101
        code, out, err = run(["-"], stdin='{"pool": {"tick_spacing": %s}}' % digits)
        self.assertEqual((code, out), (2, ""))
        self.assertEqual(run(["-"], stdin=json.dumps(snap(sqrt_price_x64=digits)))[0], 2)
        big = run(["-"], stdin=b"[" * (rules.MAX_BYTES + 1))
        self.assertEqual((big[0], big[1]), (2, ""))
        self.assertIn("too large", big[2])

    def test_usage_and_unreadable_file_exit_2(self) -> None:
        for argv in ([], ["a", "b"], ["--bogus"], [""]):
            self.assertEqual(run(argv), [2, "", rules.USAGE + chr(10)])
        code, out, err = run(["no" + chr(233) + "/missing.json"])
        self.assertEqual((code, out), (2, ""))
        self.assertEqual(err, "error: no?/missing.json: cannot read the file" + chr(10))

    def test_samples_are_ascii_without_backslash(self) -> None:
        names = sorted(os.listdir(os.path.join(ROOT, "samples")))
        self.assertEqual(len(names), 10)
        for name in names:
            with open(sample(name), "rb") as fh:
                data = fh.read()
            self.assertTrue(data.endswith(chr(10).encode("ascii")), name)
            self.assertTrue(all(b < 128 for b in data) and bytes([92]) not in data, name)


if __name__ == "__main__":
    unittest.main()
