# Get 笔记 CLI 说明

## 安装（本机实测）

- 本机实测形态：npm 全局包 `@getnote/cli`，二进制软链到 `/opt/homebrew/bin/getnote`。
- 安装命令（🤖 AI 后台执行）：

```
npm install -g @getnote/cli
```

- Homebrew：在本机 Homebrew Taps 中未查到 getnote formula；是否有官方 `brew install` 包 **待核实**，以 Get 笔记官方文档为准。
- 安装后验证：`getnote version`。

## 登录与状态（👤 只在弹窗浏览器点同意）

- 发起授权登录（🤖 AI 执行）：`getnote auth login`
- 查看登录状态：`getnote auth status`（已登录输出 `Authenticated`）
- 环境自检：`getnote doctor`（v1.6.0+ 提供；旧版本无此子命令，先 `getnote update` 升级）
- 查看配额：`getnote quota`
- 升级到最新版：`getnote update`（必要时 `getnote update --force`）

## 凭证说明（不需要你手动建 Key）

- 登录成功后，CLI 自动在本机生成配置文件 `~/.getnote/config.json`，内含 `api_key`、`client_id`，脚本会自动读取。
- 👤 学员不需要去 Get 笔记开放平台手动创建 API Key；开放平台链接属于备用/旧方式，一般用不到。
- 禁止在对话、日志、回复中打印 `api_key`、`client_id` 明文。

## v1.6.0 已核实命令（云主机实测；旧版先升级）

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

CLI 不可用时，脚本兜底直连以下 Get 笔记开放接口：

- 内容列表：`GET https://openapi.biji.com/open/api/v1/resource/knowledge/blogger/contents?page=<页码>&topic_id=<知识库id>&follow_id=<订阅id>`
- 内容详情：`GET https://openapi.biji.com/open/api/v1/resource/knowledge/blogger/content/detail?topic_id=<知识库id>&post_id=<post_id_alias>`
- 请求头：`Authorization: Bearer <api_key>`、`X-Client-Id: <client_id>`（均取自本机 CLI 配置，无需手填）
- 详情正文字段：`data.post_media_text`（口播全文）、`data.post_summary`、`data.post_publish_time`。
