# cards.json：统一创作数据

`schema_version: 2`。人物、画风、版式、逐图画面和准确文案都在这一个文件里维护。`build_prompt.py` 由它生成 `创作资料/创作约束.md` 和唯一的 `创作提示词.md`，逐图提示词不单独成文件。

## 示例

下面只演示单卡的数据形状，内容需按本篇重写。图数以已确认的大纲为准，画幅默认每张独立 3:4。

```json
{
  "schema_version": 2,
  "title": "让对方先吃完这顿饭",
  "audience": "共同育儿的成年伴侣",
  "theme": "用接手照护行动留出吃饭时间",
  "content_structure": "parallel",
  "characters": "两位成年伴侣与婴儿，具体外貌与衣服需完整描述",
  "style_guide": "白底家庭卡通、清晰黑线、低饱和暖色块",
  "scene_policy": "并列生活场景，可跨时空；同一人物发型与服装固定",
  "layout": "上部气泡、中部人物、下部解释；文字黑色、清晰、留足安全边距",
  "aspect_ratio": "3:4",
  "scene_tags": ["餐桌", "共同育儿"],
  "action_tags": ["接过婴儿", "坐下吃饭"],
  "format_contract": {
    "structure": {"source": "parallel", "target": "parallel", "evidence": "原文第1—4图各为独立建议"},
    "text_layers": {"source": "气泡＋解释", "target": "气泡＋解释", "evidence": "原文第1图上下文字区"},
    "caption_length": {"source": "观察到单图约80—110字符", "target": "保留相近阅读量", "evidence": "实际读到的气泡和解释", "min_chars": 80, "max_chars": 110},
    "tone": {"source": "口语话术与生活举例", "target": "口语话术与生活举例", "evidence": "原文第2图对话与解释"},
    "visual": {"source": "白底家庭卡通", "target": "白底家庭卡通，新角色与动作", "evidence": "已实际查看的原图"}
  },
  "cards": [
    {
      "index": 1,
      "role": "让照护者安心吃饭",
      "scene": "伴侣站在小餐桌旁稳妥抱起婴儿，另一位坐下继续吃饭；仅画必要餐具，动作与视线自然，文字区不遮挡人物。",
      "bubble_text": "你先吃，我来抱。",
      "body_text": "饭端上桌后，接过孩子，让忙着照护的对方坐下来。",
      "caption": "你先吃，我来抱。\n饭端上桌后，接过孩子，让忙着照护的对方坐下来。",
      "alt": "一位伴侣抱着婴儿，另一位坐在餐桌旁吃饭。"
    }
  ]
}
```

## 整篇字段

- `content_structure`：`parallel`／`story`／`contrast`／`tutorial` 四选一，显式写明，结构由它决定而非卡片顺序。
- `scene_policy`：写明哪些要统一、哪些可以变化；各结构的连续性要求见 `chatgpt-prompt-template.md`。
- `characters`、`style_guide`、`layout`：各自完整具体、可单独阅读，每处都写全，避免“同上”“见本地文件”。
  - `layout` 写明文字位置、字号层级、字体风格、对比度和安全边距；
  - `style_guide` 只写画风，人物、准确文案和整段版式各归其字段。

## format_contract

五个维度（`structure`、`text_layers`、`caption_length`、`tone`、`visual`）都要有 `source`、`target`、`evidence`。

- **结构**：`structure.source` 取四种结构之一或 `unknown`；`target` 必须等于 `content_structure`。结构与对标不同时，写 `change_reason` 并引用用户的要求。
- **其他维度的主动改动**：同样写 `change_reason`。原创体现在新的问题、场景和动作上，替换词语只算改写。
- **素材缺失**：`source` 写 `unknown`，`evidence` 说明缺什么，`target` 写本次的创作选择。只记录真正观察到的东西。
- **篇幅**：`min_chars`、`max_chars` 是单图完整文案的字符数区间，含标点和换行，按实际样本确定，不同题材各自定。无法观察时，写明这是暂定目标。超出区间只提示复核，长解释可以保留。

分镜前可以把 `cards` 设为空数组，用 `--contract-only` 先生成约束；完整编译和交付检查要求 `cards` 非空。

## 逐图字段

每张都要有：连续整数 `index`，非空的 `role`、`scene`、`caption`、`alt`。

- `scene` 只描述当前这张画面；`caption` 只存完整、准确的入画文字。
- 提示词由脚本编译，卡片里不写 `image_prompt`。
- 每张表达一个主要观点，保留完整解释与生活细节，解释写成完整的话，而非标语。

### 文字区

新作有多个文字区时，用 `text_regions` 数组，每项含：

- `kind`：`heading`／`body`／`bubble`；
- `position`：明确位置，气泡要写明说话者；
- `text`：准确文字。

`caption` 必须严格等于各区 `text` 按数组顺序用一个换行拼接。编译器按行号输出分区，位置由 `position` 决定，解释可以放在任何位置。示例：

```json
[
  {"kind": "heading", "position": "顶部", "text": "观点标题"},
  {"kind": "body", "position": "标题下方", "text": "解释第一行\n解释第二行"},
  {"kind": "bubble", "position": "下方漫画中妻子头顶，尾指妻子", "text": "一句台词"}
]
```

其他两种写法：

- **旧版两区**：`bubble_text` + `body_text`，表示顶部气泡＋底部解释，`caption` 为二者换行拼接。只用于已有作品，无需迁移；同一张卡里不与 `text_regions` 混用。
- **单文字区**：只写 `caption`，位置写在 `layout` 里。

### 封面

可选 `cover`：`{"hook": "第1张中最能吸引点击的一段准确文字"}`。

贴图文章的第 1 张就是信息流封面。`hook` 必须是第 1 张 `caption` 里的原文，不额外加字；编译时只在第 1 张追加封面可读性要求。未设置时提示词不变，检查只给 INFO 提醒。

### 文本约束

字段里不留模板占位符，也不嵌入代码块分隔符。脚本原样使用文案，润色、缩句和标点都由主创在 JSON 里改定。

## 生成与修改

- `build_prompt.py --contract-only` 只生成 `创作资料/创作约束.md`；完整编译再生成 `创作提示词.md`。文章目录结构见 `SKILL.md` 的「约定」。
- 修改文案、人物或画面时，先改 JSON，再重新运行生成脚本。检查器会把生成文件与当前数据完整比对，手工改过或忘记重新生成都会报告不一致。
- 分镜说明、发布文案与 `cards.json` 的语义是否一致，仍需人工审查。
