# Changelog

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 格式，
版本号遵循语义化版本。每次发布时，Release 说明取自本文件对应版本的小节；
自动递增的补丁版本会由 CI 把自上个 tag 以来的提交摘要写入新小节。

## [0.1.2] - 2026-12-03

### 新增

- **记账功能**：`qianji add` 命令与 `qianji_add_bill` MCP 工具，可新建一笔普通账单（支出 / 收入，可选账本、分类、备注、日期）
  - 分类按名称或 ID 解析，并校验与收支类型匹配；金额须大于 0、最多两位小数
  - 写入走 `/bill/syncall`，载荷与两个公开参考实现逐字段一致；数字字段以真正的 JSON 数字 token 编码（长 ID 不丢精度）
  - 成功标准双重确认：上游 `new_ids` 明确包含新账单且无冲突，并且回拉同步能查到该账单并逐字段核对（金额按 Decimal 比较；分类传 -1 时上游会自动映射默认分类，属归一化）
  - 已在真实服务端用测试账号完成写入 + 回拉核验（支出、收入各一笔）；真实账本首次使用建议先记一笔小额测试并在 App 里确认
  - 仍不支持：编辑、删除、退款、报销、转账、资产关联、外币与手续费

## [0.1.1] - 2026-12-03

- Release notes come from CHANGELOG.md, not just commit history

## [0.1.0] - 2026-12-03

首个正式版本：钱迹只读 CLI 与 MCP 服务器。此前的脚本形态仅为验证实现，不计入版本。

### 新增

- `qianji` CLI 命令：`login` / `logout` / `status` / `books` / `bills` / `categories` / `budget` / `stats` 子命令，支持 `--json` 输出与 `--book`（账本名或 bookid）筛选；不带 `--book` 为全部账本合计
- `qianji-mcp` MCP 服务器：`qianji_status`、`qianji_books`、`qianji_bills`、`qianji_categories`、`qianji_budget`、`qianji_stats` 六个只读工具
- 本地统计口径：退款在发生期抵扣原分类支出，转账 / 信用卡还款 / 报销单列统计

### 技术要点

- 纯 Python 3 标准库，零第三方依赖；ID 与金额全程字符串 + Decimal，无损处理
- 传输层用 `http.client` 逐字发送全小写请求头：钱迹服务端按小写头名读取画像字段且大小写敏感，`urllib` 会把头名首字母大写，导致所有已认证接口返回 ec=8888「当前版本太旧」
- 会话存 `~/.config/qianji-mcp/`（文件 0600），密码只在本机即时 MD5 后发送，从不落盘
- 严格只读：代码中不存在任何写接口调用；未知上游结构直接报错，不伪装成空数据
