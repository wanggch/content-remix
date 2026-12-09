# 项目规范

本规范用于保持 `content-remix` Skill 源码仓与个人创作工作区的长期整洁。改动 Skill 前先读一遍；规范本身有变化时，在这里改，不在其他文档里另写一份。

## 1. 两层边界

- **Skill 源码仓（本仓库根目录）**：只存放可复用的 Skill 代码、规则、测试与文档（`SKILL.md`、`README.md`、`install.sh`、`pyproject.toml`、`requirements.txt`、`scripts/`、`references/`、`evals/`、`tests/`、`docs/`）。
- **创作工作区**：一个账号一个工作区，不同账号的定位、偏好与历史选题互不共用（宝妈贴图账号用 `workspace/`，长文账号用 `workspace-longform/`）。存放个人账号记忆（`.content-remix/`）、对标库（`refs/`）、原创文章（`posts/`）、汇总报告（`reports/`）及通过 `install.sh` 安装的本地副本（`.agents/`、`.claude/`）。
- 个人数据、本地安装副本与生成报告统一由 `.gitignore` 忽略（`workspace/`、`workspace-*/`、`.agents/`、`.claude/`、`dist/`、`reports/`），不提交进源码仓。
- **会话分离**：日常写文章在工作区目录打开会话；开发或修改 Skill 在源码仓打开会话。

## 2. 目录与命名

### Skill 源码仓（英文、`kebab-case`；Python 文件用 `snake_case`）

| 目录 | 放什么 | 不放什么 |
|---|---|---|
| 根目录 | 入口与基础配置 | 散落说明、临时草稿、生成的报告 |
| `scripts/` | 现行有效的命令行脚本和共用模块 | 废弃或实验性脚本（直接删除） |
| `references/` | 代理执行时读取的规则与模板 | 面向维护者的说明 |
| `evals/` | 回归案例：`cases.json` 供脚本使用，`*.md` 为语义复核正反例 | 真实用户作品 |
| `tests/` | 离线单元测试，共用辅助函数在 `tests/helpers.py` | 需要联网或真实 `agy` 的测试 |
| `docs/` | 面向维护者的流程图、规范、迭代计划 | 代理运行时规则 |
| `reports/` | `evaluate.py` 等本地生成的报告（已忽略） | — |

### 创作工作区（路径简短，内容用中文）

- **顶层固定 3 个目录**：
  - `.content-remix/`：账号定位、偏好、暂用画风、真实案例、复核模型配置（`config.json`）及自动同步的 `topic-history.json`。
  - `refs/<对标主题>/`：共享对标资料，固定包含 `raw/`、`对标分析.md`、`标题方案.md`、`记录/`（可选）。同一对标只存一份，不复制到文章目录。
  - `posts/<YYYYMMDD-简短主题>/`：单篇原创文章，固定包含 `创作资料/`、`发布文案.md`、`创作提示词.md`、`记录/`、`图片/`（可选）。
- **禁止版本后缀与冗余备份**：不使用 `-v2`、`-最终版`、`backup/`、`old/` 等命名；过程文件（如 `.tmp/`、临时草稿）用完即删。
- 只支持上述现行结构，脚本不做旧结构识别或迁移。

## 3. 单一真相源与维护闭环

1. **不手改派生文件**：
   - 改文案或画面只改 `创作资料/cards.json`，由 `build_prompt.py` 重新编译 `创作约束.md` 和 `创作提示词.md`。
   - 标题库的“状态”“已关联文章目录”两列、`topic-history.json` 由 `project_memory.py sync` 生成。新增或删除文章后运行一次。
   - 不直接编辑 `.agents/` 或 `.claude/` 下的安装副本，所有 Skill 修改只在源码仓完成。
2. **单篇例外不污染全局**：只针对某篇的要求记在文章目录或 `project:posts/...` 范围，不随意改写全局定位与风格。
3. **每条规则只写一处**：运行时规则写在 `SKILL.md` 或 `references/`，其他文档只放链接。`README.md` 只讲安装、结构和命令。

## 4. 代码规范

- **运行时只用 Python 标准库**，最低 Python 3.10。不新增第三方依赖；开发工具（ruff）通过 `uvx` 临时运行，配置在 `pyproject.toml`。
- **格式与检查**：提交前 `uvx ruff format scripts tests` 和 `uvx ruff check scripts tests` 必须通过。字符串统一双引号，行宽 120。
- **路径**：工作区、对标、文章内的文件路径统一从 `scripts/project_paths.py` 取常量，不在各脚本里硬写 `创作资料/...` 等字符串。只属于单个脚本的文件（如 `记录/发布数据.json`）可在该脚本顶部定义常量。
- **JSON 读写**：统一用 `scripts/fileio.py` 的 `read_json_object` / `write_json`（UTF-8、保留中文、缩进 2、末尾换行、原子写入）。读写文本一律显式 `encoding="utf-8"`。
- **脚本结构**：
  - 命令行脚本以 `#!/usr/bin/env python3` 开头并设可执行权限；共用模块（`project_paths.py`、`fileio.py`）不加。
  - 文件首行 docstring 用中文一句话说明用途，`argparse` 的 `description` 直接复用它或写同样含义的中文。
  - 每个脚本提供 `main() -> int`，以 `raise SystemExit(main())` 结尾；核心逻辑写成可导入的函数，便于测试。
  - 加 `from __future__ import annotations`，公开函数写类型注解。
- **错误与退出码**：`0` 成功；`1` 检查未通过（如有 FAIL、复核未返回）；`2` 输入或数据错误。可预期的错误捕获后用中文输出到 stderr，不抛出调用栈。
- **注释**：用中文，只解释“为什么”，不复述代码。
- **不调用模型或生图 API**：除 `review_agy.py` 调用本机 `agy` 外，脚本不发起任何模型调用。

## 5. 文档规范

- 中文与英文、数字之间加一个空格，例如“使用 `cards.json` 的 `cover.hook`”“发布后 24 小时”。
- 文件名、路径、命令、字段名、脚本名用反引号包裹。
- 标题层级从 `#` 开始，不跳级；列表、表格优先于大段文字。
- 规则写正面要求（“做什么”），少写历史纠偏；历史沿革写进提交信息或 `docs/iteration-plan.md`，不进运行时规则。
- 新增或删除 `references/`、`docs/` 文件时，同步更新 `README.md` 的「文档索引」。
- 示例命令统一用 `$WORKSPACE`、`$REFERENCE`、`$PROJECT`、`$SKILL_DIR` 占位。

## 6. 测试规范

- 运行：`python3 -m unittest discover -s tests -v`，全部离线、使用临时目录，不读写真实工作区。
- 文件命名 `tests/test_<功能>.py`；构造示例数据、加载脚本、调用命令行统一用 `tests/helpers.py`。
- 修改流程规则或脚本时同步更新对应测试与 `evals/` 回归案例。
- 断言文档措辞的测试只保留关键约束，避免每次调整措辞都要改测试。

## 7. 提交规范

- 提交信息用中文，格式 `<类型>: <一句话说明>`，类型取 `feat`、`fix`、`refactor`、`docs`、`test`、`chore`。
- 一次提交只做一类事；纯格式化与逻辑改动分开提交。
- 不提交工作区、安装副本、报告和密钥文件。

## 8. 修改 Skill 后的固定检查

```bash
python3 -m unittest discover -s tests -v
uvx ruff check scripts tests && uvx ruff format --check scripts tests
python3 scripts/evaluate.py --out reports/creative-evaluation.md
python3 scripts/quality_check.py --workspace workspace     # 确认现有作品不受影响
(cd workspace && bash ../install.sh all --force)
```
