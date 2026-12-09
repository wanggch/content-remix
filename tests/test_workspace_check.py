import json
import tempfile
import unittest
from pathlib import Path

from test_skill import cli, complete_project, sample_data


class WorkspaceCheckTest(unittest.TestCase):
    def test_workspace_check_covers_refs_and_posts(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            ref = workspace / "refs/对标甲"
            (ref / "raw").mkdir(parents=True)
            (ref / "raw/source.md").write_text("原文", encoding="utf-8")
            (ref / "raw/source.json").write_text(json.dumps({"status": "ok"}), encoding="utf-8")
            complete_project(workspace / "posts/20260101-示例", sample_data())

            result = cli("quality_check", "--workspace", workspace)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("[WARN] refs/对标甲", result.stdout)
            self.assertIn("尚未建立：对标分析.md", result.stdout)
            self.assertIn("[OK] posts/20260101-示例", result.stdout)

            # 任一文章编译产物过期，整个工作区检查返回失败。
            (workspace / "posts/20260101-示例/创作提示词.md").write_text("手改", encoding="utf-8")
            result = cli("quality_check", "--workspace", workspace)
            self.assertEqual(result.returncode, 1)
            self.assertIn("[FAIL] posts/20260101-示例", result.stdout)


if __name__ == "__main__":
    unittest.main()
