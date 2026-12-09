#!/usr/bin/env python3
"""检查文章与对标目录的文件完整性、编译一致性和确认关卡；不做语义或视觉判断。"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path

import post_state
from build_prompt import DIMENSIONS, load_project, render_batch, render_contract
from project_paths import (
    ANALYSIS,
    BATCH,
    CAPTION,
    CARDS,
    CONTRACT,
    IMAGES,
    OUTLINE,
    POSTS,
    REFERENCE_LINK,
    REFS,
    REVIEW_LOG,
    SOURCE,
    STORYBOARD,
    TITLES,
    resolve,
    source_root,
)
from review_agy import record_path as review_record_path

REQUIRED = [STORYBOARD, CAPTION, REVIEW_LOG, CARDS, CONTRACT, BATCH]


def png_dimensions(path: Path) -> tuple[int, int]:
    with path.open("rb") as file:
        header = file.read(24)
    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
        raise ValueError("不是有效的 PNG 文件头")
    width, height = struct.unpack(">II", header[16:24])
    if not width or not height:
        raise ValueError("图片尺寸非法")
    return width, height


def hashes_match(root: Path, hashes: object) -> bool:
    """复核记录中的输入哈希是否与当前文件一致；路径按工作区解析，旧路径按文件名回退到本篇。"""
    if not isinstance(hashes, dict):
        return False
    workspace = root.parents[1] if len(root.parents) >= 2 and root.parent.name == POSTS.name else root.parent
    for rel_path, expected_sha in hashes.items():
        candidate = workspace / rel_path
        if not candidate.is_file():
            for suffix in (OUTLINE, CARDS, BATCH):
                if rel_path.endswith(str(suffix)):
                    candidate = resolve(root, suffix)
                    break
        if (
            candidate.is_file()
            and hashlib.sha256(candidate.read_text(encoding="utf-8").encode()).hexdigest() != expected_sha
        ):
            return False
    return True


def inspect(root: Path, *, check_images: bool = False) -> tuple[list[str], list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    info: list[str] = []
    try:
        state = post_state.load(root)
        errors.extend(post_state.gate_errors(root, state))
        if state:
            info.append(
                f"状态：{post_state.STAGES[state['stage']]}"
                + ("（旧流程作品，无两道确认记录）" if state.get("legacy") else "")
            )
        else:
            info.append(f"未建立 {post_state.STATE_FILE}，无法核对确认关卡")
    except (OSError, ValueError) as exc:
        state = None
        errors.append(f"{post_state.STATE_FILE} 不可用：{exc}")
    published = bool(state) and state["stage"] == "published"
    for name in REQUIRED:
        path = resolve(root, name)
        if not path.is_file() or not path.stat().st_size:
            errors.append(f"缺少或为空：{name}")
    try:
        material = source_root(root)
        if not (material / "source.md").is_file() or not (material / "source.md").stat().st_size:
            errors.append(f"缺少或为空：{SOURCE}/source.md（含共享引用）")
        own_analysis = CARDS.parent / ANALYSIS
        if not (root / REFERENCE_LINK).exists() and not (root / own_analysis).is_file():
            errors.append(f"缺少：{own_analysis}")
    except (OSError, ValueError) as exc:
        errors.append(f"对标引用不可用：{exc}")
        material = root / SOURCE
    data = None
    try:
        data = load_project(root)
    except (OSError, ValueError) as exc:
        errors.append(f"cards.json 格式不可用：{exc}")
    if data:
        for relative, expected in [(BATCH, render_batch(data)), (CONTRACT, render_contract(data))]:
            try:
                actual = resolve(root, relative).read_text(encoding="utf-8")
                if actual != expected and published:
                    # 已发布作品的提示词是历史交付物，不为通过检查而改写。
                    warnings.append(f"{relative} 与当前编译结果不一致；已发布作品保留原交付版本，不再维护")
                elif actual != expected:
                    errors.append(f"{relative} 与 cards.json 不一致；请重新运行 build_prompt.py")
            except (OSError, UnicodeError) as exc:
                errors.append(f"{relative} 无法读取：{exc}")
        lengths = data["format_contract"]["caption_length"]
        for card in data["cards"]:
            count = len(card["caption"])
            if not lengths["min_chars"] <= count <= lengths["max_chars"]:
                warnings.append(f"第 {card['index']} 张文案 {count} 字符，偏离约定篇幅，请核查阅读量")
            for region in card.get("text_regions", []):
                if region.get("kind") == "heading" and (len(region["text"]) > 18 or "\n" in region["text"]):
                    warnings.append(f"第 {card['index']} 张顶部观点超过 18 字或含换行，手机端可能折行挤压")
                elif region.get("kind") == "bubble":
                    lines = region["text"].splitlines()
                    if len(lines) > 2 or any(len(line) > 14 for line in lines):
                        warnings.append(f"第 {card['index']} 张气泡超过 2 行或单行超过 14 字，可能遮挡人物")
        if "cover" not in data:
            info.append("未设置 cover：第 1 张即信息流封面，建议在 cards.json 指定封面钩子文字（cover.hook）")
        if any(data["format_contract"][key]["source"] == "unknown" for key in DIMENSIONS):
            warnings.append("创作约束中有未知素材，不能宣称已完成对应对标拆解")
    review_record = review_record_path(root, "prompt")
    if review_record.is_file():
        try:
            review = json.loads(review_record.read_text(encoding="utf-8"))
            if not isinstance(review, dict) or review.get("status") != "review_returned":
                warnings.append("提示词独立复核未完成，不能视为已通过独立审查")
            elif not hashes_match(root, review.get("input_sha256")):
                acks = [
                    a
                    for a in review.get("acknowledged", [])
                    if isinstance(a, dict) and hashes_match(root, a.get("input_sha256"))
                ]
                if acks:
                    info.append(f"复核后有已登记的修改，终稿未再次外部复核：{acks[-1].get('reason', '')}")
                else:
                    warnings.append("提示词独立复核报告早于最新修改（输入哈希已变更），不得宣称终稿已经独立复核")
        except (OSError, ValueError):
            warnings.append(f"{review_record.relative_to(root)} 格式无效")
    if data and check_images:
        cards = data["cards"]
        ratio_w, ratio_h = map(int, data["aspect_ratio"].split(":"))
        expected_ratio = ratio_w / ratio_h
        final = sum((resolve(root, IMAGES) / f"{card['index']:02d}.png").is_file() for card in cards)
        info.append(f"带字成品图：{final}/{len(cards)}")
        for card in cards:
            image = resolve(root, IMAGES) / f"{card['index']:02d}.png"
            if image.is_file():
                try:
                    width, height = png_dimensions(image)
                    if abs(width / height - expected_ratio) > 0.015:
                        warnings.append(f"{IMAGES}/{image.name} 宽高比偏离 {data['aspect_ratio']}（{width}x{height}）")
                except (OSError, ValueError) as exc:
                    errors.append(f"{IMAGES}/{image.name} 文件无效：{exc}")
        if final < len(cards):
            warnings.append("最终带字图未全部生成；不可宣称公众号配图成品已完成")
    try:
        source = json.loads((material / "source.json").read_text(encoding="utf-8"))
        if not isinstance(source, dict) or source.get("status") != "ok":
            warnings.append("源文素材不完整或需人工图像阅读")
    except (OSError, ValueError):
        warnings.append(f"缺少有效的 {SOURCE}/source.json；来源完整性尚未核实")
    info.append("结构校验不包含审美、生活语感、事实性、视觉畸形与原创人工审核")
    return errors, warnings, info


def inspect_reference(ref: Path) -> tuple[list[str], list[str]]:
    """对标目录只检查素材与拆解是否齐全；未拆解的对标仅提示，不算失败。"""
    errors: list[str] = []
    warnings: list[str] = []
    source = ref / SOURCE / "source.md"
    if not source.is_file() or not source.stat().st_size:
        errors.append(f"缺少或为空：{SOURCE}/source.md")
    try:
        meta = json.loads((ref / SOURCE / "source.json").read_text(encoding="utf-8"))
        if not isinstance(meta, dict) or meta.get("status") != "ok":
            warnings.append("采集状态不是 ok，素材可能不完整")
    except (OSError, ValueError):
        warnings.append(f"缺少有效的 {SOURCE}/source.json；来源完整性尚未核实")
    for name in (ANALYSIS, TITLES):
        if not (ref / name).is_file():
            warnings.append(f"尚未建立：{name}")
    return errors, warnings


def inspect_workspace(
    workspace: Path, *, check_images: bool = False
) -> tuple[list[tuple[str, list[str], list[str]]], int, int]:
    results = []
    for ref in sorted(p for p in (workspace / REFS).glob("*") if p.is_dir()):
        errors, warnings = inspect_reference(ref)
        results.append((str(ref.relative_to(workspace)), errors, warnings))
    for project in sorted(p for p in (workspace / POSTS).glob("*") if p.is_dir()):
        errors, warnings, _ = inspect(project, check_images=check_images)
        results.append((str(project.relative_to(workspace)), errors, warnings))
    return results, sum(bool(r[1]) for r in results), sum(bool(r[2]) for r in results)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    target = ap.add_mutually_exclusive_group(required=True)
    target.add_argument("--project", type=Path, help="检查单篇文章目录")
    target.add_argument("--workspace", type=Path, help="检查工作区内全部对标（refs/）与文章（posts/）")
    ap.add_argument("--check-images", action="store_true", help="显式检查已有图片；默认仅检查文本与编译")
    args = ap.parse_args()
    if args.workspace:
        workspace = args.workspace.expanduser().resolve()
        results, failed, warned = inspect_workspace(workspace, check_images=args.check_images)
        for name, errors, warnings in results:
            state = "FAIL" if errors else "WARN" if warnings else "OK"
            print(f"[{state}] {name}")
            for message in errors:
                print(f"  FAIL: {message}")
            for message in warnings:
                print(f"  WARN: {message}")
        print(f"检查完成：共 {len(results)} 项，FAIL {failed} 项，WARN {warned} 项")
        return 1 if failed else 0
    errors, warnings, info = inspect(args.project.expanduser().resolve(), check_images=args.check_images)
    for prefix, messages in [("INFO", info), ("WARN", warnings), ("FAIL", errors)]:
        for message in messages:
            print(f"{prefix}: {message}")
    print(f"检查完成：FAIL={len(errors)} WARN={len(warnings)}")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
