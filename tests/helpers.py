"""测试共用的辅助函数：加载脚本、构造示例 cards.json 与完整文章目录。"""

from __future__ import annotations

import copy
import importlib.util
import json
import struct
import subprocess
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))


def load_script(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def sample_data(structure: str = "parallel") -> dict:
    catalog = json.loads((ROOT / "evals/cases.json").read_text(encoding="utf-8"))
    case = next(case for case in catalog["cases"] if case["content_structure"] == structure)
    data = copy.deepcopy(catalog["base"])
    for key in ("content_structure", "scene_policy", "cards"):
        data[key] = copy.deepcopy(case[key])
    data["format_contract"]["structure"] = {"source": structure, "target": structure, "evidence": "测试输入的结构要求"}
    return data


def write_data(project: Path, data: dict) -> None:
    (project / "创作资料").mkdir(parents=True, exist_ok=True)
    (project / "创作资料/cards.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def cli(name: str, *args: object, **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / f"{name}.py"), *map(str, args)], capture_output=True, text=True, **kwargs
    )


def complete_project(project: Path, data: dict) -> None:
    write_data(project, data)
    for name in ["raw/source.md", "创作资料/对标分析.md", "创作资料/选题与分镜.md", "发布文案.md", "记录/审核.md"]:
        path = project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("离线测试文档", encoding="utf-8")
    (project / "raw/source.json").write_text('{"status": "ok"}', encoding="utf-8")
    result = cli("build_prompt", "--project", project)
    if result.returncode:
        raise AssertionError(result.stderr)


def write_png(path: Path, width: int = 3, height: int = 4) -> None:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    pixels = (b"\x00" + b"\x78\x8c\x96" * width) * height
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b"")
    )
