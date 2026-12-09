#!/usr/bin/env python3
"""Workspace-local preferences and searchable topic history; no model/API calls."""

from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

from build_prompt import load_project
from publish_data import summary as publish_summary
import post_state

MEMORY_DIR = ".content-remix"


def read_json(path: Path, default: dict) -> dict:
    if not path.exists():
        return default
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} 必须是对象")
    return data


def save_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as file:
        temporary = Path(file.name)
        json.dump(data, file, ensure_ascii=False, indent=2)
        file.write("\n")
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def preferences(workspace: Path) -> list[dict]:
    data = read_json(workspace / MEMORY_DIR / "preferences.json", {"schema_version": 1, "entries": []})
    entries = data.get("entries")
    if data.get("schema_version") != 1 or not isinstance(entries, list):
        raise ValueError("preferences.json 格式不可用")
    for entry in entries:
        if not isinstance(entry, dict) or entry.get("kind") not in {"explicit", "inferred"}:
            raise ValueError("偏好记录 kind 必须为 explicit 或 inferred")
        if entry.get("status", "active") not in {"active", "superseded"}:
            raise ValueError("偏好记录status必须为active或superseded")
        for key in ("key", "value", "evidence", "scope"):
            if not isinstance(entry.get(key), str) or not entry[key].strip():
                raise ValueError(f"偏好记录缺少 {key}")
    return entries


def effective_preferences(entries: list[dict]) -> list[dict]:
    selected: dict[tuple[str, str], dict] = {}
    for entry in entries:
        if entry.get("status") == "superseded":
            continue
        key = (entry["scope"], entry["key"])
        previous = selected.get(key)
        if previous is None or entry["kind"] == "explicit" or previous["kind"] != "explicit":
            selected[key] = entry
    return list(selected.values())


def sync(workspace: Path) -> dict:
    topics = []
    from project_paths import POSTS, resolve

    for project in sorted((workspace / POSTS).glob("*")):
        if not project.is_dir() or not resolve(project, "创作资料/cards.json").is_file():
            continue
        data = load_project(project)
        bubble_cards = [
            card["index"]
            for card in data["cards"]
            if "bubble_text" in card or any(r.get("kind") == "bubble" for r in card.get("text_regions", []))
        ]
        ref_label = None
        ref_file = resolve(project, "创作资料/对标引用.json")
        if ref_file.is_file():
            try:
                ref_data = json.loads(ref_file.read_text(encoding="utf-8"))
                ref_target = (project / ref_data["reference_path"]).resolve()
                ref_label = str(ref_target.relative_to(workspace.resolve()))
            except (OSError, ValueError, KeyError):
                ref_label = None
        topic_item = {
            "project": str(project.relative_to(workspace)),
            "title": data["title"],
            "theme": data["theme"],
            "content_structure": data["content_structure"],
            "card_count": len(data["cards"]),
            "bubble_cards": bubble_cards,
            "scene_tags": data.get("scene_tags", []),
            "action_tags": data.get("action_tags", []),
            "scenes": [card["scene"] for card in data["cards"]],
            "roles": [card["role"] for card in data["cards"]],
            "status": "策划已建档；本索引不汇总用户认可，请查看项目记录及案例",
        }
        if ref_label:
            topic_item["reference"] = ref_label
        state = post_state.load(project)
        if state:
            topic_item["stage"] = state["stage"]
        published = publish_summary(project)
        if published:
            # 仅为用户报告的最近一次数据，不代表作品质量或可归因的效果。
            topic_item["publish"] = published
        topics.append(topic_item)
    # 仅在全部项目可解析后更新索引，避免错误时覆盖有效历史。
    entries = preferences(workspace)
    history = {"schema_version": 1, "topics": topics}
    save_json(workspace / MEMORY_DIR / "topic-history.json", history)
    sync_title_libraries(workspace)
    preference_path = workspace / MEMORY_DIR / "preferences.json"
    if not preference_path.exists():
        save_json(preference_path, {"schema_version": 1, "entries": entries})
    return history


def title_links(workspace: Path) -> dict[Path, dict[str, list[Path]]]:
    """按 对标引用.json 的 title_id 收集：{对标目录: {标题ID: [文章目录]}}。"""
    from project_paths import POSTS

    links: dict[Path, dict[str, list[Path]]] = {}
    for project in sorted(p for p in (workspace / POSTS).glob("*") if p.is_dir()):
        ref_file = project / "创作资料/对标引用.json"
        if not ref_file.is_file():
            continue
        ref = json.loads(ref_file.read_text(encoding="utf-8"))
        if (
            isinstance(ref, dict)
            and isinstance(ref.get("title_id"), str)
            and isinstance(ref.get("reference_path"), str)
        ):
            target = (project / ref["reference_path"]).resolve()
            links.setdefault(target, {}).setdefault(ref["title_id"].strip(), []).append(project)
    return links


def sync_title_libraries(workspace: Path) -> list[Path]:
    """只改写标题库表格的“状态”“已关联文章目录”两列；其他内容不动。"""
    from project_paths import REFS

    workspace = workspace.resolve()
    links = title_links(workspace)
    changed = []
    for ref in sorted(p for p in (workspace / REFS).glob("*") if p.is_dir()):
        path = ref / "标题方案.md"
        if not path.is_file():
            continue
        lines = path.read_text(encoding="utf-8").split("\n")
        status_col = link_col = None
        for i, line in enumerate(lines):
            cells = line.split("|")
            if line.lstrip().startswith("| ID") and "状态" in line and "已关联文章目录" in line:
                names = [c.strip() for c in cells]
                status_col, link_col = names.index("状态"), names.index("已关联文章目录")
                continue
            match = re.match(r"^\|\s*(T\d+)\s*\|", line)
            if status_col is None or not match or len(cells) <= max(status_col, link_col):
                continue
            projects = links.get(ref.resolve(), {}).get(match.group(1), [])
            if projects:
                status = "；".join(dict.fromkeys(post_state.label(p) for p in projects))
                link = "、".join(f"{p.relative_to(workspace)}/" for p in projects)
            elif "posts/" in cells[link_col]:
                status, link = "待选", "—"  # 关联文章已删除
            else:
                continue  # 未关联的行保留人工填写的状态
            cells[status_col], cells[link_col] = f" {status} ", f" {link} "
            lines[i] = "|".join(cells)
        text = "\n".join(lines)
        if text != path.read_text(encoding="utf-8"):
            path.write_text(text, encoding="utf-8")
            changed.append(path)
    return changed


def record_preference(workspace: Path, *, kind: str, key: str, value: str, evidence: str, scope: str) -> None:
    entry = dict(kind=kind, key=key, value=value, evidence=evidence, scope=scope)
    if kind not in {"explicit", "inferred"} or any(not text.strip() for text in (key, value, evidence, scope)):
        raise ValueError("偏好需要合法类型、键、内容、证据和适用范围")
    entries = preferences(workspace)
    if entry not in entries:
        entries.append(entry)
    save_json(workspace / MEMORY_DIR / "preferences.json", {"schema_version": 1, "entries": entries})


def grams(text: str) -> set[str]:
    compact = "".join(re.findall(r"[\w]+", text.casefold()))
    return {compact[i : i + 2] for i in range(len(compact) - 1)} or set(compact)


def context(workspace: Path, query: str = "", exclude_project: str = "") -> dict:
    entries = preferences(workspace)
    history = read_json(workspace / MEMORY_DIR / "topic-history.json", {"schema_version": 1, "topics": []})
    if history.get("schema_version") != 1 or not isinstance(history.get("topics"), list):
        raise ValueError("topic-history.json 格式不可用；请运行 sync 重建")
    topics = []
    query_grams = grams(query)
    for topic in history["topics"]:
        if not isinstance(topic, dict) or not isinstance(topic.get("project"), str):
            raise ValueError("topic-history.json 项目记录非法；请运行 sync 重建")
        if topic["project"] == exclude_project:
            continue
        text = json.dumps(
            {key: topic.get(key) for key in ("title", "theme", "scene_tags", "action_tags", "roles", "scenes")},
            ensure_ascii=False,
        )
        overlap = len(query_grams & grams(text))
        topics.append({**topic, "text_overlap": overlap})
    topics.sort(key=lambda item: (-item["text_overlap"], item["project"]))
    profile_path = workspace / MEMORY_DIR / "account-profile.md"
    profile = {"status": "missing", "path": str(profile_path.relative_to(workspace))}
    if profile_path.is_file():
        content = profile_path.read_text(encoding="utf-8")
        profile.update(status="available" if content.strip() else "empty", content=content)
    performance = sorted(
        (t for t in history["topics"] if t.get("publish", {}).get("latest")), key=lambda t: t["project"], reverse=True
    )[:5]
    return {
        "account_profile": profile,
        "preferences": effective_preferences(entries),
        "topics": topics[:10],
        "recent_performance": [{"project": t["project"], "title": t["title"], **t["publish"]} for t in performance],
        "note": "text_overlap 仅为字面重合数量，供人工检查重复主题、场景与动作；不代表语义相似度或传播效果。"
        "recent_performance 为用户报告的最近数据，样本少、时点不一，只作参考，不归因。当前用户指令优先于历史偏好。",
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="维护工作区偏好与历史选题；数据存于工作区 .content-remix/")
    sub = ap.add_subparsers(dest="command", required=True)
    for command in ("sync", "context", "preference"):
        parser = sub.add_parser(command)
        parser.add_argument("--workspace", type=Path, default=Path.cwd())
        if command == "context":
            parser.add_argument("--query", default="")
            parser.add_argument("--exclude-project", default="")
        elif command == "preference":
            parser.add_argument("--kind", choices=["explicit", "inferred"], required=True)
            for name in ("key", "value", "evidence"):
                parser.add_argument(f"--{name}", required=True)
            parser.add_argument("--scope", default="workspace")
    args = ap.parse_args()
    workspace = args.workspace.expanduser().resolve()
    try:
        if args.command == "sync":
            result = sync(workspace)
            print(f"已建档 {len(result['topics'])} 个项目：{workspace / MEMORY_DIR / 'topic-history.json'}")
        elif args.command == "context":
            print(json.dumps(context(workspace, args.query, args.exclude_project), ensure_ascii=False, indent=2))
        else:
            record_preference(
                workspace, kind=args.kind, key=args.key, value=args.value, evidence=args.evidence, scope=args.scope
            )
            print("偏好已记录；明确要求优先于推测，同类记录以最新明确要求为准。")
        return 0
    except (OSError, ValueError) as exc:
        print(f"工作区记录错误：{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
