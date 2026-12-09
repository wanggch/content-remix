#!/usr/bin/env python3
"""Structured publish metrics for posts and benchmarks; reports compare, never attribute."""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import post_state
from project_paths import POSTS, REFS

POST_FILE = Path("记录/发布数据.json")
REFERENCE_FILE = Path("记录/对标数据.json")
WINDOWS = ("24h", "72h", "7d")
# 公众号后台常见指标；缺失就不写，绝不补 0。
METRICS = {
    "exposure": "曝光",
    "reads": "阅读",
    "likes": "点赞",
    "wows": "在看",
    "shares": "分享",
    "favorites": "收藏",
    "comments": "留言",
    "follows": "新增关注",
}


def empty_record() -> dict:
    return {"schema_version": 1, "snapshots": []}


def load_record(path: Path) -> dict:
    if not path.exists():
        return empty_record()
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema_version") != 1 or not isinstance(data.get("snapshots"), list):
        raise ValueError(f"{path} 格式不可用")
    for snapshot in data["snapshots"]:
        validate_snapshot(snapshot)
    return data


def validate_snapshot(snapshot: object) -> None:
    if not isinstance(snapshot, dict):
        raise ValueError("数据快照必须是对象")
    metrics = snapshot.get("metrics")
    if not isinstance(metrics, dict) or not metrics:
        raise ValueError("数据快照至少需要一项指标")
    for key, value in metrics.items():
        if key not in METRICS or type(value) is not int or value < 0:
            raise ValueError(f"指标 {key} 非法：只允许 {'/'.join(METRICS)}，且为非负整数")
    if snapshot.get("window") not in (*WINDOWS, None):
        raise ValueError(f"window 只能是 {'/'.join(WINDOWS)} 或省略")
    if not isinstance(snapshot.get("source"), str) or not snapshot["source"].strip():
        raise ValueError("数据快照必须注明来源")
    observed = snapshot.get("observed_at")
    if observed is not None:
        datetime.fromisoformat(observed)


def save_record(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as file:
        temporary = Path(file.name)
        json.dump(data, file, ensure_ascii=False, indent=2)
        file.write("\n")
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def add_snapshot(path: Path, snapshot: dict, *, fields: dict | None = None) -> dict:
    """追加快照，不覆盖历史；fields 只更新显式给出的发布信息。"""
    validate_snapshot(snapshot)
    data = load_record(path)
    for key, value in (fields or {}).items():
        if value is not None:
            data[key] = value
    data["snapshots"].append(snapshot)
    save_record(path, data)
    return data


def latest(data: dict, window: str | None = None) -> dict | None:
    """指定窗口取该窗口最后一条；未指定取最后一条记录。"""
    snapshots = [s for s in data.get("snapshots", []) if window is None or s.get("window") == window]
    return snapshots[-1] if snapshots else None


def summary(project: Path) -> dict | None:
    """供历史索引使用：只汇总事实，不评价好坏。"""
    path = project / POST_FILE
    if not path.is_file():
        return None
    data = load_record(path)
    result = {key: data[key] for key in ("published_at", "final_title") if data.get(key)}
    last = latest(data)
    if last:
        result["latest"] = {k: last[k] for k in ("observed_at", "window", "metrics") if last.get(k) is not None}
    return result


def reference_of(project: Path) -> tuple[str | None, str | None]:
    path = project / "创作资料/对标引用.json"
    if not path.is_file():
        return None, None
    data = json.loads(path.read_text(encoding="utf-8"))
    target = (project / data["reference_path"]).resolve()
    return target.name, data.get("title_id")


def fmt(metrics: dict | None, key: str) -> str:
    return "—" if not metrics or key not in metrics else str(metrics[key])


def report(workspace: Path, window: str = "24h") -> str:
    workspace = workspace.resolve()
    benchmarks: dict[str, dict] = {}
    for ref in sorted(p for p in (workspace / REFS).glob("*") if p.is_dir()):
        record = load_record(ref / REFERENCE_FILE)
        last = latest(record)
        if last:
            benchmarks[ref.name] = last["metrics"]
    rows, groups = [], {}
    for project in sorted(p for p in (workspace / POSTS).glob("*") if p.is_dir()):
        record = load_record(project / POST_FILE)
        cards_path = project / "创作资料/cards.json"
        cards = json.loads(cards_path.read_text(encoding="utf-8")) if cards_path.is_file() else {}
        ref, title_id = reference_of(project)
        in_window = latest(record, window)
        newest = latest(record)
        rows.append(
            (
                project.name,
                record.get("final_title") or cards.get("title", "—"),
                ref,
                title_id,
                cards.get("content_structure"),
                len(cards.get("cards", [])),
                in_window,
                newest,
                benchmarks.get(ref),
            )
        )
        if in_window and "reads" in in_window["metrics"]:
            for label, key in (("对标", ref or "无对标"), ("结构", cards.get("content_structure") or "未知")):
                groups.setdefault(label, {}).setdefault(key, []).append(in_window["metrics"]["reads"])

    with_data = sum(1 for row in rows if row[7])
    lines = [
        "# 发布数据汇总",
        "",
        f"工作区：`{workspace.name}`；对比窗口：{window}；共 {len(rows)} 篇，其中 {with_data} 篇有数据。",
        "",
        "只并列展示用户报告的数据，不做归因：样本少、观察时点不同、曝光与粉丝基数未知时，差异不能说明是标题、内容或画风导致的。",
        "",
        f"## 各篇数据",
        "",
        f"| 文章 | 标题 | 对标 / 标题ID | 结构 | 图数 | {window} 阅读 | {window} 点赞 | 最新阅读（窗口） | 对标阅读 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for name, title, ref, title_id, structure, count, in_window, newest, bench in rows:
        newest_text = (
            "—" if not newest else f"{fmt(newest['metrics'], 'reads')}（{newest.get('window') or '时点未知'}）"
        )
        ref_text = "—" if not ref else f"{ref} / {title_id or '—'}"
        lines.append(
            f"| {name} | {title} | {ref_text} | {structure or '—'} | {count or '—'} | "
            f"{fmt(in_window and in_window['metrics'], 'reads')} | {fmt(in_window and in_window['metrics'], 'likes')} | "
            f"{newest_text} | {fmt(bench, 'reads')} |"
        )
    missing = [row[0] for row in rows if not row[7]]
    if missing:
        lines += ["", f"缺少发布数据（{len(missing)} 篇）：" + "、".join(missing)]
    for label, buckets in groups.items():
        lines += [
            "",
            f"## 按{label}分组（{window} 阅读）",
            "",
            f"| {label} | 篇数 | 中位数 | 最小 | 最大 |",
            "|---|---|---|---|---|",
        ]
        for key, values in sorted(buckets.items()):
            lines.append(f"| {key} | {len(values)} | {statistics.median(values):g} | {min(values)} | {max(values)} |")
    if not groups:
        lines += ["", f"暂无 {window} 窗口的阅读数据，无法分组对比。请在发布后 24h、72h、7d 记录数据。"]
    return "\n".join(lines) + "\n"


def resolve_target(workspace: Path, value: Path) -> Path:
    path = value if value.is_absolute() else workspace / value
    path = path.resolve()
    path.relative_to(workspace)  # 只允许写入当前工作区
    return path


def main() -> int:
    ap = argparse.ArgumentParser(description="记录与汇总发布数据；只记录用户报告的事实，缺失指标不补 0")
    sub = ap.add_subparsers(dest="command", required=True)
    for command, help_text in (("record", "为文章追加一次数据快照"), ("benchmark", "为对标追加一次数据快照")):
        p = sub.add_parser(command, help=help_text)
        p.add_argument("--workspace", type=Path, default=Path.cwd())
        p.add_argument(
            "--target", type=Path, required=True, help="文章目录（posts/...）或对标目录（refs/...），可相对工作区"
        )
        p.add_argument("--window", choices=WINDOWS, help="发布后的观察窗口；时点不明时省略")
        p.add_argument("--observed-at", help="观察时间，ISO 格式，如 2026-12-08T21:00+08:00；不知道就省略")
        p.add_argument("--source", default="用户报告", help="数据来源")
        p.add_argument("--note", help="原话或补充说明")
        for key, label in METRICS.items():
            p.add_argument(f"--{key}", type=int, help=label)
        if command == "record":
            p.add_argument("--published-at", help="发布时间，ISO 格式")
            p.add_argument("--final-title", help="实际发布标题")
            p.add_argument("--cover", help="实际使用的封面，如“第 1 张”")
    p = sub.add_parser("report", help="汇总工作区全部文章的发布数据")
    p.add_argument("--workspace", type=Path, default=Path.cwd())
    p.add_argument("--window", choices=WINDOWS, default="24h")
    p.add_argument("--out", type=Path, help="写入 Markdown 文件；默认只打印")
    args = ap.parse_args()
    workspace = args.workspace.expanduser().resolve()
    try:
        if args.command == "report":
            text = report(workspace, args.window)
            if args.out:
                out = args.out if args.out.is_absolute() else workspace / args.out
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(text, encoding="utf-8")
                print(f"已写入：{out}")
            print(text)
            return 0
        target = resolve_target(workspace, args.target)
        if not target.is_dir():
            raise ValueError(f"目录不存在：{target}")
        snapshot = {
            "observed_at": args.observed_at,
            "window": args.window,
            "source": args.source,
            "metrics": {k: getattr(args, k) for k in METRICS if getattr(args, k) is not None},
        }
        if args.note:
            snapshot["note"] = args.note
        snapshot = {k: v for k, v in snapshot.items() if v is not None}
        if args.command == "record":
            fields = {"published_at": args.published_at, "final_title": args.final_title, "cover": args.cover}
            if args.published_at:
                datetime.fromisoformat(args.published_at)
            path = target / POST_FILE
            add_snapshot(path, snapshot, fields=fields)
            state = post_state.load(target)
            if state and state["stage"] != "published":
                post_state.advance(target, "published")
                print(f"状态已更新为已发布：{target / post_state.STATE_FILE}")
        else:
            path = target / REFERENCE_FILE
            add_snapshot(path, snapshot)
        print(f"已追加数据快照：{path}")
        return 0
    except (OSError, ValueError, KeyError) as exc:
        print(f"发布数据错误：{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
