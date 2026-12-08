# 得到大脑（原 Get 笔记）CLI 说明

## 安装（由 AI 代做，用户不自己装）

- 官方开放平台页面：https://www.biji.com/openapi?tab=skill
- 官方一句话安装说法（复制发给宿主 AI，自动装好技能与命令行工具）：

> 请帮我安装得到大脑 AI 技能并完成配置

- 本机实测形态：npm 全局包 `@getnote/cli`，命令 `getnote`。兜底安装命令（官方底层安装方式 **待核实**）：

```
npm install -g @getnote/cli
```

- 版本判断：不设拍脑袋的最低版本号；安装后以 `getnote version` 能正常返回、`kb` 系列命令可执行为准。本机实测 1.13.0（npm 最新同为 1.13.0）；命令异常时由 AI 执行 `getnote update` 升级。
- Homebrew：未查到官方 formula；是否有 `brew install` 包 **待核实**。

## 授权（👤 唯一动作：在弹窗点同意）

- 发起授权（🤖 AI 执行）：`getnote auth login`，弹出授权窗口后由用户点同意。
- 查看授权状态：`getnote auth status`（已授权输出 `Authenticated`）。
- 环境自检：`getnote doctor`；查看配额：`getnote quota`；升级：`getnote update`（必要时 `getnote update --force`）。

## 凭证说明（不需要你手动建 Key）

- 授权成功后，CLI 自动在本机生成配置文件 `~/.getnote/config.json`，内含 `api_key`、`client_id`，脚本自动读取。
- 👤 不需要去得到大脑开放平台手动创建 API Key；开放平台属于备用/旧方式，一般用不到。
- 禁止在对话、日志、回复中打印 `api_key`、`client_id` 明文。

## 已核实命令

| 命令 | 作用 |
|---|---|
| `getnote kbs -o json` | 列出全部知识库 |
| `getnote kb create <名称> [--desc 描述] -o json` | 创建知识库，返回 topic_id |
| `getnote kb bloggers <topic_id> -o json` | 列出知识库已订阅博主 |
| `getnote kb blogger-follow <topic_id> <抖音主页链接> -o json` | 订阅抖音博主，返回 follow_id |
| `getnote kb blogger-contents <topic_id> <follow_id> --page 1 -o json` | 列出某博主归档内容 |
| `getnote kb blogger-content <topic_id> <post_id> -o json` | 查看单篇详情（含原文） |
| `getnote capabilities` | 列出支持接入的 AI 平台 |
| `getnote setup --dry-run -o json` | 预检接入本机 AI（不改动） |

## 开放接口（兜底方式，脚本优先走 CLI）

CLI 不可用时，脚本兜底直连以下得到大脑开放接口：

- 内容列表：`GET https://openapi.biji.com/open/api/v1/resource/knowledge/blogger/contents?page=<页码>&topic_id=<知识库id>&follow_id=<订阅id>`
- 内容详情：`GET https://openapi.biji.com/open/api/v1/resource/knowledge/blogger/content/detail?topic_id=<知识库id>&post_id=<post_id_alias>`
- 请求头：`Authorization: Bearer <api_key>`、`X-Client-Id: <client_id>`（均取自本机 CLI 配置，无需手填）
- 详情正文字段：`data.post_media_text`（口播全文）、`data.post_summary`、`data.post_publish_time`。
