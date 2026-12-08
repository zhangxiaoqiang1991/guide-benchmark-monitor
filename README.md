# guide-benchmark-monitor（对标监控搭建向导）

## 这是什么

一个 AI Agent Skill，一键搭建并运行「对标博主监控」：开机自动检测环境清单 → 装好并授权得到大脑（原 Get 笔记）→ 并行建飞书表 / 建知识库订阅博主 / 配定时任务 → 串行首次抓取对齐去重写表 → 给出表格链接、写入条数与下次自动运行时间。适配豆包 Work 与 Codex。

能由 AI 代做的环节全部由脚本完成；使用者只做注册、授权、登录这类必须本人操作的动作，全程不再反复提问。

## 怎么安装

一条命令克隆并接入公共技能目录：

```
git clone https://github.com/zhangxiaoqiang1991/guide-benchmark-monitor.git ~/guide-benchmark-monitor && mkdir -p ~/.agents/skills && ln -sfn ~/guide-benchmark-monitor ~/.agents/skills/guide-benchmark-monitor
```

- 豆包 Work：放到其用户技能目录（已观测 `~/.agents/skills/`、`~/Doubao/skills/`、`~/.doubao/agent_mode/workspace/.user_skills/`；官方加载路径待实测）。
- Codex：读取公共目录 `~/.agents/skills/guide-benchmark-monitor`（接入方式待实测）。
- WorkBuddy 用户使用自带的连接器即可。

## 怎么使用

在对话里直接说一句：

> 帮我搭建对标监控

也可以指定博主：

> 请使用 guide-benchmark-monitor Skill 帮我监控姜胡说的抖音新作品

### 运行时会发生什么

1. 🤖 开机先检测环境并列出 ✅/✗ 清单：得到大脑安装/命令可执行/授权、TikHub Key、飞书登录、Python 依赖。
2. 🔁 串行：得到大脑未装由 AI 安装，命令异常由 AI 升级；未登录由 AI 发起授权弹窗。
3. ⚡ 并行：建飞书表、建知识库并订阅博主、配置每周定时任务（互不依赖，失败互不阻塞）。
4. 🔁 串行：首次抓取、对齐、去重、写入表格。
5. 📋 收尾：给出表格链接、本次写入条数、下次自动运行时间（默认每周五 10:00）。

常用命令（由 AI 在后台执行）：

```
# 一键全流程
python3 scripts/one_click.py

# 查看每步断点状态
python3 scripts/one_click.py --status

# 预演，不写飞书
python3 scripts/one_click.py --dry-run

# 示例数据跑通链路，不发网络请求
python3 scripts/one_click.py --mock

# 只补口播全文为空的旧行（不新增行、不覆盖已有文稿）
python3 scripts/collect_and_write.py --backfill-transcripts
```

对齐口径：优先按抖音作品 ID（aweme_id）严格对齐；拿不到源作品 ID 时退化为「发布日期 + 标题」弱对齐并在备注标注，弱对齐不等同严格对齐。

写入范围：默认只写能对上抖音作品的行（带作品链接与点赞/评论/转发）；得到大脑里有、但 TikHub 拉不到元数据的纯文稿行默认不写，加 `--include-transcript-only`（或配置 `fetch.include_transcript_only: true`）才额外写入。统计中 `interactive`=有互动数据行数，`transcript_only`=纯文稿行数。

断点续跑：每步状态写本地 `.state.json`；重跑自动跳过已通过步骤，只重做失败/未做的步骤。

## 需要本人做的几件事 👤

1. 准备梯子：访问 TikHub 需要代理。
2. 注册 TikHub：在 https://tikhub.io 注册并创建 API Key，填入 `config.json` 的 `tikhub_api_key` 或环境变量 `TIKHUB_API_KEY`（AI 不代注册、不代付款）。
3. 授权得到大脑：AI 发起 `getnote auth login`，在弹出的授权窗口点一下同意；凭证自动保存，不需要去开放平台手动建 Key。
4. 登录飞书：在客户端完成飞书授权。
5. 可选：TikHub 额度不足时自行在官网套餐页充值。

## 目录结构

```
guide-benchmark-monitor/
  SKILL.md                  # 主流程、并行/串行边界、断点续跑与安全红线
  config.example.json       # 配置模板（占位符，不含真实值）
  images/                   # 配套示意图（两件事 / 一键流程图）
  scripts/
    one_click.py            # 一键总入口：检测 → 授权 → 并行 → 串行 → 验收
    precheck.py             # 逐项自检与缺项补救说明
    setup_base.py           # 新建飞书 Base 与表并回写坐标
    setup_kb.py             # 创建得到大脑知识库并订阅博主
    collect_and_write.py    # 抓取 + 对齐 + 去重 + 写入飞书
    schedule_task.py         # macOS launchd 定时任务安装/验证/卸载
    _common.py              # 默认值预置、配置读取、脱敏、断点状态
  references/
    install-platforms.md    # 豆包 Work / Codex 接入说明
    getnote-cli.md          # 得到大脑安装、授权、命令与兜底接口
    tikhub-setup.md         # TikHub 注册、Key 配置、REST/MCP 口径
```

## 安全说明

- 脚本内不硬编码任何密钥；密钥只从 `config.json` 或环境变量读取。
- `config.json`、`.state.json` 已在 `.gitignore` 中，不入库、不打印明文。
- 不替用户注册新账号、不替用户充值付款；Key 一律打码。
