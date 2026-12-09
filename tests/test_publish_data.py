import json
import tempfile
import unittest
from pathlib import Path

from test_skill import cli, complete_project, load_script, sample_data, write_data


class PublishDataTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.workspace = Path(self.tmp.name)
        ref = self.workspace / "refs/对标甲"
        (ref / "raw").mkdir(parents=True)
        (ref / "对标分析.md").write_text("拆解", encoding="utf-8")
        for name, structure, title_id in (("20260101-甲", "parallel", "T01"), ("20260102-乙", "tutorial", "T02")):
            project = self.workspace / "posts" / name
            write_data(project, sample_data(structure))
            (project / "创作资料/对标引用.json").write_text(
                json.dumps({"schema_version": 1, "reference_path": "../../refs/对标甲", "title_id": title_id}),
                encoding="utf-8",
            )

    def tearDown(self):
        self.tmp.cleanup()

    def record(self, *args):
        return cli("publish_data", "record", "--workspace", self.workspace, *args)

    def test_record_appends_snapshots_and_never_fills_missing_metrics(self):
        first = self.record(
            "--target",
            "posts/20260101-甲",
            "--window",
            "24h",
            "--reads",
            "35",
            "--likes",
            "1",
            "--published-at",
            "2026-01-01T18:35+08:00",
            "--final-title",
            "实际标题",
            "--note",
            "用户原话",
        )
        self.assertEqual(first.returncode, 0, first.stderr)
        second = self.record("--target", "posts/20260101-甲", "--window", "72h", "--reads", "64")
        self.assertEqual(second.returncode, 0, second.stderr)
        data = json.loads((self.workspace / "posts/20260101-甲/记录/发布数据.json").read_text(encoding="utf-8"))
        self.assertEqual(data["final_title"], "实际标题")
        self.assertEqual(data["published_at"], "2026-01-01T18:35+08:00")
        self.assertEqual([s["window"] for s in data["snapshots"]], ["24h", "72h"])
        self.assertEqual(data["snapshots"][1]["metrics"], {"reads": 64})  # 未报告的点赞不补 0
        self.assertEqual(data["snapshots"][0]["source"], "用户报告")

    def test_invalid_input_is_rejected_without_writing(self):
        path = self.workspace / "posts/20260101-甲/记录/发布数据.json"
        self.assertNotEqual(self.record("--target", "posts/20260101-甲").returncode, 0)  # 没有任何指标
        self.assertNotEqual(self.record("--target", "posts/20260101-甲", "--reads", "-1").returncode, 0)
        self.assertNotEqual(
            self.record("--target", "posts/20260101-甲", "--reads", "3", "--observed-at", "昨天").returncode, 0
        )
        self.assertNotEqual(self.record("--target", "../outside", "--reads", "3").returncode, 0)  # 不允许写出工作区
        self.assertFalse(path.exists())

    def test_report_compares_same_window_and_lists_missing(self):
        self.record("--target", "posts/20260101-甲", "--window", "24h", "--reads", "35", "--likes", "1")
        bench = cli(
            "publish_data", "benchmark", "--workspace", self.workspace, "--target", "refs/对标甲", "--reads", "10000"
        )
        self.assertEqual(bench.returncode, 0, bench.stderr)
        result = cli("publish_data", "report", "--workspace", self.workspace, "--out", "reports/发布数据.md")
        self.assertEqual(result.returncode, 0, result.stderr)
        text = (self.workspace / "reports/发布数据.md").read_text(encoding="utf-8")
        self.assertIn("| 20260101-甲 |", text)
        self.assertIn("| 35 | 1 | 35（24h） | 10000 |", text)
        self.assertIn("缺少发布数据（1 篇）：20260102-乙", text)
        self.assertIn("## 按对标分组（24h 阅读）", text)
        self.assertIn("不做归因", text)

    def test_sync_and_context_expose_latest_publish_data(self):
        self.record("--target", "posts/20260102-乙", "--window", "7d", "--reads", "120", "--shares", "3")
        memory = load_script("project_memory")
        history = memory.sync(self.workspace)
        topic = next(t for t in history["topics"] if t["project"] == "posts/20260102-乙")
        self.assertEqual(topic["publish"]["latest"]["metrics"], {"reads": 120, "shares": 3})
        self.assertNotIn("publish", next(t for t in history["topics"] if t["project"] == "posts/20260101-甲"))
        recent = memory.context(self.workspace)["recent_performance"]
        self.assertEqual([r["project"] for r in recent], ["posts/20260102-乙"])


class CoverHookTest(unittest.TestCase):
    def test_cover_hook_must_come_from_first_card_and_is_compiled(self):
        build = load_script("build_prompt")
        data = sample_data()
        first_line = data["cards"][0]["caption"].splitlines()[0]
        data["cover"] = {"hook": "原文里没有的字"}
        with self.assertRaises(ValueError):
            build.validate(data)
        data["cover"] = {"hook": first_line}
        prompt = build.render_batch(build.validate(data))
        self.assertIn(f"「{first_line}」必须是画面中最大、最醒目的文字", prompt)
        self.assertEqual(prompt.count("封面要求"), 1)

    def test_prompt_without_cover_is_unchanged(self):
        build = load_script("build_prompt")
        self.assertNotIn("封面要求", build.render_batch(build.validate(sample_data())))
        qc = load_script("quality_check")
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "posts/p"
            complete_project(project, sample_data())
            errors, _, info = qc.inspect(project)
            self.assertEqual(errors, [])
            self.assertTrue(any("未设置 cover" in i for i in info))


if __name__ == "__main__":
    unittest.main()
