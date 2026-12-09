# 文件与目录规范

本规范用于保持 `content-remix` Skill 源码仓与个人创作工作区的长期整洁。

## 1. 两层边界

- **Skill 源码仓（本仓库根目录）**：只存放可复用的 Skill 代码、规则、测试与文档（`SKILL.md`、`README.md`、`requirements.txt`、`install.sh`、`scripts/`、`references/`、`evals/`、`tests/`、`docs/`）。
- **创作工作区（如本地 `workspace/` 或独立外部目录）**：一个账号一个工作区，不同账号的定位、偏好与历史选题互不共用（如宝妈贴图账号用 `workspace/`，长文账号用 `workspace-longform/`）。存放个人账号记忆（`.content-remix/`）、对标库（`refs/`）、原创文章（`posts/`）及通过 `install.sh` 安装的本地副本（`.agents/`、`.claude/`）。
- 个人数据、本地安装副本与生成报告统一由 `.gitignore` 忽略（`workspace/`、`workspace-*/`、`.agents/`、`.claude/`、`dist/`、`reports/`），不提交进 Skill 源码仓。

## 2. 目录与命名约定

### Skill 源码仓（全英文、`kebab-case`）
- **根目录**：只保留入口和基础配置文件，不放置散落说明、临时草稿或自动生成的评估报告。
- **`docs/`**：面向维护者的说明与流程图（如 `workflow.md`、`conventions.md`）。
- **`references/`**：供 AI 执行时读取的规则与模板。
- **`scripts/`**：只保留现行有效脚本；废弃或实验性脚本直接删除，不长期堆积。
- **`evals/` 与 `tests/`**：修改流程规则或脚本时同步更新对应测试与回归用例。
- **`reports/`**：存放 `evaluate.py` 等本地生成的检查报告（已忽略）。

### 创作工作区（路径简短英文，内容清晰中文）
- **顶层固定 3 个目录**：
  - `.content-remix/`：账号定位、偏好、暂用画风、真实案例及自动同步的 `topic-history.json`。
  - `refs/<对标主题>/`：共享对标资料，固定包含 `raw/`、`对标分析.md`、`标题方案.md`、`记录/`（可选）。同一对标只存一份，不复制到文章目录。
  - `posts/<YYYYMMDD-简短主题>/`：单篇原创文章，固定包含 `创作资料/`、`发布文案.md`、`创作提示词.md`、`记录/`、`图片/`（可选）。
- **禁止版本后缀与冗余备份**：不使用 `-v2`、`-最终版`、`backup/`、`old/` 等命名；过程文件（如 `.tmp/`、临时草稿）用完即删。

## 3. 单一真相源与维护闭环

1. **不手改派生文件**：
   - 改文案/画面只改 `创作资料/cards.json`，由 `build_prompt.py` 重新编译 `创作约束.md` 和 `创作提示词.md`。
   - 新增或删除文章后，运行 `project_memory.py sync --workspace <工作区>` 更新 `topic-history.json`。
   - 不直接编辑 `.agents/` 或 `.claude/` 下的安装副本，所有 Skill 修改只在源码仓完成。
2. **会话目录分离**：日常写文章在工作区目录打开会话；开发或修改 Skill 在源码仓打开会话。
3. **单篇例外不污染全局**：仅针对某篇的要求记在文章目录或 `project:posts/...` 范围，不随意改写全局定位与风格。
4. **修改 Skill 后固定检查与同步**：

```bash
python3 -m unittest discover -s tests -v
python3 scripts/evaluate.py --out reports/creative-evaluation.md
(cd workspace && bash ../install.sh all --force)
```
