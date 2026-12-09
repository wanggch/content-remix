# agy 独立复核

用另一个模型做第二双眼睛：只审查、提建议，创作和生图仍由主创负责。

## 时机与命令

默认两次：

1. 10 个标题保存后、交用户选择前（`--stage titles`，目标是对标目录）。
2. 完整图片提示词编译并内部检查后、交付前（`--stage prompt`，目标是文章目录）。

```bash
python3 "$SKILL_DIR/scripts/review_agy.py" --workspace "$WORKSPACE" --target "$REFERENCE" --stage titles
python3 "$SKILL_DIR/scripts/review_agy.py" --workspace "$WORKSPACE" --target "$PROJECT" --stage prompt
```

- **材料**：标题目录需有 `对标分析.md`、`标题方案.md`；文章目录需有 `大纲.md`、`cards.json`、`创作提示词.md`。脚本把账号定位和这些材料嵌入请求，作者自己的通过结论不传。
- **模型**：默认请求 `gemini-4-hydrogen-high`、effort high；可用环境变量 `CONTENT_REMIX_REVIEW_MODEL` 或工作区 `.content-remix/config.json` 的 `review_model` 覆盖。
- **单次**：默认 240 秒上限，只请求一次；超时或失败如实记录，不自动重试，也不自动换用别的模型。

## 运行方式与限制

- 每次在临时工作目录开新会话，使用 plan 模式，并要求不调用任何工具和 slash Skill，避免项目 Skill 递归。
- agy CLI 目前没有关闭工具的开关，plan 模式加提示只是约束，不等于操作系统级只读沙箱。
- 保持 `--mode plan` 生效：`--disable-slash-commands` 实测会让它失效，所以不加。
- 工具权限保持默认、不开自动批准；遇到权限申请可能超时，按失败记录。
- 请求发往 agy 模型服务，沿用已有登录，全局配置保持不变。
- 记录里分别写请求模型和“实际模型未核实”：CLI 文本输出无法证明真实后端，模型的自述也不能作为调用证据。

## 记录与过期

报告和元数据写入目标目录的 `记录/标题独立复核.md/json` 或 `记录/提示词独立复核.md/json`。

- 记录输入的 SHA256；输入一变，原报告即过期。
- 失败时覆写为“未完成”，旧的通过记录随之作废。
- `review_returned` 只表示拿到了输出，语义是否成立要主创核实。空回复、明显没有审查、权限提示或输出中断，都按未完成处理。

## 处置

主创逐项核实原句证据，写明采纳或不采纳及理由：

- 标题复核的处置追加到 `标题方案.md`；
- 提示词复核的处置追加到 `记录/审核.md`。

修正后重新编译。本轮有实质修改的，再复核一次。复核之后只做了无需再审的小改动时，用 `--ack` 登记改了什么、为什么不再复核：

```bash
python3 "$SKILL_DIR/scripts/review_agy.py" --workspace "$WORKSPACE" --target "$PROJECT" --stage prompt --ack '末轮只调整卡2措辞，未再次外部复核'
```

`quality_check` 会把过期警告降为提示，并显示登记的原因。登记只是说明，终稿仍算“未独立复核”；登记之后再改动，会重新提示过期。

## 边界

- 复核建议涉及已确认标题或大纲的实质修改时，先问用户，确认后再改。
- 仍有分歧就如实写出来，按实际结果汇报，不声称零问题。
- 复核未完成时，向用户说明阻塞原因，或由用户明确决定跳过；此时不说“已独立复核”。
- 本环节评估的是图片提示词里的表达，成图检查见 `qa-checklist.md` 的图片审核，不增加用户审批环节。
