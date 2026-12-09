# content-remix

公众号贴图原创创作：读取素材与偏好，独立创作文案和场景，复用当前暂用视觉风格，编译一份完整多图提示词，由用户复制到ChatGPT网页端手动生成整组图片，提示词交付后结束，不要求回传图片、不默认进行图片审核。不自动调用生图接口。

## 功能清单

- **对标采集与拆解**：读取公众号链接或本地素材，分析标题、正文和配图。贴图和长文都能采集；长文会保留小标题、列表、引用、代码块与图片位置。长文目前只支持采集，创作流程仅覆盖贴图。
- **选题与标题库**：从一个对标衍生 10 个不同主题，存档供多篇文章复用。
- **分阶段创作**：确认标题后出大纲，确认大纲后写发布文案和逐图分镜。
- **定位与画风复用**：参考账号定位、历史偏好和当前画风。
- **agy 独立复核**：标题库和完整提示词交付前各请 agy 独立审查一次，记录处置。
- **发布数据闭环**：按 24h/72h/7d 记录各篇和对标的后台数据，汇总成并列对比表，选题时可参考；只记事实，不归因。
- **提示词编译与检查**：检查文案、分镜和提示词，交付整组配图提示词；不自动生图或发布，图片审核按需进行。

## 安装与依赖

Skill 安装到创作工作区（以仓库内的 `workspace/` 为例），不在源码仓根目录安装：

```bash
cd workspace
bash ../install.sh all --force
```

安装副本位于工作区`.agents/skills/content-remix`（Codex与agy共用）和`.claude/skills/content-remix`。可用`bash install.sh agy --force`仅安装共享副本；`all`只安装共享目录一次，不创建`.agent/`，不写全局目录。修改源码后在工作区重新执行安装，重新开会话加载。个人作品、偏好和风格不打包进安装副本。脚本只依赖 Python 3 标准库，无需额外安装依赖；独立复核需本机已安装并登录`agy`。

## 仓库与工作区结构

本仓库仅维护可复用的 Skill 源码（`SKILL.md`、`scripts/`、`references/`、`evals/`、`tests/`、`docs/`、`install.sh`）；个人账号定位、对标素材与文章保存在独立工作区（如本地暂存的 `workspace/`，已列入 `.gitignore`，不随 Skill 分发）。一个账号一个工作区：宝妈贴图账号用 `workspace/`，长文账号用 `workspace-longform/`（同样已忽略）。流程图见 [docs/workflow.md](docs/workflow.md)，文件与目录规范见 [docs/conventions.md](docs/conventions.md)。

工作区目录结构：

```text
<workspace>/
├── .content-remix/             # 账号定位、偏好、暂用画风、历史选题与真实案例
├── refs/对标主题/
│   ├── raw/                    # 原网页、正文与图片（original.html / source.json / source.md / images/）
│   ├── 对标分析.md
│   └── 标题方案.md
└── posts/日期-主题/
    ├── 图片/01.png…            # 可选
    ├── 发布文案.md
    ├── 创作提示词.md
    ├── 创作资料/
    │   ├── 大纲.md
    │   ├── cards.json
    │   ├── 对标引用.json       # reference_path 指向 ../../refs/对标主题
    │   ├── 状态.json           # 两道确认的证据与当前阶段
    │   ├── 选题与分镜.md       # 含选题承接
    │   └── 创作约束.md
    └── 记录/
        ├── 审核.md
        └── 发布数据.json       # publish_data.py 追加的数据快照
```

只支持此目录，不兼容旧路径。当前内容源是`创作资料/cards.json`。过程文件在`.tmp/`，采用成品并更新记录后直接删除，不归档或默认保存版本快照。

## 默认选题原则

从一个对标演变10个不同主题，按原标题公式拟标题，将原素材、原文拆解和标题方案统一保存于`refs/对标主题/`（原始抓取文件位于`raw/`），与原创文章分离。每篇用`创作资料/对标引用.json`引用共享资料（schema_version: 1，reference_path相对文章根目录），不再复制素材。既不做同题换皮，也不变成只有赛道关联的泛题。记录原文机制、主题区别及稳定ID；未选标题长期保留，同一对标可以关联多篇独立文章。

## 独立标题策划

按`references/title-strategy.md`执行两道确认：先交标题库并等待选定；标题确认后新建文章并交`创作资料/大纲.md`，等待大纲确认；然后才创作正文、分镜和提示词。正文后只复核标题兑现，不擅自换已确认标题。再次选择库中标题可新建另一篇，不覆盖旧稿。标题不设20字硬限制，不以条数判爱情或保证效果。

## 确认关卡与文章状态

每篇的确认证据和阶段记录在 `创作资料/状态.json`，阶段只前进：大纲待确认 → 大纲已确认，创作中 → 提示词已交付 → 已发布。

```bash
python3 scripts/post_state.py confirm --project "$PROJECT" --gate title --evidence '用户原话“T05”'
python3 scripts/post_state.py confirm --project "$PROJECT" --gate outline --evidence '用户原话“确认”'
python3 scripts/post_state.py advance --project "$PROJECT" --to prompt_delivered
python3 scripts/post_state.py show --workspace "$WORKSPACE"
```

- `quality_check.py` 发现已有 `创作提示词.md` 却没有大纲确认记录时判为 FAIL；没有状态文件的旧作品只给提示。
- 已发布作品的提示词是历史交付物，与当前编译结果不一致时只给 WARN，不要求重新编译。
- `publish_data.py record` 会把有状态文件的文章标为已发布；`project_memory.py sync` 会按状态改写标题库的“状态”“已关联文章目录”两列。

## 账号定位入口

工作区`.content-remix/account-profile.md`统一记录受众、内容价值、对标与标题原则、暂用视觉、交付边界及未知项。每次创作前必读；`project_memory.py context`返回全文与available/missing/empty状态。选题前、交付前各完成一次定位核对；标题和大纲需用户确认，普通内部复核不增加额外关卡。不得从正文代词直接推断受众，或从宝妈身份强加育儿叙事。

定位档案只属于当前工作区，不打包进Skill。偏好历史保留，标记`status: superseded`的过时条目不再进入有效上下文；跨key冲突依据明确指令处理，不自动删除证据。

## 当前风格与记忆

工作区`.content-remix/styles/current.json`保存暂用视觉配置和认可证据，角色、主题和台词不写入风格配置。新项目可显式复制style_guide/layout：

```bash
python3 scripts/apply_style.py --project "$PROJECT" --profile "$WORKSPACE/.content-remix/styles/current.json"
```

复制后由项目JSON独立维护，修改全局配置不会覆盖既有作品。用户本次要求优先。偏好与案例在`.content-remix/`，认可仅适用于明确范围，暂用不等于永久偏好。

## 完整提示词与整组生成

以下命令中，`$WORKSPACE`为工作区，`$REFERENCE`为对标目录`$WORKSPACE/refs/对标主题`，`$PROJECT`为文章目录`$WORKSPACE/posts/日期-主题`。

```bash
# 采集对标，写入 $REFERENCE/raw/（只写 raw/，不创建文章目录）
python3 scripts/ingest.py --url 'https://mp.weixin.qq.com/s/...' --out "$REFERENCE"
# 标题、大纲确认后，由代理写入 cards.json，然后：
python3 scripts/build_prompt.py --project "$PROJECT" --contract-only
python3 scripts/build_prompt.py --project "$PROJECT"
```

将`创作提示词.md`完整代码块一次提交给ChatGPT，包括全组设定和每张准确文案。不先试首张、不逐张确认、不逐张生成。网页端输出数量受模型与界面限制，不把提示词交付声称为实际图片完成；不自动补图或拆拼图，也不默认要求回传检查。

当前交付止于完整提示词。由用户在ChatGPT网页端手动生成，不调用生图API或宿主生图工具。

无需配置API即可编译提示词。提示词交付即完成任务，不把回传或图片审核作为后续待办。默认检查仅针对选题、文案、分镜和提示词；只有用户另行明确请求时才检查图片。已有生成记录仅作为历史事实保留，新提示词项目不要求生成记录。

## agy独立复核

默认两次：10个标题保存后、交用户选择前；完整提示词编译并内部检查后、交付前。规则见`references/independent-review.md`。

```bash
python3 scripts/review_agy.py --workspace "$WORKSPACE" --target "$REFERENCE" --stage titles
python3 scripts/review_agy.py --workspace "$WORKSPACE" --target "$PROJECT" --stage prompt
```

复核模型默认 `gemini-4-hydrogen-high`，可用环境变量 `CONTENT_REMIX_REVIEW_MODEL` 或工作区 `.content-remix/config.json` 的 `review_model` 覆盖。复核后只做了小改动、不再外审时，加 `--ack '改了什么、为什么不再复核'` 登记，过期警告会变成带原因的提示；登记不等于复核。

报告与元数据写入目标目录`记录/`下的`标题独立复核.md/json`或`提示词独立复核.md/json`，并记录输入哈希；输入变化后原报告视为过期。复核只提供建议，不自动应用，`review_returned`不等于审核通过；调用失败如实记录，不能当作已复核。

## 发布数据

发布后 24 小时、72 小时、7 天各记录一次。只记用户实际报告的指标，缺的不补 0；时点不明就不写 `--window`。可用指标：`--exposure`（曝光）、`--reads`、`--likes`、`--wows`（在看）、`--shares`、`--favorites`、`--comments`、`--follows`（新增关注）。

```bash
python3 scripts/publish_data.py record --workspace "$WORKSPACE" --target "$PROJECT" --window 24h --reads 64 --likes 1 --note '用户原话'
python3 scripts/publish_data.py benchmark --workspace "$WORKSPACE" --target "$REFERENCE" --reads 12000 --note '对标页面显示'
python3 scripts/publish_data.py report --workspace "$WORKSPACE" --out reports/发布数据.md
```

数据存于文章的 `记录/发布数据.json` 和对标的 `记录/对标数据.json`，快照只追加不覆盖。`report` 按同一观察窗口并列各篇数据，并按对标、结构分组；`project_memory.py sync` 会把最近数据写进历史索引。

第 1 张图同时是信息流封面。在 `cards.json` 写 `cover.hook`（取第 1 张准确文字中的一段），编译时会要求这段文字在缩略图下仍然醒目。

## 检查与验证

默认只做文本策划和提示词编译检查，不要求实际图片。以下视觉分级仅供用户以后明确请求图片审核时使用，不属于默认交付条件。

- **阻断问题**：缺图、拼图、错字漏字、文件损坏、核心图文矛盾。
- **可接受偏差**：轻微字形、发型或版式变化，须说明证据，由用户决定。
- **尚未验证**：手机实机阅读、素材缺失或发布效果，不能冒充通过。

程序检查不替代语义或视觉判断；默认提示词检查完成即交付，不要求看图、回传，不自动发布或修图。只有明确请求图片审核时，才根据实际图片给出审核结论。

`quality_check.py`默认仅检查文本与编译（含独立复核记录哈希时效与文字分区超长预警），图片检查需显式加`--check-images`。`apply_style.py`默认只应用画风，覆盖排版需显式加`--include-layout`。新作多文字区使用`text_regions`声明类型、位置和准确文字，不强制气泡在顶、解释在底。

```bash
# 单篇检查、整个工作区检查（全部对标与文章）与历史索引更新
python3 scripts/quality_check.py --project "$PROJECT"
python3 scripts/quality_check.py --workspace "$WORKSPACE"
python3 scripts/project_memory.py sync --workspace "$WORKSPACE"

# 修改 Skill 后，在源码仓根目录执行，再重新安装到工作区
python3 -m unittest discover -s tests -v
python3 scripts/evaluate.py --out reports/creative-evaluation.md
(cd workspace && bash ../install.sh all --force)
```
