"""工作区、对标目录与文章目录的标准路径。只支持现行目录结构，不做旧结构识别或迁移。

所有脚本从这里取路径，不在各自代码里硬写目录名；目录规范见 docs/conventions.md。
"""

from __future__ import annotations

import json
from pathlib import Path

# 工作区顶层（<workspace>/）
MEMORY_DIR = Path(".content-remix")
POSTS = Path("posts")
REFS = Path("refs")

# 对标目录（refs/<对标主题>/）
SOURCE = Path("raw")
ANALYSIS = Path("对标分析.md")
TITLES = Path("标题方案.md")

# 文章目录（posts/<日期-主题>/）
CARDS = Path("创作资料/cards.json")
OUTLINE = Path("创作资料/大纲.md")
REFERENCE_LINK = Path("创作资料/对标引用.json")
STATE = Path("创作资料/状态.json")
STORYBOARD = Path("创作资料/选题与分镜.md")
CONTRACT = Path("创作资料/创作约束.md")
BATCH = Path("创作提示词.md")
CAPTION = Path("发布文案.md")
REVIEW_LOG = Path("记录/审核.md")
IMAGES = Path("图片")


def resolve(root: Path | str, relative: Path | str) -> Path:
    return Path(root) / relative


def load_reference_link(root: Path | str) -> dict | None:
    """读取文章的 对标引用.json；没有该文件时返回 None，格式非法时抛 ValueError。"""
    path = Path(root) / REFERENCE_LINK
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError("对标引用格式非法")
    value = data.get("reference_path")
    if not isinstance(value, str) or not value.strip() or Path(value).is_absolute():
        raise ValueError("reference_path必须为相对文章目录的路径")
    return data


def reference_root(root: Path | str) -> Path | None:
    """文章引用的共享对标目录；没有引用时返回 None。"""
    root = Path(root).resolve()
    data = load_reference_link(root)
    return None if data is None else (root / data["reference_path"]).resolve()


def source_root(root: Path | str) -> Path:
    """文章所用的原始素材目录：有共享引用时指向对标的 raw/，否则为本篇的 raw/。"""
    root = Path(root).resolve()
    target = reference_root(root)
    if target is None:
        return root / SOURCE
    if not (target / ANALYSIS).is_file():
        raise ValueError("引用的对标分析不存在")
    return target / SOURCE
