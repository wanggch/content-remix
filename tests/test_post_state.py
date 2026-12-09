import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from test_skill import cli, complete_project, load_script, sample_data, write_data


class PostStateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.workspace = Path(self.tmp.name)
        self.state = load_script("post_state")

    def tearDown(self):
        self.tmp.cleanup()

    def test_gates_are_ordered_and_stages_only_move_forward(self):
        project = self.workspace / "posts/p"
        project.mkdir(parents=True)
        with self.assertRaises(ValueError):
            self.state.confirm(project, "outline", "确认")  # 先有标题确认
        with self.assertRaises(ValueError):
            self.state.advance(project, "prompt_delivered")  # 没有大纲确认不能交付
        self.assertEqual(self.state.confirm(project, "title", "用户原话“T05”")["stage"], "outline_pending")
        self.assertEqual(
            self.state.confirm(project, "outline", "用户原话“确认”", "2026-12-08T10:00+08:00")["stage"],
            "outline_confirmed",
        )
        self.assertEqual(self.state.advance(project, "published")["stage"], "published")
        with self.assertRaises(ValueError):
            self.state.advance(project, "prompt_delivered")  # 不能回退
        data = json.loads((project / "创作资料/状态.json").read_text(encoding="utf-8"))
        self.assertEqual([c["gate"] for c in data["confirmations"]], ["title", "outline"])
        result = cli("post_state", "show", "--workspace", self.workspace)
        self.assertIn("| p | 已发布 | title、outline |", result.stdout)

    def test_quality_check_enforces_gates_and_relaxes_published_prompts(self):
        qc = load_script("quality_check")
        project = self.workspace / "posts/p"
        complete_project(project, sample_data())
        errors, _, info = qc.inspect(project)
        self.assertEqual(errors, [])  # 没有状态文件的旧文章只给提示
        self.assertTrue(any("未建立" in i for i in info))

        self.state.confirm(project, "title", "T01")
        errors, _, _ = qc.inspect(project)
        self.assertTrue(any("没有大纲确认记录" in e for e in errors))
        self.state.confirm(project, "outline", "确认")
        self.assertEqual(qc.inspect(project)[0], [])

        (project / "创作提示词.md").write_text("当时交付的旧版本", encoding="utf-8")
        self.assertTrue(any("不一致" in e for e in qc.inspect(project)[0]))
        self.state.advance(project, "published")
        errors, warnings, _ = qc.inspect(project)
        self.assertEqual(errors, [])
        self.assertTrue(any("已发布作品保留原交付版本" in w for w in warnings))

    def test_legacy_posts_skip_gate_check(self):
        qc = load_script("quality_check")
        project = self.workspace / "posts/old"
        complete_project(project, sample_data())
        state_file = project / "创作资料/状态.json"
        state_file.write_text(
            json.dumps({"schema_version": 1, "stage": "prompt_delivered", "confirmations": [], "legacy": True}),
            encoding="utf-8",
        )
        errors, _, info = qc.inspect(project)
        self.assertEqual(errors, [])
        self.assertTrue(any("旧流程作品" in i for i in info))

    def test_publish_record_marks_stateful_post_published(self):
        project = self.workspace / "posts/p"
        write_data(project, sample_data())
        self.state.confirm(project, "title", "T01")
        self.state.confirm(project, "outline", "确认")
        result = cli("publish_data", "record", "--workspace", self.workspace, "--target", "posts/p", "--reads", "10")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.state.load(project)["stage"], "published")

    def test_sync_rewrites_only_status_and_link_columns(self):
        ref = self.workspace / "refs/对标甲"
        ref.mkdir(parents=True)
        library = ref / "标题方案.md"
        library.write_text(
            "\n".join(
                [
                    "# 标题方案",
                    "",
                    "| ID | 演变主题 | 候选标题 | 承接与区别 | 状态 | 已关联文章目录 |",
                    "|---|---|---|---|---|---|",
                    "| T01 | 主题一 | 标题一 | 区别 | 待选 | — |",
                    "| T02 | 主题二 | 标题二 | 区别 | 用户暂缓 | — |",
                    "| T03 | 主题三 | 标题三 | 区别 | 提示词已完成 | posts/已删除/ |",
                    "",
                    "处置记录保持不变。",
                ]
            ),
            encoding="utf-8",
        )
        project = self.workspace / "posts/20260101-一"
        write_data(project, sample_data())
        (project / "创作资料/对标引用.json").write_text(
            json.dumps({"schema_version": 1, "reference_path": "../../refs/对标甲", "title_id": "T01"}),
            encoding="utf-8",
        )
        self.state.confirm(project, "title", "T01")
        load_script("project_memory").sync(self.workspace)
        text = library.read_text(encoding="utf-8")
        self.assertIn("| T01 | 主题一 | 标题一 | 区别 | 大纲待确认 | posts/20260101-一/ |", text)
        self.assertIn("| T02 | 主题二 | 标题二 | 区别 | 用户暂缓 | — |", text)  # 人工状态保留
        self.assertIn("| T03 | 主题三 | 标题三 | 区别 | 待选 | — |", text)  # 关联文章已不存在
        self.assertIn("处置记录保持不变。", text)
        history = json.loads((self.workspace / ".content-remix/topic-history.json").read_text(encoding="utf-8"))
        self.assertEqual(history["topics"][0]["stage"], "outline_pending")


class ReviewAckAndModelTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / ".content-remix").mkdir()
        (self.root / ".content-remix/account-profile.md").write_text("宝妈读者", encoding="utf-8")
        self.project = self.root / "posts/demo"
        complete_project(self.project, sample_data())
        (self.project / "创作资料/大纲.md").write_text("已确认大纲", encoding="utf-8")
        self.review = load_script("review_agy")

    def tearDown(self):
        self.tmp.cleanup()

    def run_review(self):
        process = MagicMock(returncode=0)
        process.communicate.return_value = ("无阻断问题", "")
        with patch.object(self.review.subprocess, "Popen", return_value=process) as popen:
            self.review.run_review(self.root, self.project, "prompt")
        return popen.call_args.args[0]

    def test_ack_turns_stale_warning_into_recorded_info(self):
        qc = load_script("quality_check")
        self.run_review()
        with self.assertRaises(ValueError):
            self.review.acknowledge(self.root, self.project, "prompt", "没有修改")  # 未改动无需登记
        (self.project / "创作资料/大纲.md").write_text("复核后润色的大纲", encoding="utf-8")
        _, warnings, _ = qc.inspect(self.project)
        self.assertTrue(any("早于最新修改" in w for w in warnings))
        self.review.acknowledge(self.root, self.project, "prompt", "末轮只调整措辞，未再次外部复核")
        _, warnings, info = qc.inspect(self.project)
        self.assertFalse(any("早于最新修改" in w for w in warnings))
        self.assertTrue(any("末轮只调整措辞" in i for i in info))
        # 登记之后再改，仍然提示过期
        (self.project / "创作资料/大纲.md").write_text("又改了一次", encoding="utf-8")
        self.assertTrue(any("早于最新修改" in w for w in qc.inspect(self.project)[1]))

    def test_ack_requires_returned_review(self):
        record = self.project / "记录/提示词独立复核.json"
        record.parent.mkdir(exist_ok=True)
        record.write_text(json.dumps({"status": "failed"}), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.review.acknowledge(self.root, self.project, "prompt", "理由")

    def test_model_comes_from_env_then_workspace_config(self):
        self.assertIn("gemini-4-hydrogen-high", self.run_review())
        (self.root / ".content-remix/config.json").write_text(
            json.dumps({"review_model": "model-from-config"}), encoding="utf-8"
        )
        self.assertIn("model-from-config", self.run_review())
        with patch.dict(os.environ, {"CONTENT_REMIX_REVIEW_MODEL": "model-from-env"}):
            self.assertIn("model-from-env", self.run_review())
        record = json.loads((self.project / "记录/提示词独立复核.json").read_text(encoding="utf-8"))
        self.assertEqual(record["requested_model"], "model-from-env")


if __name__ == "__main__":
    unittest.main()
