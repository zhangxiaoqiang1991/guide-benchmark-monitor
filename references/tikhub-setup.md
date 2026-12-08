# TikHub 注册、API Key 与配置

## 👤 用户必须亲自做的部分（AI 不代做注册、不代付款）

1. 👤 准备梯子（TikHub 站点与接口在部分网络下需要代理）。
2. 浏览器打开 https://tikhub.io/pricing ，注册并登录账号。
3. 进入控制台创建 API Key：权限尽量全选，有效期尽量长。
4. 把 Key 填到本 Skill 的 `config.json` 字段 `tikhub_api_key`，或设环境变量 `TIKHUB_API_KEY`。

> 安全要求：Key 一律打码；不写进任何交付文件、对话输出或回复；用户页面上已存在的 Key 不要复制；实测优先复用用户本机已有配置。

## 脚本读取顺序

`config.json` 的 `tikhub_api_key` → 环境变量 `TIKHUB_API_KEY`。脚本内不硬编码任何 Key。

## 已核实的 REST 接口（生产流水线在用）

- 博主作品列表：

```
GET https://api.tikhub.io/api/v1/douyin/app/v3/fetch_user_post_videos?sec_user_id=<sec_uid>&max_cursor=<翻页游标>&count=30
```

- 请求头：`Authorization: Bearer <TikHub API Key>`，并带 `User-Agent`。
- 返回 `data.aweme_list[]`，字段：`aweme_id`、`desc`、`create_time`、`statistics.{digg_count,comment_count,share_count,collect_count}`、`video.duration`。
- 作品链接：`https://www.douyin.com/video/<aweme_id>`。
- 失败重试 4 次，退避 2/4/6/8 秒。

## TikHub MCP（可选，非脚本必需）

本机既有 Claude 项目配置中观测到的远程 MCP 形态（stdio + mcp-remote）：

```
command: npx
args:
  - mcp-remote
  - https://mcp.tikhub.io/douyin/mcp
  - --header
  - "Authorization: Bearer <KEY>"
```

- 同结构还有 `https://mcp.tikhub.io/xiaohongshu/mcp`、`https://mcp.tikhub.io/wechat/mcp`。
- **待核实**：豆包 Work、WorkBuddy 两个客户端各自的 MCP 添加入口与配置写法，未取得官方文档；本 Skill 抓取链路走上面的 REST 接口，不依赖 MCP。

## 未实测/卡点清单

- TikHub 控制台创建 Key 的具体页面路径：需用户登录后在浏览器内查看。
- 付费套餐额度与限流规则：以 https://tikhub.io/pricing 页面为准。
