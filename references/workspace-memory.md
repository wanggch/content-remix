# 工作区偏好与历史选题

个人偏好和历史选题都存于当前工作区的 `.content-remix/`，只在本工作区生效，随工作区保存，不随 Skill 安装分发。

## 文件与优先级

| 文件 | 内容 |
|------|------|
| `account-profile.md` | 账号定位入口。分“已确认”“当前采用”“尚未确认”三类，保存受众、价值、内容边界、标题、视觉与交付规则。创作前必读；`context` 返回完整文本，缺失或为空时如实报告 |
| `preferences.json` | 版本 1，`entries` 数组；每项含 `kind`、`key`、`value`、`evidence`、`scope`，可选 `status`（`active`／`superseded`，省略视为 `active`） |
| `topic-history.json` | 由 `sync` 从 `posts/*/创作资料/cards.json` 重建的选题索引：主题、结构、具体场景、动作与项目路径 |
| `styles/current.json` | 暂用画风，见下文“暂用画风” |

优先级：本次用户指令 → 同范围最新的明确偏好（`explicit`）→ 推测（`inferred`）。推测始终保持推测身份，原记录和证据一并保留。

选题索引只说明某个策划存在过，用户认可、发布成功和运营效果另看案例库与发布数据。索引附带两类信息：

- 文章有 `创作资料/状态.json` 时，附带当前阶段（`stage`）。
- 文章有 `记录/发布数据.json` 时，附带最近一次数据（`publish` 字段），`context` 另返回 `recent_performance`。这些数据由用户报告、样本少、时点不一，只作选题和挑标题时的并列参考，不做归因。

## 创作前读取

```bash
python3 "$SKILL_DIR/scripts/project_memory.py" context --workspace "$WORKSPACE" --query '候选主题 具体场景 关键动作'
```

- 继续已有项目时加 `--exclude-project 'posts/日期-主题'` 排除自身。
- 结果按字面重合数量排序，最多 10 项；没有匹配时也返回部分历史供检查。
- 字面检索只是线索，语义是否重复要自己判断。记录多时，对不同候选分别查询。

在 `创作资料/选题与分镜.md` 附一段简短的历史检查：相近项目，重合的主题、场景或动作，新的切入点与选题理由。标题不同但观点和动作相同，仍算重复；同一场景处理的是读者的不同难题，可以成立，写明区别即可。

## 定位核对

先分清四个角色：读者、叙述对象、正文代词、分享对象。宝妈账号的每一篇未必都写育儿；原文对丈夫说“你”，读者也仍可能是妈妈本人。

选题前和交付前，各在 `选题与分镜.md` 简记一次：读者、代入目的、对标任务、额外叙事，标题、代词、场景、情绪是否一致，形式与交付边界。

- 人称以本次明确要求为准。
- 账号名称、年龄、商业目标、题材比例等未知项保持未知，只问与本篇有关的问题。
- 已确认项只随用户明确表达的变化更新。

## 记录偏好

用户已明确表达的偏好，直接记录：

```bash
python3 "$SKILL_DIR/scripts/project_memory.py" preference --workspace "$WORKSPACE" \
  --kind explicit --key language_style --value '口语、具体生活细节' \
  --evidence '用户本次明确要求的原话及会话或文件位置' --scope workspace
```

- **证据**：写实际存在的原话和位置，示例文字不能当成用户事实。
- **范围**：只涉及某账号或某篇时，`scope` 写 `account:账号名` 或 `project:相对路径`。只有适用于整个工作区的才写 `workspace`。
- **推测**：用 `--kind inferred`，并写明观察样本，例如几次修改中观察到的倾向。一次选题只说明这一次；出现相反的明确要求时，以明确要求为准。
- **失效**：脚本先过滤 `superseded`，再按 `scope` 和 `key` 选出有效记录；代理只应用与本任务相关的范围。过时记录改标 `superseded`，保留原证据并写明替代原因。不同 `key` 之间的冲突，按用户明确指令把旧记录标为失效。
- **同步定位**：长期定位变化时同步更新 `account-profile.md`；单篇例外只记在该篇。
- **安全**：只记录创作所需的信息，密钥、登录凭证和多余的个人信息都不写入。

## 暂用画风

读取 `.content-remix/styles/current.json` 和相关案例，必要时实际查看认可的样图。用户认可、发布数据与代理自评分开记录。

```bash
python3 "$SKILL_DIR/scripts/apply_style.py" --project "$PROJECT" --profile "$WORKSPACE/.content-remix/styles/current.json"
```

- 默认只复制 `style_guide`；加 `--include-layout` 才同时覆盖排版。
- 复制后由该篇的 `cards.json` 独立维护，之后修改 `current.json` 只影响新作品。
- 画风可跨篇复用；人物、主题、台词与排版按每篇需要决定，写在该篇的 `cards.json` 里。
- 暂用画风只是当前选择；认可范围以用户明确说的为准。

## 更新索引

交付后、删除项目后执行：

```bash
python3 "$SKILL_DIR/scripts/project_memory.py" sync --workspace "$WORKSPACE"
```

- 重建 `topic-history.json`：已删除的项目随之移出索引。
- 按各篇 `对标引用.json` 的 `title_id`，改写 `标题方案.md` 的“状态”“已关联文章目录”两列；未关联的行保留人工填写的内容。
- 已有偏好原样保留；没有偏好文件时创建空记录。
- 项目数据非法时停止并报错，已有的有效索引保持不变。
- 新偏好通过 `preference` 命令写入，或按同一结构手工编辑；自动索引的内容只是记录，不当作明确偏好。
