#!/usr/bin/env python3
"""Per-post workflow state: confirmations with evidence, and forward-only stages."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from datetime import datetime
from pathlib import Path

from project_paths import BATCH, POSTS

STATE_FILE = Path("创作资料/状态.json")
STAGES = {
    "outline_pending": "大纲待确认",
    "outline_confirmed": "大纲已确认，创作中",
    "prompt_delivered": "提示词已交付",
    "published": "已发布",
}
ORDER = list(STAGES)
GATES = ("title", "outline")


def load(project: Path) -> dict | None:
    path = project / STATE_FILE
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    validate(data)
    return data


def validate(data: object) -> None:
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError("状态.json 格式不可用")
    if data.get("stage") not in STAGES:
        raise ValueError(f"stage 只能是 {'/'.join(STAGES)}")
    confirmations = data.get("confirmations")
    if not isinstance(confirmations, list):
        raise ValueError("confirmations 必须是数组")
    for item in confirmations:
        if not isinstance(item, dict) or item.get("gate") not in GATES:
            raise ValueError("确认记录的 gate 只能是 title / outline")
        if not isinstance(item.get("evidence"), str) or not item["evidence"].strip():
            raise ValueError("确认记录必须有证据：用户原话或记录位置")
        if item.get("at") is not None:
            datetime.fromisoformat(item["at"])


def confirmed(data: dict | None, gate: str) -> bool:
    return bool(data) and any(item["gate"] == gate for item in data["confirmations"])


def save(project: Path, data: dict) -> None:
    validate(data)
    path = project / STATE_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as file:
        temporary = Path(file.name)
        json.dump(data, file, ensure_ascii=False, indent=2)
        file.write("\n")
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def new_state() -> dict:
    return {"schema_version": 1, "stage": "outline_pending", "confirmations": []}


def forward(data: dict, stage: str) -> None:
    """阶段只前进不后退；需要重新确认时追加确认记录即可。"""
    if ORDER.index(stage) > ORDER.index(data["stage"]):
        data["stage"] = stage


def confirm(project: Path, gate: str, evidence: str, at: str | None = None) -> dict:
    data = load(project) or new_state()
    if gate == "outline" and not confirmed(data, "title"):
        raise ValueError("还没有标题确认记录，不能记录大纲确认")
    item = {"gate": gate, "evidence": evidence}
    if at:
        item["at"] = at
    data["confirmations"].append(item)
    forward(data, "outline_pending" if gate == "title" else "outline_confirmed")
    save(project, data)
    return data


def advance(project: Path, stage: str, *, note: str | None = None) -> dict:
    if stage not in ("prompt_delivered", "published"):
        raise ValueError("advance 只用于 prompt_delivered / published；确认请用 confirm")
    data = load(project)
    if stage == "prompt_delivered" and not (confirmed(data, "outline") or (data and data.get("legacy"))):
        raise ValueError("没有大纲确认记录，不能标记为提示词已交付")
    data = data or new_state()
    if ORDER.index(stage) < ORDER.index(data["stage"]):
        raise ValueError(f"当前已是“{STAGES[data['stage']]}”，状态不能回退")
    forward(data, stage)
    if note:
        data["note"] = note
    save(project, data)
    return data


def label(project: Path) -> str:
    data = load(project)
    return STAGES[data["stage"]] if data else "已建文章（无状态记录）"


def gate_errors(project: Path, data: dict | None) -> list[str]:
    """越过确认关卡的硬错误；没有状态文件的旧文章不在此判定。"""
    if not data or data.get("legacy"):
        return []
    errors = []
    if (project / BATCH).is_file() and not confirmed(data, "outline"):
        errors.append("已有创作提示词.md，但状态.json 没有大纲确认记录")
    if confirmed(data, "outline") and not confirmed(data, "title"):
        errors.append("状态.json 有大纲确认却没有标题确认")
    return errors


def overview(workspace: Path) -> str:
    rows = []
    for project in sorted(p for p in (workspace / POSTS).glob("*") if p.is_dir()):
        data = load(project)
        gates = "、".join(g for g in GATES if confirmed(data, g)) or "—"
        rows.append(f"| {project.name} | {label(project)} | {gates} | {'是' if data and data.get('legacy') else ''} |")
    return "\n".join(["| 文章 | 状态 | 已有确认 | 旧流程 |", "|---|---|---|---|", *rows]) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="记录每篇文章的确认依据与阶段；阶段只前进")
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("confirm", help="记录用户对标题或大纲的确认")
    p.add_argument("--project", type=Path, required=True)
    p.add_argument("--gate", choices=GATES, required=True)
    p.add_argument("--evidence", required=True, help="用户原话，或记录确认的文件位置")
    p.add_argument("--at", help="确认时间，ISO 格式；不知道就省略")
    p = sub.add_parser("advance", help="标记提示词已交付或已发布")
    p.add_argument("--project", type=Path, required=True)
    p.add_argument("--to", choices=("prompt_delivered", "published"), required=True)
    p.add_argument("--note")
    p = sub.add_parser("show", help="列出工作区全部文章的状态")
    p.add_argument("--workspace", type=Path, default=Path.cwd())
    args = ap.parse_args()
    try:
        if args.command == "show":
            print(overview(args.workspace.expanduser().resolve()), end="")
            return 0
        project = args.project.expanduser().resolve()
        if not project.is_dir():
            raise ValueError(f"文章目录不存在：{project}")
        if args.command == "confirm":
            if args.at:
                datetime.fromisoformat(args.at)
            data = confirm(project, args.gate, args.evidence, args.at)
        else:
            data = advance(project, args.to, note=args.note)
        print(f"已更新：{project / STATE_FILE}（{STAGES[data['stage']]}）")
        return 0
    except (OSError, ValueError) as exc:
        print(f"状态记录错误：{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
