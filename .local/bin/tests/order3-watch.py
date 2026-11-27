#!/usr/bin/env python3
"""order3-watch counts the blocks nvidia-open needs, keeps each minute's lowest, and reports the
lowest per day and setting.

The counting and the folding are tested on texts written here, with sums worked out by hand; the
report runs the real script on a log in a temporary XDG_CACHE_HOME. Run:
"python3 -I ~/.local/bin/tests/order3-watch.py"; ORDER3_WATCH names another copy of the script.
"""

import os
import subprocess
import sys
import tempfile
import unittest
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

SCRIPT = Path(
    os.environ.get("ORDER3_WATCH") or Path(__file__).resolve().parent.parent / "order3-watch"
)
loader = SourceFileLoader("order3_watch", str(SCRIPT))
spec = spec_from_loader(loader.name, loader)
assert spec is not None
watch = module_from_spec(spec)
sys.modules[loader.name] = watch
loader.exec_module(watch)

# Orders 0 to 10 per line. Normal, orders 3 and up: 8+16+32+64+128+256+512+1024 = 2040 on node 0
# and 3 on node 1. DMA32: 11+13+17+19+23+29+31+37 = 180. DMA: 8 ones.
BUDDYINFO = """\
Node 0, zone      DMA      1      1      1      1      1      1      1      1      1      1      1
Node 0, zone    DMA32      5      7      9     11     13     17     19     23     29     31     37
Node 0, zone   Normal      1      2      4      8     16     32     64    128    256    512   1024
Node 1, zone   Normal    100    100    100      3      0      0      0      0      0      0      0
"""
HEADER = (
    "minute\tmin_free_kbytes\twatermark_scale_factor\tcompaction_proactiveness"
    "\tnormal\tdma32\tmemfree_kb\tsamples\n"
)


class Counting(unittest.TestCase):
    def test_a_zones_blocks_are_those_of_order_3_and_up_over_every_node(self) -> None:
        self.assertEqual(watch.blocks(BUDDYINFO, "Normal"), 2043)
        self.assertEqual(watch.blocks(BUDDYINFO, "DMA32"), 180)

    def test_a_zone_is_matched_by_its_whole_name(self) -> None:
        self.assertEqual(watch.blocks(BUDDYINFO, "DMA"), 8)

    def test_a_zone_the_machine_lacks_is_an_error(self) -> None:
        with self.assertRaises(ValueError):
            watch.blocks(BUDDYINFO, "Movable")

    def test_memfree_is_read_by_its_key(self) -> None:
        meminfo = "MemTotal:       15582452 kB\nMemFree:         1306300 kB\nMemAvailable:    6072788 kB\n"
        self.assertEqual(watch.memfree_kb(meminfo), 1306300)


class Folding(unittest.TestCase):
    def test_each_minute_gets_its_own_lowest_values_and_the_last_one_waits(self) -> None:
        sample = watch.Sample
        stream = [
            ("2026-11-27T10:00", sample(500, 40, 900)),
            ("2026-11-27T10:00", sample(300, 60, 950)),
            ("2026-11-27T10:00", sample(400, 50, 800)),
            ("2026-11-27T10:01", sample(900, 90, 990)),
            ("2026-11-27T10:01", sample(700, 95, 995)),
            ("2026-11-27T10:02", sample(100, 10, 100)),
        ]
        self.assertEqual(
            list(watch.lows(stream)),
            [
                ("2026-11-27T10:00", sample(300, 40, 800), 3),
                ("2026-11-27T10:01", sample(700, 90, 990), 2),
            ],
        )

    def test_a_minutes_line_has_the_headers_columns(self) -> None:
        minute = watch.Minute(
            "2026-11-27T10:00", watch.Settings(262144, 200, 20), watch.Sample(300, 40, 800), 3
        )
        self.assertEqual(watch.row(minute), "2026-11-27T10:00\t262144\t200\t20\t300\t40\t800\t3\n")
        self.assertEqual("\t".join(watch.FIELDS) + "\n", HEADER)


class Report(unittest.TestCase):
    def report(self, log: str) -> subprocess.CompletedProcess[str]:
        cache = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: subprocess.run(["rm", "-rf", str(cache)], check=True))
        (cache / "order3-watch").mkdir()
        (cache / "order3-watch" / "minutes.tsv").write_text(log)
        return subprocess.run(
            [sys.executable, "-I", str(SCRIPT), "report"],
            env={**os.environ, "XDG_CACHE_HOME": str(cache)},
            capture_output=True,
            text=True,
            check=False,
        )

    def test_the_lowest_values_are_given_per_day_and_setting_with_the_normal_zones_minute(
        self,
    ) -> None:
        ran = self.report(
            HEADER
            + "2026-11-26T22:50\t524288\t200\t20\t6100\t900\t912000\t30\n"
            + "2026-11-26T22:55\t524288\t200\t20\t6006\t950\t1024000\t30\n"
            + "2026-11-27T09:00\t524288\t200\t20\t7000\t800\t2048000\t30\n"
            + "2026-11-27T10:10\t262144\t200\t20\t3000\t400\t614400\t30\n"
            + "2026-11-27T10:12\t262144\t200\t20\t2500\t700\t716800\t29\n"
        )
        self.assertEqual(ran.returncode, 0, ran.stderr)
        self.assertEqual(
            [line.split() for line in ran.stdout.splitlines()[1:]],
            [
                ["2026-11-26", "524288", "200", "20", "2", "6006", "22:55", "900", "890"],
                ["2026-11-27", "524288", "200", "20", "1", "7000", "09:00", "800", "2000"],
                ["2026-11-27", "262144", "200", "20", "2", "2500", "10:12", "400", "600"],
            ],
        )

    def test_a_line_that_is_no_minutes_line_fails_the_report_naming_it(self) -> None:
        ran = self.report(
            HEADER + "2026-11-27T10:10\t262144\t200\t20\t3000\t400\t614400\t30\n2026-11-27T10:1"
        )
        self.assertEqual(ran.returncode, 1)
        self.assertIn("line 3", ran.stderr)


if __name__ == "__main__":
    unittest.main()
