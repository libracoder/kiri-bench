import argparse
import json
import tempfile
import unittest
from pathlib import Path

import kiri_bench


class StatisticsTests(unittest.TestCase):
    def test_statistics(self):
        result = kiri_bench.stats([4.0, 1.0, 2.0, 3.0])
        self.assertEqual(result["count"], 4)
        self.assertEqual(result["median"], 2.5)
        self.assertEqual(result["mean"], 2.5)
        self.assertEqual(result["min"], 1.0)
        self.assertEqual(result["max"], 4.0)
        self.assertEqual(result["p95"], 4.0)

    def test_empty_statistics(self):
        self.assertEqual(kiri_bench.stats([]), {})


class ContextTests(unittest.TestCase):
    def args(self, directory):
        return argparse.Namespace(
            engine="kiri", command=None, out=str(directory), label="test",
            socket=None,
        )

    def test_measurement_and_summary_are_json_safe(self):
        with tempfile.TemporaryDirectory() as directory:
            ctx = kiri_bench.RunContext(self.args(directory))
            ctx.measure("test", lambda _: object(), 2)
            summary = ctx.summary()
            json.dumps(summary)
            self.assertEqual(summary["measurements"][0]["status"], "pass")
            self.assertEqual(summary["measurements"][0]["runs"], 2)
            self.assertNotIn("func", summary["options"])

    def test_partial_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            ctx = kiri_bench.RunContext(self.args(directory))
            calls = iter([None, RuntimeError("no")])
            def sample(_):
                value = next(calls)
                if value:
                    raise value
            ctx.measure("test", sample, 2)
            self.assertEqual(ctx.measurements[0]["status"], "partial")
            self.assertEqual(ctx.measurements[0]["failures"], 1)

    def test_cleanup_only_manifest_resources(self):
        with tempfile.TemporaryDirectory() as directory:
            ctx = kiri_bench.RunContext(self.args(directory))
            calls = []
            ctx.call = lambda args, **kwargs: calls.append(args)
            ctx.add_resource("container", "own-container")
            ctx.add_resource("volume", "own-volume")
            ctx.add_resource("network", "own-network")
            ctx.add_resource("image", "own-image")
            ctx.cleanup()
            self.assertEqual(calls, [
                ["rmi", "-f", "own-image"],
                ["network", "rm", "own-network"],
                ["volume", "rm", "own-volume"],
                ["rm", "-f", "own-container"],
            ])
            manifest = json.loads((Path(directory) / "manifest.json").read_text())
            self.assertEqual(manifest["resources"], [])


class ReportTests(unittest.TestCase):
    def test_report_contains_measurements_and_skips(self):
        with tempfile.TemporaryDirectory() as directory:
            summary = {
                "engine": "kiri", "command": ["kiri"], "started": "now",
                "environment": {"system": "Linux", "release": "test", "machine": "x86_64", "host_label": "test"},
                "measurements": [{"name": "run", "status": "pass", "runs": 1, "seconds": {"median": 0.1}, "samples": []}],
                "skipped": [{"name": "api", "reason": "no socket"}],
            }
            kiri_bench.write_report(summary, directory)
            report = (Path(directory) / "report.md").read_text()
            self.assertIn("| run | pass | 1 |", report)
            self.assertIn("api: no socket", report)


if __name__ == "__main__":
    unittest.main()


def fake_summary(engine, run_ms, rate):
    return {
        "engine": engine,
        "measurements": [
            {"name": "cli.run", "failures": 0, "seconds": {"median": run_ms / 1000}},
            {"name": "storage.bind.write", "failures": 0, "seconds": {"median": 1.0}, "value": {"median": rate}, "value_unit": "MB/s"},
        ],
    }


class SeriesTests(unittest.TestCase):
    def write(self, base, number, engine, run_ms, rate):
        path = Path(base) / f"round-{number:02d}" / engine
        path.mkdir(parents=True)
        (path / "summary.json").write_text(json.dumps(fake_summary(engine, run_ms, rate)), encoding="utf-8")

    def test_median_of_rounds_and_wins(self):
        with tempfile.TemporaryDirectory() as base:
            for number, (a, b) in enumerate([(10, 20), (12, 18), (30, 16)], start=1):
                self.write(base, number, "kiri", a, 100)
                self.write(base, number, "colima", b, 50)
            # An unfinished round is left out of every figure.
            self.write(base, 4, "kiri", 1, 1)
            # A round where one engine stopped before a test: that test is
            # left out of the round for every engine.
            self.write(base, 5, "kiri", 1, 1)
            short = Path(base) / "round-05" / "colima"
            short.mkdir(parents=True)
            partial = fake_summary("colima", 1000, 1)
            partial["measurements"] = partial["measurements"][:1]
            (short / "summary.json").write_text(json.dumps(partial), encoding="utf-8")
            result = kiri_bench.series_report(Path(base), ["kiri", "colima"])
            self.assertEqual(result["rounds_complete"], 4)
            run = result["tests"]["cli.run"]
            self.assertEqual(run["engines"]["kiri"]["rounds"], 4)
            self.assertEqual(run["rounds_won"], {"kiri": 3, "colima": 1})
            write = result["tests"]["storage.bind.write"]
            self.assertTrue(write["higher_is_better"])
            self.assertEqual(write["engines"]["kiri"]["rounds"], 3)
            self.assertAlmostEqual(write["engines"]["kiri"]["median"], 100.0)
            self.assertEqual(write["rounds_won"], {"kiri": 3, "colima": 0})
            self.assertIn("4 complete rounds of 5 started", (Path(base) / "series.md").read_text(encoding="utf-8"))


class BindDirTests(unittest.TestCase):
    def test_bind_parent_defaults_to_home_cache(self):
        ctx = argparse.Namespace(args=argparse.Namespace(bind_dir=None))
        self.assertEqual(kiri_bench.bind_parent(ctx), str(Path.home() / ".cache" / "kiri-bench"))

    def test_bind_write_fails_when_the_host_never_sees_the_file(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as bind:
            args = argparse.Namespace(engine="kiri", command=None, out=str(Path(directory) / "out"), label="test",
                                      socket=None, storage_mb=1, io_runs=1, warmup=0, bind_dir=bind)
            ctx = kiri_bench.RunContext(args)
            ctx.call = lambda *a, **k: None   # the "engine" writes nothing to the host folder
            ctx.pull = lambda image: None
            kiri_bench.storage_suite(ctx)
            write = next(m for m in ctx.measurements if m["name"] == "storage.bind.write")
            self.assertEqual(write["status"], "fail")
            self.assertIn("did not reach the host", write["samples"][0]["error"])
