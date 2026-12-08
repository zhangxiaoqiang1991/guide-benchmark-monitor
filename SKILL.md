---
name: guide-benchmark-monitor
description: 对标监控搭建向导（一键模式）：运行开始先检测环境并展示清单 → 得到大脑（原 Get 笔记）安装与授权 → 并行建飞书表/建知识库订阅/配定时任务 → 串行首次抓取对齐去重写入表格 → 给出表格链接、写入条数与下次自动运行时间。当用户要求监控/追踪对标博主、竞品抖音新作品，或采集对标账号点赞/评论/转发数据与口播稿时使用。适配豆包 Work 与 Codex。
---

# 对标监控搭建向导（guide-benchmark-monitor）

## AI 能做哪些 / 不能做哪些

| 👤 本人操作（只有这几件必须你来） | 🤖 AI 代做（其余全部自动完成） |
|---|---|
| 👤 准备梯子：访问 TikHub 需要代理，你先把网络环境准备好。 | 🤖 环境检测：开机自动逐项检查得到大脑、TikHub Key、飞书与运行依赖，✅/✗ 列清单展示。 |
| 👤 注册 TikHub：在 tikhub.io 注册账号、创建 API Key（AI 不替你注册、不替你充值付款）。 | 🤖 安装/升级得到大脑：未装或版本过低由 AI 后台安装、升级，你不用自己装任何东西。 |
| 👤 授权弹窗点同意：AI 发起得到大脑授权窗口，你点一下同意即可（凭证由 CLI 自动管理，不用去开放平台建 Key）。 | 🤖 建飞书表、建知识库并订阅博主、配置每周定时任务（三者并行，失败互不阻塞）。 |
| 👤 登录飞书：在客户端完成飞书授权，AI 才能读写多维表格。 | 🤖 抓取对齐：TikHub 拉元数据、得到大脑拉口播稿，按作品 ID 对齐合并；去重后批量写表。 |
| 👤 可选充值：TikHub 额度不够时，由你自行在官网套餐页付费。 | 🤖 断点续跑：每步状态落本地文件，失败只重做那一步；可随时查询每步状态。 |

> **对齐口径**：优先按抖音 aweme_id 严格对齐（得到大脑 REST 归档接口 `post_url` 带源作品分享链接，从中解析作品 ID）；个别拿不到源作品 ID 的，退化为「发布日期 + 标题」弱对齐，并在备注里标注「弱对齐」，弱对齐不等同严格对齐。旧行缺文稿时可补跑：`python3 scripts/collect_and_write.py --backfill-transcripts`，只补口播全文为空的行，不新增行、不覆盖已有文稿。
>
> **写入范围（默认行为）**：本表定位是「一个博主一条作品一行，同行带互动数据与口播全文」。默认只写入能对上抖音作品的行（有作品链接、点赞/评论/转发）；得到大脑里归档了、但 TikHub 拉不到元数据的纯文稿行（无链接、无互动数据）默认**不写**，需要时用 `--include-transcript-only`（或配置 `fetch.include_transcript_only: true`）才额外写入，这类行备注会标「纯文稿：缺作品链接与互动数据」。验收统计里 `interactive` 为有互动数据的行数，`transcript_only` 为纯文稿行数。

![你只需要做 2 件事](images/only-two-things.png)

## 一键流程（AI 按此调度）

![一键运行流程图：并行 / 串行](images/one-click-flow.png)

**开场主动说明**（运行开始先讲，不等用户确认）：

1. 🤖 我先自检环境；你只需要两件事 👤：给 TikHub API Key、在授权窗口点一下同意。
2. 🤖 得到大脑没装我来装、没登录我来发起授权；你不用自己装任何东西。
3. 🤖 授权就绪后，三件事同时并行：建飞书表、建知识库并订阅博主、配好每周定时任务。
4. 🤖 就绪后再串行跑首次抓取并写入表格，最后给你表格链接、写入条数、下次自动运行时间。

### 步骤边界

- **串行 0 · 环境检测**：自动检测并列出 ✅/✗ 清单——得到大脑是否已安装、命令是否可执行、是否已授权；TikHub Key 是否配置；飞书是否登录；Python 运行依赖是否齐全。
- **串行 1 · 得到大脑安装与授权**：阻塞后续订阅与取文稿，必须先完成。缺装/低版本由 AI 安装或升级；未登录由 AI 发起授权弹窗，用户点同意。
- **并行 2 · 互不依赖，并发执行**：
  - 🤖 建飞书表（`setup_base.py`）
  - 🤖 建知识库并订阅博主（`setup_kb.py`）
  - 🤖 配置每周定时任务（`schedule_task.py --install`）
  - 任一失败不阻塞其他两项。
- **串行 3 · 首次抓取并写入**：依赖并行阶段产物，执行 `collect_and_write.py`，对齐、去重、批量写表。
- **收尾 · 验收结果**：表格链接、本次写入条数、下次自动运行时间（默认每周五 10:00）。

## 默认预置（用户不改就用默认，不再追问）

- 对标博主：姜胡说，主页 `https://v.douyin.com/pK045khGTBA/`，sec_uid 已内置。
- 表格字段：视频标题、博主名称、视频链接、发布日期、口播全文、点赞数、评论数、转发数、作品ID、备注；去重键为作品 ID（抖音 aweme_id）。
- 定时：每周五 10:00 自动同步。
- 想改博主、时间或抓取条数，直接告诉 AI；不说就用默认。

## 常用命令（AI 后台执行）

```
# 一键全流程（说一句「帮我搭建对标监控」即触发）
python3 scripts/one_click.py

# 查看每步断点状态
python3 scripts/one_click.py --status

# 预演，不写飞书
python3 scripts/one_click.py --dry-run

# 内置示例数据跑通链路，不发网络请求
python3 scripts/one_click.py --mock

# 忽略断点状态，从头重跑
python3 scripts/one_click.py --force

# 只补口播全文为空的旧行（不新增行、不覆盖已有文稿）
python3 scripts/collect_and_write.py --backfill-transcripts
```

## 断点续跑

- 每步状态写入本地 `.state.json`（不入库、不打印明文）。
- 重跑时已 ✅ 通过的步骤自动跳过，只重做失败/未做的步骤。
- 查看状态：`python3 scripts/one_click.py --status`。

## 安装（一句话，由 AI 代做）

使用者不需要自己敲任何命令。把本仓库链接发给豆包 Work 或 Codex，再说一句：

> 帮我安装这个 Skill，并监控对标博主

AI 收到后按下面三步执行，不再向使用者追问安装细节：

1. **克隆到技能目录**（目录已存在时改为在该目录内执行 `git pull`）：
   - 豆包 Work：`~/Doubao/skills/guide-benchmark-monitor`
   - Codex：`~/.agents/skills/guide-benchmark-monitor`

   ```
   git clone https://github.com/zhangxiaoqiang1991/guide-benchmark-monitor.git <上面的目录>
   ```

2. **读取刚克隆目录里的 `SKILL.md`**，也就是本文件，并按「一键流程」执行。新装的 Skill 要在下次新开对话时才会被自动识别（**待实测**），所以当前对话里由 AI 直接读取本文件照做。
3. 首次运行需要使用者做两件事 👤：提供 TikHub API Key、在得到大脑授权窗口点一下同意；其余全部由 AI 完成。

如需手动安装，可使用同一条克隆命令。WorkBuddy 用户使用其自带的连接器即可，不需要本 Skill。

## 参考文档

- `references/install-platforms.md`：豆包 Work 与 Codex 接入步骤、首调所见与待实测项。
- `references/getnote-cli.md`：得到大脑（原 Get 笔记）安装、授权、命令与接口兜底说明。
- `references/tikhub-setup.md`：TikHub 注册、Key 配置、REST/MCP 口径与待核实项。

## 安全红线

- 所有密钥只从 `config.json` 或环境变量读取；脚本与交付文件不硬编码、不打印任何密钥明文；交付目录只保留 `config.example.json` 占位模板。
- 只读用户既有生产 Base，绝不写入；本 Skill 一律新建自己的测试/业务 Base。
- 不替用户注册新账号、不替用户充值付款；Key 一律打码。
- 不编造命令与页面路径；未实测的入口在 references 中标注"待核实/待实测"并写明卡点。
