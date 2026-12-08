# guide-benchmark-monitor（对标监控搭建向导）

## 这是什么

一个 AI Agent Skill，用来一键搭建并运行「对标博主监控」：自动自检环境、在飞书多维表格建表、在 Get 笔记订阅博主、抓取抖音作品元数据与口播全文、按作品 ID 去重写表，并登记每周定时同步。首版适配豆包 Work 与 WorkBuddy 两个平台。

能由 AI 代做的环节全部由脚本完成；使用者只需要完成注册、授权、登录这类必须本人操作的动作。

## 怎么安装

1. 把整个 `guide-benchmark-monitor` 文件夹放到 AI 客户端的用户技能目录（本机已观测到的目录：`~/.agents/skills/`、`~/Doubao/skills/`、`~/.doubao/agent_mode/workspace/.user_skills/`；具体以客户端技能管理入口为准）。
2. 首次使用前，把 `config.example.json` 复制为 `config.json`（真实密钥只填在本地 `config.json`，不要提交、不要外传）。

## 怎么使用

在对话里直接说：

> 请使用 guide-benchmark-monitor Skill 帮我监控对标博主

也可以指定博主：

> 请使用 guide-benchmark-monitor Skill 帮我监控姜胡说的抖音新作品

常用命令（由 AI 在后台执行）：

```
# 跑一轮完整同步
python3 scripts/weekly_sync.py --blogger 姜胡说

# 自检 + 流程预演，不写飞书
python3 scripts/weekly_sync.py --dry-run

# 用内置示例数据跑通链路
python3 scripts/weekly_sync.py --mock

# 单独跑自检
python3 scripts/precheck.py

# 安装每周五 10:00 定时任务
python3 scripts/schedule_task.py --install
```

流程：逐项自检 → 建飞书表 → 建知识库并订阅博主 → 抓取对齐去重写入 → 登记定时任务。自检缺哪一项，只提示那一步，补齐后回复"继续"再进行下一项。

## 需要本人做的几件事 👤

1. 准备梯子：访问 TikHub 需要代理。
2. 注册 TikHub：在 https://tikhub.io 注册并创建 API Key，填入 `config.json` 的 `tikhub_api_key` 或环境变量 `TIKHUB_API_KEY`（AI 不代注册、不代付款）。
3. 授权登录 Get 笔记：由 AI 发起 `getnote auth login`，在弹出的浏览器完成授权；凭证自动保存，不需要去开放平台手动建 Key。
4. 登录飞书：在客户端完成飞书授权。
5. 可选：TikHub 额度不足时自行在官网套餐页充值。

## 目录结构

```
guide-benchmark-monitor/
  SKILL.md                  # 主流程：自检 → 补齐 → 建表 → 订阅 → 抓取 → 写表 → 定时
  config.example.json       # 配置模板（占位符，不含真实值）
  scripts/
    precheck.py             # 逐项自检，输出缺项及对应补救说明
    setup_base.py           # 新建飞书 Base 与表并回写坐标
    setup_kb.py             # 创建 Get 笔记知识库并订阅博主
    collect_and_write.py    # 抓取 + 对齐 + 去重 + 写入飞书
    weekly_sync.py          # 定时入口（编排上述步骤）
    schedule_task.py        # macOS launchd 定时任务安装/验证/卸载
  references/
    install-doubao-work.md  # 豆包 Work 接入说明
    install-workbuddy.md    # WorkBuddy 接入说明
    getnote-cli.md          # Get 笔记 CLI 安装、登录、命令与兜底接口
    tikhub-setup.md         # TikHub 注册、Key 配置、REST/MCP 口径
```

## 安全说明

- 脚本内不硬编码任何密钥；密钥只从 `config.json` 或环境变量读取。
- `config.json` 已在 `.gitignore` 中，不入库、不打印明文。
- 不替用户注册新账号、不替用户充值付款；Key 一律打码。
