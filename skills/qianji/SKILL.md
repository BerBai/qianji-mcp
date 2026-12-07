---
name: qianji
description: >-
  钱迹（Qianji）记账 CLI 操作手册。当用户要用 qianji 命令查询账本/账单/分类/预算/资产，
  或需要记账、改账、删账、退款、报销、转账、批量导入、设置预算时使用。
  也用于判断某个需求该走只读 MCP 还是写入 CLI。不适用于：调用钱迹官方 API、
  开发 qianji-mcp 源码（那是仓库开发任务，不是使用任务）。
metadata:
  author: "Jason Pai (@BerBai)"
  email: "jason.pai.work@gmail.com"
  version: "0.1.0"
---

# qianji CLI 使用手册

本 skill 只讲"跨命令的使用知识与安全规则"。每个命令的具体参数以 `qianji <cmd> --help` 为准，不要凭记忆拼参数。

## 1. 先选通道：MCP 还是 CLI

- **只读查询** → 优先 MCP（`qianji-mcp`）：默认 `core` 暴露 11 个只读工具，`QIANJI_MCP_TOOLSET=full` 暴露 16 个。
- **任何写入**（记账、改账、删账、退款、转账、预算、分类/资产/标签变更）→ 只能走 CLI，MCP 永久只读。
- 用户只说"查一下"时不要顺手写库；写操作必须来自用户的明确意图。

## 2. 前置条件：登录态

1. 先跑 `qianji status` 确认已登录、并顺带拿到账本列表。
2. 未登录时，**让用户自己在终端运行 `qianji login`**。该命令交互式输入邮箱和密码（密码无回显），
   agent 不应代输、不应把密码写进命令行或环境变量。
3. `qianji logout` 只删除本机会话文件，不撤销上游 token。

## 3. 安全铁律

危险命令执行前默认要终端确认（输入 y）。**非交互环境下不加 `--yes` 会直接失败并输出 `[CONFIRM_REQUIRED]`。**

- `--yes` 是"自动化授权"，**不是人工确认**。只有用户明确授权本次自动化操作时才加；
  用户没表态时，先把要执行的内容列给用户确认。
- 危险命令包括：`delete`、`batch-modify`、`batch-delete`、`budget-delete`、`category-delete`、
  `asset-delete`、`tag-delete`、`tag-group-delete`、`tag-archive`、`upgrade-reimbursement`、
  `cancel-reimburse`、`saving-delete`、`saving-cancel-deposit`、`repeat-delete`、`repeat-reset`、
  `installment-delete`、`installment-prepay`、`card-delete`、`import-delete-pack`、`import-file`、
  `import`、`loan-finish`、`book-invite-code`、`book-info-by-code`。
- 删除类操作不可恢复。执行前先用 `--json` 查询并回显目标（ID、金额、备注、日期），确认无误再删。
- `import-file` 会把文件先上传到第三方存储再提交导入；`saving-delete --delete-bills` 会连带删除关联账单。

## 4. 标准写入流程

1. **查语境**：`qianji books`、`qianji categories`（写账前确认分类与账本），必要时 `qianji bills --json` 找目标 ID。
2. **执行**：写命令尽量加 `--json`。
3. **核验**：多数写命令写入后自动回拉核验，输出里有 `verified` 字段；退出码 0 表示核验通过。
4. **如实报告**：`verified` 不为 true 时，报"未确认/待核对"，绝不谎称成功。失败时把错误码与信息原样带回。

## 5. 输出与解析

- 需要程序解析时一律加 `--json`；错误 JSON 输出到 stderr（`{"error": {"code", "message"}}`）。
- 金额、ID 全程按字符串/Decimal 处理；不要做浮点运算或四舍五入。
- 长列表用 `--limit` 控制条数（`bills --limit 0` 为全部，默认 50）。

## 6. 批量导入

- 用 CSV 文件 + `qianji import --file <path>`，不要让模型拼超长命令行或逐条循环写入。
- 列名：`date,type,money,category,remark,currency,base_money,book`；行内 `book` 优先于 `--book`。
- 导入前先小样本（1~2 行）试跑，确认分类名匹配与金额格式，再跑全量。

## 7. 常见语义坑

- **`budget-set` 是全量替换语义**：会替换该范围内现有预算集合。先 `qianji budget --month/--year --json` 查看现状，
  再决定传哪些参数；删除单条预算用 `budget-delete`。
- **`--tags ""`（空串）才是清空标签**；不给 `--tags` 表示保留原标签。
- **分类/账本参数接受"名称或 ID"**：名称有歧义时先查 `categories`/`books` 用 ID。
- **`--flag` 是位掩码**：1 = 不计收支，2 = 不计预算，可叠加（如 3）。
- **外币**：给 `--currency` 时 `--money` 是原币金额，会自动按汇率折算；`--base-money` 覆盖折算结果（如银行卡实际结算额）。
- **`edit` 未提供的字段保持原值**；`--income`/`--expense` 切换类型时必须同时给 `--category`。
- **金额**：最多两位小数、正数；方向由 `--income`/`--reimbursable` 决定。

## 8. 命令速查（细节看 --help）

- 登录/账本：`login` `logout` `status` `books`
- 查询：`bills` `categories` `budget` `assets` `debts` `search` `duplicates` `stats` `export` `currencies`
- 记账：`add` `import` `edit` `delete` `transfer` `refund` `reimburse` `cancel-reimburse` `upgrade-reimbursement`
- 预算：`budget-set` `budget-delete`
- 借贷：`loan-add` `loan-finish`
- 资产：`asset-add` `asset-edit` `asset-delete` `asset-hide` `asset-show` `asset-reorder`
- 分类：`category-add` `category-edit` `category-delete` `category-move` `category-add-multiple`
- 标签：`tag-add` `tag-edit` `tag-delete` `tag-archive` `tag-group-add` `tag-group-edit` `tag-group-delete`
- 批量：`batch-modify` `batch-delete`（先用 `bills --json` 锁定 ID 清单）
- 高级命令：`qianji advanced --help`

## 9. 禁止事项

- 不代用户输入密码，不把密码/验证码写进命令、脚本或日志。
- 不用 `--yes` 替代用户确认。
- 不把"写入成功"当成"已核验"；以 `verified` 与退出码为准。
- 不在一次调用里混合多个不相关写操作；拆开执行、逐条核验，便于定位失败。
