# 豆包 Work 接入说明（小白版）

## 第一步：安装这个 Skill

1. 整个 `guide-benchmark-monitor` 文件夹就是 Skill，保持内部 `SKILL.md`、`scripts/`、`references/`、`config.example.json` 的层级不变，不要拆散。
2. 从仓库下载或克隆本项目后，文件夹位置即为本 Skill 目录。
3. 要作为常驻技能被豆包 Work 自动识别，把整个文件夹复制到用户 Skills 目录。本机已观测到的用户技能目录：
   - `~/.agents/skills/`
   - `~/Doubao/skills/`
   - `~/.doubao/agent_mode/workspace/.user_skills/`
4. ✅ **待核实**：豆包 Work 官方文档中"自定义 Skill 文件夹加载路径"的准确位置；上表为本机实测存在的目录，优先按客户端内技能管理入口的提示放置。

## 第二步：在对话里第一次调用

打开豆包 Work，在对话框直接发：

> 请使用 guide-benchmark-monitor Skill 帮我监控对标博主

也可以指定博主：

> 请使用 guide-benchmark-monitor Skill 帮我监控姜胡说的抖音新作品

## 第一次调用会看到什么

🤖 AI 先运行自检脚本，逐项输出结果（顺序固定）：

1. ✅ Get 笔记 CLI 是否安装
2. ✅ Get 笔记是否登录
3. ✅ TikHub API Key 是否已配置
4. ✅ 飞书是否已授权登录

- 全部通过 ✅：AI 继续自动建飞书表、建知识库、订阅博主、抓取写入、登记定时任务。
- 某一项缺失：**只弹出这一项的最小动作**，不会一次甩出完整步骤清单；你补完回复"继续"，AI 再自检下一项。

## 你本人只需要做四件事 👤

其余动作（建表、建知识库、订阅、抓取、对齐去重、写表、建定时任务）全部由 🤖 AI 调脚本完成：

1. 👤 准备梯子。
2. 👤 注册并登录 TikHub，创建 API Key 后填进 `config.json` 或环境变量。
3. 👤 完成 Get 笔记浏览器授权（AI 发起 `getnote auth login`，你在弹窗里点同意即可；凭证自动保存，不需要去开放平台建 Key）。
4. 👤 完成飞书授权。

## 常用命令（🤖 AI 后台执行，你一般不用手敲）

```
# 跑一轮完整同步
python3 scripts/weekly_sync.py --blogger 姜胡说

# 自检 + 预演，不写飞书
python3 scripts/weekly_sync.py --dry-run

# 用内置示例数据跑通链路
python3 scripts/weekly_sync.py --mock

# 单独跑自检
python3 scripts/precheck.py

# 安装每周五 10:00 定时任务
python3 scripts/schedule_task.py --install
```

想让 AI 代做时，直接发一段话即可，例如"帮我跑一轮对标博主同步"。
