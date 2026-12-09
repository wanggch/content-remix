# 发布数据记录

交付时提醒用户：发布后 24 小时、72 小时、7 天各回报一次后台数据（阅读、点赞、分享等，能看到曝光和阅读来源更好）。

## 记录文章数据

用户报告数据时追加一条快照，原话写入 `--note`：

```bash
python3 "$SKILL_DIR/scripts/publish_data.py" record --workspace "$WORKSPACE" --target "$PROJECT" --window 24h --reads 64 --likes 1 --note '用户原话'
```

- 只记用户说出的指标，没说的指标省略，不补 0。可用指标：`--exposure`（曝光）、`--reads`（阅读）、`--likes`（点赞）、`--wows`（在看）、`--shares`（分享）、`--favorites`（收藏）、`--comments`（留言）、`--follows`（新增关注）。
- 观察时点明确时才写 `--window`（`24h` / `72h` / `7d`）；用户只说“昨天”“刚才”等相对时间时，原话写进 `--note`，不推算绝对时间。
- 首次记录可补 `--published-at`、`--final-title`、`--cover`（实际封面，如“第 1 张”）。
- 快照只追加不覆盖，写入文章的 `记录/发布数据.json`；有 `状态.json` 的文章会自动标为已发布。

## 记录对标数据

对标页面上看到的阅读等数据记到对标目录的 `记录/对标数据.json`，作为差距参照：

```bash
python3 "$SKILL_DIR/scripts/publish_data.py" benchmark --workspace "$WORKSPACE" --target "$REFERENCE" --reads 12000 --note '对标页面显示'
```

## 汇总与使用

```bash
python3 "$SKILL_DIR/scripts/publish_data.py" report --workspace "$WORKSPACE" --out reports/发布数据.md
python3 "$SKILL_DIR/scripts/project_memory.py" sync --workspace "$WORKSPACE"
```

- 记录后运行 `sync`，最近数据会进入历史索引，`context` 的 `recent_performance` 可供下次选题参考。
- 汇总只并列展示同一观察窗口的数据。样本少、时点不同、曝光与粉丝基数未知时，差异只作参考，不归因于标题、内容或画风，也不据此自动调整偏好。
- 用户对作品的反馈（原话、认可范围、对应文件）按 `creative-evaluation.md` 的真实案例库记录。
