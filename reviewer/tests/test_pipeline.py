"""Offline tests: no Azure or GitHub calls. Run from reviewer/:
python -m unittest discover tests
"""

import asyncio
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from consolidate import format_comment  # noqa: E402
from llm import ModelSpec, parse_json  # noqa: E402
from review import (  # noqa: E402
    HERE,
    Config,
    build_diff,
    cluster_findings,
    load_config,
    number_patch,
    run_pipeline,
)

PATCH = "@@ -1,3 +1,4 @@\n import os\n-x = 1\n+x = 2\n+y = eval(input())\n print(x)"


class FakeFoundry:
    """Returns canned replies depending on which model and which step is called."""

    def __init__(self, judge_fails=False):
        self.judge_fails = judge_fails
        self.calls = []

    async def complete(self, model, system, user):
        self.calls.append((model.name, system))
        if "consolidate" in system:
            if self.judge_fails:
                raise RuntimeError("judge down")
            return json.dumps(
                {
                    "summary": "One real issue.",
                    "findings": [
                        {
                            "file": "a.py",
                            "line": 3,
                            "severity": "critical",
                            "description": "eval on user input",
                            "models": ["A", "B"],
                        }
                    ],
                    "disagreements": [],
                }
            )
        if "Other reviewers raised" in system:
            return json.dumps(
                {"responses": [{"id": "C1", "verdict": "agree", "severity": "critical", "reason": "yes"}]}
            )
        if model.name == "C":
            raise TimeoutError()
        if model.name == "A":
            finding = {"file": "a.py", "line": 3, "severity": "critical", "description": "eval @team"}
            return "```json\n" + json.dumps({"findings": [finding]}) + "\n```"
        return '{"findings": [{"file": "./a.py", "line": 4, "severity": "major", "description": "unsafe eval"}]}'


def cfg(rounds=1):
    return Config(
        reviewers=[ModelSpec("A", "a"), ModelSpec("B", "b"), ModelSpec("C", "c")],
        judge=ModelSpec("J", "j", api="anthropic"),
        debate_rounds=rounds,
    )


class Tests(unittest.TestCase):
    def test_default_config_loads(self):
        c = load_config((HERE / "models.yaml").read_text())
        self.assertGreaterEqual(len(c.reviewers), 2)
        self.assertEqual(c.judge.api, "anthropic")

    def test_number_patch(self):
        out = number_patch(PATCH).splitlines()
        self.assertIn("L3   +y = eval(input())", out)
        self.assertIn("     -x = 1", out)

    def test_build_diff_ignores_and_limits(self):
        files = [
            {"filename": "uv.lock", "patch": PATCH},
            {"filename": "a.py", "patch": PATCH},
            {"filename": "b.py", "patch": PATCH * 50},
            {"filename": "img.png"},
        ]
        diff, notes = build_diff(files, ["*.lock"], max_chars=500)
        self.assertIn("a.py", diff)
        self.assertNotIn("uv.lock", diff)
        self.assertEqual(len(notes), 2)

    def test_clustering_merges_nearby_lines(self):
        f = {"file": "a.py", "severity": "major", "description": "x"}
        cl = cluster_findings({"A": [{**f, "line": 3}], "B": [{**f, "line": 5}, {**f, "line": 40}]})
        self.assertEqual(len(cl), 2)
        self.assertEqual(sorted(cl[0].supporters()), ["A", "B"])

    def test_parse_json_with_prose(self):
        self.assertEqual(parse_json('Sure!\n{"a": 1}\nDone.'), {"a": 1})

    def test_pipeline_with_failed_model_and_debate(self):
        fake = FakeFoundry()
        result, models, notes = asyncio.run(run_pipeline(fake, cfg(), "diff"))
        self.assertEqual(models, ["A", "B"])
        self.assertTrue(any("C did not return" in n for n in notes))
        debaters = sorted(m for m, s in fake.calls if "Other reviewers raised" in s)
        self.assertEqual(debaters, ["A", "B"])  # severities differed, so both were asked
        comment = format_comment(result, models, notes)
        self.assertIn("critical", comment)
        self.assertIn("2/2 models", comment)

    def test_judge_fallback_and_mention_escaping(self):
        result, models, notes = asyncio.run(run_pipeline(FakeFoundry(judge_fails=True), cfg(rounds=0), "diff"))
        comment = format_comment(result, models, notes)
        self.assertIn("Judge (J) failed", comment)
        self.assertNotIn("@team", comment)
        self.assertNotIn("@pr-reviewer", comment)


if __name__ == "__main__":
    unittest.main()
