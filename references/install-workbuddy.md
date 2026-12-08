# WorkBuddy 接入说明（小白版）

> 说明：WorkBuddy 属腾讯系客户端。本 Skill 不操作 WorkBuddy 的图形界面；以下为文件与对话层面的接入口径。

## 第一步：安装这个 Skill

1. 整个 `guide-benchmark-monitor` 文件夹即为 Skill，内部 `SKILL.md`、`scripts/`、`references/`、`config.example.json` 保持不变。
2. ✅ **待核实**：WorkBuddy 加载自定义 Skill / 本地技能的具体目录与注册入口，未取得官方文档；核实前先把文件夹保留在项目目录下，由对话引用。
3. Get 笔记侧已实测：`getnote capabilities` 可识别到 WorkBuddy 平台；把 Get 笔记接入 WorkBuddy 的入口为 `getnote setup --target WorkBuddy`（先 `getnote update` 到 v1.6.0+；该命令在 WorkBuddy 环境下的最终效果待复核）。

## 第二步：在对话里第一次调用

打开 WorkBuddy，在对话框直接发：

> 请使用 guide-benchmark-monitor Skill 帮我监控对标博主

## 第一次调用会看到什么

🤖 AI 先跑自检，依次检查：✅ Get 笔记安装、✅ Get 笔记登录、✅ TikHub Key、✅ 飞书授权。缺哪一项，只给那一项的最小补救动作；你补完回复"继续"后再继续。

## 你本人只需要做四件事 👤

1. 👤 准备梯子。
2. 👤 注册 TikHub 并创建 API Key，填入 `config.json` 或环境变量。
3. 👤 完成 Get 笔记浏览器授权（AI 发起 `getnote auth login`；凭证自动保存，不需要去开放平台建 Key）。
4. 👤 完成飞书授权。

建表、订阅、抓取、写表、定时任务均由 🤖 AI 调脚本完成。

## 常用命令（🤖 AI 后台执行）

```
python3 scripts/weekly_sync.py --blogger 姜胡说
python3 scripts/weekly_sync.py --dry-run
python3 scripts/weekly_sync.py --mock
python3 scripts/precheck.py
python3 scripts/schedule_task.py --install
```

## 待核实清单

- WorkBuddy 自定义 Skill 的存放目录、加载方式与对话内触发词规则。
- WorkBuddy 内 TikHub MCP / Get 笔记 MCP 的添加入口与配置写法。
- WorkBuddy 本地定时任务支持方式（本 Skill 的定时脚本面向 macOS launchd；WorkBuddy 侧定时以其自身任务能力为准）。
