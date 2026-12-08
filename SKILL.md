---
name: guide-benchmark-monitor
description: 对标监控搭建向导：环境逐项自检 → 建飞书多维表 → Get 笔记订阅博主 → 抓取抖音作品元数据与口播全文 → 按作品 ID 去重写入表格 → 登记周度定时任务。当用户要求监控/追踪对标博主、竞品抖音新作品，或采集对标账号点赞/评论/转发数据与口播稿时使用。首版适配豆包 Work 与 WorkBuddy 两个平台。
---

# 对标监控搭建向导（guide-benchmark-monitor）

## AI 能做哪些 / 不能做哪些

| 👤 本人操作（只有这几件必须你来） | 🤖 AI 代做（其余全部自动完成） |
|---|---|
| 👤 准备梯子：访问 TikHub 需要代理，你先把网络环境准备好。 | 🤖 环境自检：逐项检查工具是否装好、是否登录，缺哪项只提示哪一项。 |
| 👤 注册 TikHub：在 tikhub.io 注册账号、创建 API Key（AI 不替你注册、不替你充值付款）。 | 🤖 建飞书表：新建「对标监控」Base 与表，字段一次配齐，坐标写回配置。 |
| 👤 授权登录 Get 笔记：执行登录命令后在弹出的浏览器里完成授权（CLI 自动管理凭证，不需要你去开放平台建 Key）。 | 🤖 建知识库并订阅博主：在 Get 笔记建知识库、订阅指定抖音博主，回写订阅坐标。 |
| 👤 登录飞书：在客户端完成飞书授权，AI 才能读写多维表格。 | 🤖 抓取与对齐：TikHub 拉元数据、Get 笔记拉口播稿，按作品 ID 对齐合并。 |
| 👤 可选充值：TikHub 额度不够时，由你自行在官网套餐页付费。 | 🤖 去重写表：对照表现有作品 ID 去重，新增行批量写入飞书。 |
|  | 🤖 登记定时任务：按每周五 10:00 安装定时同步，可做一次性触发验证并清理临时任务。 |

## 目录与配置

- 脚本：`scripts/`；参考文档：`references/`。
- 配置模板：`config.example.json`。首次运行由 AI 复制为 `config.json`；`config.json` 不入库、不打印明文，交付目录里只保留模板占位符。
- 密钥读取顺序：`config.json` → 环境变量 → 本机 Get 笔记 CLI 配置（登录后自动生成，无需手动填 Key）。

## 主流程（AI 按顺序执行）

### 1. 逐项自检（缺一项只给那一步说明）

自检命令（AI 后台执行）：

```
python3 scripts/precheck.py
```

检查顺序与缺项处理：

1. ✅ Get 笔记 CLI 安装：缺项时 AI 后台安装；对用户只发一句提示——"请对我说：帮我安装 Get 笔记 CLI"。
2. ✅ Get 笔记登录：缺项时 AI 执行 `getnote auth login` 并唤起浏览器，请你在浏览器完成授权；对用户只发这一步。
3. ✅ TikHub API Key：缺项时引导你在 tikhub.io 注册建 Key，填入 `config.json` 的 `tikhub_api_key`（或环境变量 `TIKHUB_API_KEY`）；见 `references/tikhub-setup.md`。
4. ✅ 飞书授权登录：缺项时请你在客户端重新完成飞书授权。

未通过前不进入后续步骤；自检全部通过 ✅ 再继续。

### 2. 🤖 建飞书表

```
python3 scripts/setup_base.py
```

新建「对标监控」Base 与表，字段：视频标题、博主名称、视频链接、发布日期、口播全文、点赞数、评论数、转发数、作品ID、备注；去重键为作品 ID（抖音 aweme_id）。建好后把 `base_token`/`table_id` 写回 `config.json`。幂等：已有坐标先校验，不重复建。

### 3. 🤖 建知识库并订阅博主

```
python3 scripts/setup_kb.py --blogger 姜胡说
```

在 Get 笔记创建知识库（`getnote kb create`）并订阅抖音博主（`getnote kb blogger-follow`），回写 `topic_id`/`follow_id`。要求 getnote CLI v1.6.0+；旧版先由 AI 执行 `getnote update` 升级后重试。

### 4. 🤖 抓取、对齐、去重、写入

```
python3 scripts/collect_and_write.py --blogger 姜胡说
```

- TikHub 拉作品元数据（标题/发布日期/点赞/评论/转发/链接），失败重试 4 次。
- Get 笔记优先用 CLI 命令取归档内容与口播全文，CLI 不可用时走开放接口兜底；按 aweme_id 对齐合并。
- 读飞书表现有作品 ID 去重，新增行批量写入（每批 100 条）。

### 5. 🤖 登记定时任务

```
python3 scripts/schedule_task.py --install
```

macOS 下安装 LaunchAgent，每周五 10:00 跑 `weekly_sync.py`。一次性触发验证：`python3 scripts/schedule_task.py --validate-once`（约 1 分钟后触发，校验日志后自动清理临时任务）。卸载：`--uninstall`。

> 本脚本只管理本 Skill 自己的任务，不改动用户已有的云端每周五 10:00 生产任务。

## 最终执行命令

```
# 跑一轮完整同步
python3 scripts/weekly_sync.py --blogger 姜胡说

# 自检 + 流程预演（不写飞书）
python3 scripts/weekly_sync.py --dry-run

# 用内置示例数据跑通链路（不发网络请求）
python3 scripts/weekly_sync.py --mock
```

## 给用户的话（一次只发一条，不甩长清单）

- 装工具/建表/订阅/抓取/写表/定时：直接让 AI 做，例如发"请使用 guide-benchmark-monitor Skill 帮我监控姜胡说的抖音新作品"。
- 需要你本人的动作时，AI 一次只提一条；补完回复"继续"，再进行下一项。

## 参考文档

- `references/install-doubao-work.md`：豆包 Work 放置目录、首次对话调用、首调自检所见。
- `references/install-workbuddy.md`：WorkBuddy 接入口径与待核实项。
- `references/getnote-cli.md`：Get 笔记安装、登录、命令与接口兜底说明。
- `references/tikhub-setup.md`：TikHub 注册、Key 配置、REST/MCP 口径与待核实项。

## 安全红线

- 所有密钥只从 `config.json` 或环境变量读取；脚本与交付文件中不硬编码、不打印任何密钥明文；交付目录只保留 `config.example.json` 占位模板。
- 只读用户既有生产 Base，绝不写入；本 Skill 一律新建自己的测试/业务 Base。
- 不替用户注册新账号、不替用户充值付款；Key 一律打码。
- 不编造命令与页面路径；未实测的入口在 references 中标注"待核实/待实测"并写明卡点。
