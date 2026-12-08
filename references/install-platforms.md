# 平台接入说明（豆包 Work / Codex）

本 Skill 只适配豆包 Work 与 Codex 两个平台。

## 通用安装（一条命令）

克隆仓库并接入公共技能目录：

```
git clone https://github.com/zhangxiaoqiang1991/guide-benchmark-monitor.git ~/guide-benchmark-monitor && mkdir -p ~/.agents/skills && ln -sfn ~/guide-benchmark-monitor ~/.agents/skills/guide-benchmark-monitor
```

## 豆包 Work

1. 整个 `guide-benchmark-monitor` 文件夹就是 Skill，保持 `SKILL.md`、`scripts/`、`references/`、`config.example.json`、`images/` 层级不变，不要拆散。
2. 已观测到的用户技能目录：`~/.agents/skills/`、`~/Doubao/skills/`、`~/.doubao/agent_mode/workspace/.user_skills/`。
3. ✅ **待实测**：豆包 Work 官方"自定义 Skill 文件夹加载路径"的准确位置；优先按客户端内技能管理入口的提示放置。

### 第一次调用

打开豆包 Work，对话框直接发：

> 请使用 guide-benchmark-monitor Skill 帮我监控对标博主

也可以指定博主：

> 请使用 guide-benchmark-monitor Skill 帮我监控姜胡说的抖音新作品

## Codex

1. Codex 读取公共目录 `~/.agents/skills/guide-benchmark-monitor`，上面的通用安装命令已完成接入。
2. ✅ **待实测**：Codex 侧识别本地 Skill 与触发词的具体方式，以 Codex 实际加载结果为准。

## 运行开始会看到什么

🤖 AI 先自动检测环境并列出 ✅/✗ 清单：得到大脑是否已安装、命令是否可执行、是否已授权；TikHub Key 是否配置；飞书是否登录；Python 运行依赖是否齐全。

- 全部正常 ✅：AI 继续并行建表、订阅、配定时，再串行抓取写入。
- 缺装/命令异常/未授权：由 AI 安装或升级，再发起授权弹窗请你点同意；不需要你手动安装任何东西。

## 你本人只需要做这些 👤

其余动作（安装/升级得到大脑、建表、订阅、抓取、对齐去重、写表、建定时任务）全部由 🤖 AI 调脚本完成：

1. 👤 准备梯子。
2. 👤 注册并登录 TikHub，创建 API Key 后填进 `config.json` 或环境变量。
3. 👤 在得到大脑授权窗口点一下同意（AI 发起 `getnote auth login`；凭证自动保存，不需要去开放平台建 Key）。
4. 👤 完成飞书授权。

## 常用命令（🤖 AI 后台执行，你一般不用手敲）

```
# 一键全流程
python3 scripts/one_click.py

# 查看每步状态
python3 scripts/one_click.py --status

# 预演，不写飞书
python3 scripts/one_click.py --dry-run

# 示例数据跑通链路
python3 scripts/one_click.py --mock
```
