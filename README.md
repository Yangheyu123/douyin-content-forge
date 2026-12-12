# 抖音多图外网素材雷达与内容工坊 (`douyin-content-forge`)

一个面向 **Muse**（同时兼容标准 Agent Skills 规范）的个人内容雷达 Skill：基于对标高赞模型与个人双尺子，从**外网全平台**发掘、核实并推送可直接交给 ChatGPT 写初稿的结构化多图文素材包与配图线索，同时支持对标爆款外网溯源升维与发布数据复盘。

## 分工定位

- **Muse（本 Skill）**：专注**外网全平台一手动态 Feed 推送**（GitHub、Hugging Face、Hacker News、Product Hunt、X、Reddit、Quanta/Nature/arXiv 等），输出高密度已核实素材包 + 真实配图源 + 切入角度；推送节奏交由 Muse 自身调度。
- **豆包**：负责国内平台信息检索（本 Skill 默认不主动抓国内平台，仅在你发来国内/对标爆款时做外网溯源升维）。
- **ChatGPT**：接手本 Skill 产出的结构化素材包，撰写多图文初稿。

## 目录结构

```text
douyin-content-forge/
├── skill.yaml                        # Muse 原生技能描述配置
├── SKILL.md                          # 主指令（含标准 YAML frontmatter、选料过滤、Feed 素材包规范与复盘闭环）
├── references/
│   ├── benchmark-evidence.md         # 对标量化证据（202条≥1000赞 / 74条≥5000赞）、外网选料原型与实测日志模板
│   └── source-radar.md               # 外网全平台信源地图、大众刚需关键词、配图抓手与降噪黑名单
└── scripts/
    └── post_log.py                   # 发布数据复盘、周配比监控与 Feed 去重台账脚本（纯 Python 标准库）
```

## 安装（请整目录部署，勿只复制单个 SKILL.md）

### Muse 自定义 Skill
将整个仓库目录放到 Muse 自定义技能目录下（保留 `skill.yaml`、`SKILL.md`、`references/` 和 `scripts/`）：

```bash
git clone https://github.com/Yangheyu123/douyin-content-forge.git ~/workspace/custom-skills/douyin_content_forge
```

### 其他支持 Agent Skills 标准的工具（如 ZCode / Antigravity / Claude Code）
同样整目录克隆到对应工具的 `skills/douyin-content-forge` 目录即可。

## 数据复盘与 Feed 去重脚本用法

```bash
# 1. Muse 推 Feed 前查看欠配类别与近期去重清单
python scripts/post_log.py status

# 2. 推送 Feed 后登记去重台账
python scripts/post_log.py seen-add --type A --topic "开源格式转换工具" --url "https://github.com/example/repo"

# 3. 检查某项目/概念是否已推过或已发布
python scripts/post_log.py seen-check --query "example/repo"

# 4. 记录新发布作品数据
python scripts/post_log.py add --title "标题" --type A --plays 400 --likes 30 --collects 12 --comments 3 --shares 2 --followers 2 --score 8 --hook 反常识

# 5. 24h / 72h / 7d 数据增长后覆盖更新（不产生重复行）
python scripts/post_log.py update --title "标题" --plays 3200 --likes 210 --collects 160 --comments 18 --shares 24 --followers 19

# 6. 每满 14 条跑复盘报告（按类型看中位数与近两周配比偏离）
python scripts/post_log.py report --last 14
```

默认数据保存在 `~/workspace/douyin-content/post-log.csv` 及同目录 `feed-seen.csv`，可通过 `--log` / `--seen` 自定义路径。
