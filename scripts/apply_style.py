#!/usr/bin/env python3
"""把工作区暂用画风显式复制进文章 cards.json；不改人物、主题与文案。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from fileio import write_json
from project_paths import CARDS


def apply(project: Path, profile: Path, *, include_layout: bool = False) -> None:
    path = Path(project) / CARDS
    data = json.loads(path.read_text(encoding="utf-8"))
    style = json.loads(Path(profile).read_text(encoding="utf-8"))
    for key in ["style_guide", "layout"] if include_layout else ["style_guide"]:
        if not isinstance(style.get(key), str) or not style[key].strip():
            raise ValueError(f"风格缺少{key}")
        data[key] = style[key]
    data["style_profile"] = {"id": style["id"], "status": style["status"]}
    write_json(path, data)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--include-layout", action="store_true", help="同时覆盖项目layout；默认只复制画风")
    args = parser.parse_args()
    try:
        apply(args.project, args.profile, include_layout=args.include_layout)
    except (OSError, ValueError, KeyError) as exc:
        print(f"应用画风失败：{exc}", file=sys.stderr)
        return 2
    print(
        "已应用画风；"
        + ("已显式覆盖排版。" if args.include_layout else "保留项目排版。")
        + "人物、主题与文案未修改。请同步形式约束后重新编译整组提示词。"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
