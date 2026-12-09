"""共用的 JSON 读写：统一 UTF-8、保留中文、缩进 2、末尾换行，写入时先写临时文件再替换。"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path


def read_json_object(path: Path, default: dict | None = None) -> dict:
    """读取顶层为对象的 JSON；文件不存在且给了 default 时返回 default。"""
    if default is not None and not path.exists():
        return default
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} 必须是对象")
    return data


def write_json(path: Path, data: object) -> None:
    """原子写入，避免中途出错留下半个文件。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as file:
        temporary = Path(file.name)
        json.dump(data, file, ensure_ascii=False, indent=2)
        file.write("\n")
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
