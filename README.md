# content-remix

公众号原创创作 Skill：读取对标文章和账号定位，按原标题公式演变 10 个不同主题，经「标题确认 → 大纲确认」两道关卡后，产出发布文案和一份整组图片提示词。图片由用户复制提示词到 ChatGPT 网页端手动生成，Skill 不调用任何生图接口。

本文件面向使用者和维护者，说明怎么装、仓库里有什么、常用命令。**创作规则只写在 [`SKILL.md`](SKILL.md) 和 [`references/`](references/) 里**，这里不重复。

## 功能概览

| 能力 | 说明 | 主要入口 |
|---|---|---|
| 对标采集与拆解 | 读取公众号链接、本地 HTML、文本或截图；长文保留小标题、列表、引用、代码块和图片位置 | `scripts/ingest.py` |
| 选题与标题库 | 一个对标演变 10 个主题，存成可复用的标题库，可衍生多篇文章 | `references/title-strategy.md` |
| 分阶段创作 | 确认标题后出大纲，确认大纲后写文案、分镜和提示词 | `scripts/post_state.py` |
| 定位与画风复用 | 读取账号定位、历史偏好和暂用画风 | `scripts/project_memory.py`、`scripts/apply_style.py` |
| 提示词编译与检查 | 由 `cards.json` 编译创作约束和整组提示词，并检查完整性与确认关卡 | `scripts/build_prompt.py`、`scripts/quality_check.py` |
| agy 独立复核 | 标题库和完整提示词交付前各复核一次，只记录建议 | `scripts/review_agy.py` |
| 发布数据闭环 | 按 24h / 72h / 7d 记录各篇和对标数据，汇总成并列对比表，不做归因 | `scripts/publish_data.py` |

当前范围：贴图文章支持全流程；长文只支持采集，创作流程待开发（见 [`docs/iteration-plan.md`](docs/iteration-plan.md) 的 L1）。

## 快速开始

环境要求：

- Python 3.10 及以上，只用标准库，无需安装依赖。
- 需要独立复核时，本机已安装并登录 `agy`。

Skill 安装到**创作工作区**，不装在源码仓根目录。以仓库内的 `workspace/` 为例：

```bash
cd workspace
bash ../install.sh all --force     # 安装到 .claude/skills/ 和 .agents/skills/（Codex 与 agy 共用）
```

- `install.sh` 的模式：`all`（默认）、`claude`、`codex`、`agy`。不加 `--force` 时已存在的副本会跳过。
- 只复制运行所需文件（`SKILL.md`、`README.md`、`scripts/`、`references/`、`evals/`），不写全局目录，不带个人数据。
- 改完源码后在工作区重新安装，并新开会话加载。

## 仓库结构

本仓库只维护可复用的 Skill 源码；个人账号、对标与文章放在工作区（已被 `.gitignore` 忽略）。

```text
content-remix/
├── SKILL.md            # Skill 入口：代理执行的主流程（运行时规则的唯一来源）
├── README.md           # 本文件：安装、结构、命令速查
├── install.sh          # 安装到工作区
├── pyproject.toml      # 仅开发工具配置（ruff），不是运行依赖
├── requirements.txt    # 说明无第三方依赖
├── scripts/            # 命令行脚本，见下方「命令速查」
├── references/         # 代理执行时按需读取的规则与模板
├── evals/              # 回归案例：cases.json 供脚本使用，*.md 为语义复核正反例
├── tests/              # 离线单元测试（unittest）
├── docs/               # 维护者文档：流程图、规范、迭代计划
├── workspace/          # 宝妈贴图账号工作区（本地，不提交）
└── workspace-longform/ # 长文账号工作区（本地，不提交）
```

### 工作区结构

一个账号一个工作区，互不共用定位、偏好与历史选题。

```text
<workspace>/
├── .content-remix/          # 账号定位、偏好、暂用画风、历史选题索引、复核模型配置
├── refs/<对标主题>/
│   ├── raw/                 # 原网页、正文与图片（original.html / source.json / source.md / images/）
│   ├── 对标分析.md
│   ├── 标题方案.md          # 标题库；“状态”“已关联文章目录”两列由 sync 自动维护
│   └── 记录/                # 标题独立复核、对标数据
└── posts/<YYYYMMDD-主题>/
    ├── 发布文案.md
    ├── 创作提示词.md        # 由 cards.json 编译，不手改
    ├── 创作资料/
    │   ├── 大纲.md
    │   ├── cards.json       # 准确文案、人物、场景的唯一内容源
    │   ├── 对标引用.json    # reference_path 指向 ../../refs/<对标主题>
    │   ├── 状态.json        # 两道确认的证据与当前阶段
    │   ├── 选题与分镜.md
    │   └── 创作约束.md      # 由 cards.json 编译，不手改
    ├── 记录/                # 审核.md、提示词独立复核、发布数据.json
    └── 图片/                # 可选
```

目录与命名规范见 [`docs/conventions.md`](docs/conventions.md)。

## 创作流程

```text
读取定位与对标 → 演变 10 个主题并存标题库 → 【等待标题确认】
→ 新建文章、写大纲 → 【等待大纲确认】
→ 写 cards.json → 语义复核与编译 → agy 复核 → 交付提示词 → 发布后回报数据
```

流程图见 [`docs/workflow.md`](docs/workflow.md)，每一步的具体规则见 [`SKILL.md`](SKILL.md)。

## 命令速查

约定：`$WORKSPACE` 为工作区，`$REFERENCE` 为对标目录 `$WORKSPACE/refs/<对标主题>`，`$PROJECT` 为文章目录 `$WORKSPACE/posts/<日期-主题>`。所有脚本 `--help` 可看完整参数。

| 脚本 | 子命令 / 主要参数 | 作用 |
|---|---|---|
| `ingest.py` | `--url` / `--html` / `--text` / `--screenshots`，`--out $REFERENCE` | 采集对标，只写入 `raw/` |
| `project_memory.py` | `context` / `sync` / `preference` | 读取创作上下文；重建历史索引并同步标题库；记录偏好 |
| `post_state.py` | `confirm` / `advance` / `show` | 记录确认证据，推进阶段（只进不退），列出全部文章状态 |
| `apply_style.py` | `--project --profile [--include-layout]` | 把暂用画风复制进 `cards.json` |
| `build_prompt.py` | `--project [--contract-only]` | 编译 `创作约束.md` 和 `创作提示词.md` |
| `quality_check.py` | `--project` / `--workspace`，`[--check-images]` | 检查单篇或整个工作区 |
| `review_agy.py` | `--stage titles\|prompt`，`[--ack 原因]` | agy 独立复核；或登记复核后的小改动 |
| `publish_data.py` | `record` / `benchmark` / `report` | 记录文章、对标数据；生成汇总表 |
| `evaluate.py` | `[--out]` | 运行合成回归案例（开发用） |

常用命令：

```bash
# 采集对标
python3 scripts/ingest.py --url 'https://mp.weixin.qq.com/s/...' --out "$REFERENCE"

# 确认关卡与状态
python3 scripts/post_state.py confirm --project "$PROJECT" --gate title --evidence '用户原话“T05”'
python3 scripts/post_state.py confirm --project "$PROJECT" --gate outline --evidence '用户原话“确认”'
python3 scripts/post_state.py advance --project "$PROJECT" --to prompt_delivered
python3 scripts/post_state.py show --workspace "$WORKSPACE"

# 编译与检查
python3 scripts/build_prompt.py --project "$PROJECT" --contract-only   # 分镜前，cards 可为空
python3 scripts/build_prompt.py --project "$PROJECT"
python3 scripts/quality_check.py --project "$PROJECT"
python3 scripts/quality_check.py --workspace "$WORKSPACE"
python3 scripts/project_memory.py sync --workspace "$WORKSPACE"

# 独立复核
python3 scripts/review_agy.py --workspace "$WORKSPACE" --target "$REFERENCE" --stage titles
python3 scripts/review_agy.py --workspace "$WORKSPACE" --target "$PROJECT" --stage prompt
python3 scripts/review_agy.py --workspace "$WORKSPACE" --target "$PROJECT" --stage prompt --ack '改了什么、为什么不再复核'

# 发布数据（只记用户报告的指标，缺的不补 0）
python3 scripts/publish_data.py record --workspace "$WORKSPACE" --target "$PROJECT" --window 24h --reads 64 --likes 1 --note '用户原话'
python3 scripts/publish_data.py benchmark --workspace "$WORKSPACE" --target "$REFERENCE" --reads 12000 --note '对标页面显示'
python3 scripts/publish_data.py report --workspace "$WORKSPACE" --out reports/发布数据.md
```

### 配置项

| 配置 | 位置 | 说明 |
|---|---|---|
| 复核模型 | 环境变量 `CONTENT_REMIX_REVIEW_MODEL` > 工作区 `.content-remix/config.json` 的 `review_model` > 默认 `gemini-4-hydrogen-high` | 实际请求的模型写入复核记录 |
| 发布数据指标 | `--exposure` `--reads` `--likes` `--wows` `--shares` `--favorites` `--comments` `--follows` | 分别为曝光、阅读、点赞、在看、分享、收藏、留言、新增关注 |

### 退出码

所有脚本统一：`0` 成功；`1` 检查未通过（如 `quality_check.py` 有 FAIL、复核未返回）；`2` 输入或数据错误。错误信息输出到 stderr。

## 文档索引

| 文件 | 读者 | 内容 |
|---|---|---|
| [`SKILL.md`](SKILL.md) | 代理 | 主流程与每一步要读的规则 |
| [`references/analysis-rubric.md`](references/analysis-rubric.md) | 代理 | 对标拆解规则，`对标分析.md` 的结构 |
| [`references/title-strategy.md`](references/title-strategy.md) | 代理 | 10 个演变标题与两道确认 |
| [`references/cards-schema.md`](references/cards-schema.md) | 代理 | `cards.json` 字段说明 |
| [`references/chatgpt-prompt-template.md`](references/chatgpt-prompt-template.md) | 代理 | 四种内容结构的提示词规则 |
| [`references/benchmark-review.md`](references/benchmark-review.md) | 代理 | 交付前七项对标语义复核 |
| [`references/qa-checklist.md`](references/qa-checklist.md) | 代理 | 交付前检查与可选图片审核 |
| [`references/independent-review.md`](references/independent-review.md) | 代理 | agy 独立复核规则 |
| [`references/case-library.md`](references/case-library.md) | 代理 | 真实案例库：何时读写、模板、认可范围 |
| [`references/workspace-memory.md`](references/workspace-memory.md) | 代理 | 工作区偏好、历史选题、暂用画风与定位核对 |
| [`references/publish-data.md`](references/publish-data.md) | 代理 | 发布数据的提醒、记录与汇总 |
| [`references/style-profile-template.md`](references/style-profile-template.md) | 代理 | 账号创作规律档案模板 |
| [`docs/workflow.md`](docs/workflow.md) | 维护者 | 流程图 |
| [`docs/conventions.md`](docs/conventions.md) | 维护者 | 目录、代码、文档、测试与提交规范 |
| [`docs/evaluation.md`](docs/evaluation.md) | 维护者 | 修改 Skill 后的质量评估：回归案例、语义审查、迭代验收 |
| [`docs/iteration-plan.md`](docs/iteration-plan.md) | 维护者 | 迭代方案与进度 |

## 开发

在源码仓根目录打开会话修改 Skill，完成后依次执行：

```bash
python3 -m unittest discover -s tests -v                   # 单元测试
uvx ruff check scripts tests && uvx ruff format --check scripts tests   # 代码检查与格式
python3 scripts/evaluate.py --out reports/creative-evaluation.md        # 合成回归案例
(cd workspace && bash ../install.sh all --force)                        # 重新安装到工作区
```

代码、文档、测试与提交规范见 [`docs/conventions.md`](docs/conventions.md)。
