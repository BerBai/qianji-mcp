---
name: qianji
description: >-
  钱迹（Qianji）记账 CLI 操作手册。当用户要用 qianji 命令查询账本/账单/分类/预算/资产，
  或需要记账、改账、删账、退款、报销、转账、批量导入、设置预算时使用。
  也用于判断某个需求该走只读 MCP 还是写入 CLI。不适用于：调用钱迹官方 API、
  开发 qianji-mcp 源码（那是仓库开发任务，不是使用任务）、一般理财建议、
  非钱迹账本，或未安装本 CLI 的纯咨询场景。
metadata:
  author: "Jason Pai (@BerBai)"
  email: "jason.pai.work@gmail.com"
  version: "1.2.0"
---

# qianji CLI 使用手册

本 skill 只讲"跨命令的使用知识与安全规则"。每个命令的具体参数以 `qianji <cmd> --help` 为准，不要凭记忆拼参数。

## 1. 先选通道：MCP 还是 CLI

- **只读查询**：如果当前会话已经暴露了 `qianji-mcp` 的只读工具，优先调用这些工具；
  MCP 工具不可用时，再用 `qianji` 的只读子命令。**不要为了查账直接启动 `qianji-mcp` 服务器**
  （它是长驻进程，前台运行会挂住）。
- **任何写入**（记账、改账、删账、退款、转账、预算、分类/资产/标签变更）→ 只能走 CLI，MCP 永久只读。
- 用户只说"查一下"时不要顺手写库；写操作必须来自用户的明确意图。

## 2. 前置条件：登录态

1. 先跑 `qianji status` 确认登录态，顺带拿到账本列表。
2. 未登录时，**让用户自己在终端运行 `qianji login`**。该命令用 `getpass` 隐藏输入密码，
   项目纪律：agent 不代输密码、不把密码写进命令行/环境变量/日志。
3. **登录失效**：不要把写操作反复重试。提示用户先 `qianji logout`（只删本机会话，不撤销上游 token），
   再由用户 `qianji login` 重新登录。
4. **多账本**：读命令不传 `--book` 可能覆盖全部账本。记账类写命令（`add` / `edit` /
   `import` / `transfer` / `repay` / `loan-add` / `repeat-create` / `budget-set` /
   `budget-delete` / `import-file` 等）在多账本账号未指定 `--book` 时，交互终端会列出
   账本供选择，非交互直接以 `BOOK_REQUIRED` 拒绝，不再默认落主账本；单账本账号可省略。
   少数写命令（如 `category-add`、`installment-create`）仍按默认账本，同样建议显式传
   `--book`。账号有多个账本且用户未指定时，必须询问目标账本并显式传 `--book`，
   不得自行推断。
5. **付款/收款资产**：账号有资产时，`add` / `import` / `repeat-create` 未指定资产会被
   `ASSET_REQUIRED` 拒绝，不会静默记成不关联资产的账单。用户说明用某张卡或某个账户
   付款/收款时必须显式传 `--asset <资产名或 ID>` 把账单挂到该资产；用户没说明付款
   账户时，先询问用哪个账户，不要自行传 `--no-asset` 绕过。只有用户明确表示不关联
   任何资产时才传 `--no-asset`。`edit --asset` 改挂、`edit --asset -1` 解除关联，
   写入后工具会核验资产余额变动；退款单自动补挂回原支出资产。只把付款账户写进备注
   不算挂账，资产余额不会动。

## 3. 安全铁律

需要交互确认的命令（与 CLI 的 `_DANGEROUS_COMMANDS` 一致）：

- **破坏性/不可逆写入**：`delete`、`batch-modify`、`batch-delete`、`budget-delete`、
  `category-delete`、`asset-delete`、`tag-delete`、`tag-group-delete`、`tag-archive`、
  `upgrade-reimbursement`、`cancel-reimburse`、`saving-delete`、`saving-cancel-deposit`、
  `repeat-delete`、`repeat-reset`、`installment-delete`、`installment-prepay`、`card-delete`、
  `import-delete-pack`、`import`、`import-file`、`loan-finish`
- **账号级/敏感操作**：`book-invite-code`、`book-info-by-code`

规则：

- 非交互环境下不加 `--yes` 会直接失败并输出 `[CONFIRM_REQUIRED]`。
- `--yes` 是"自动化授权"，**不是人工确认**；只有用户明确授权本次自动化操作时才加，
  否则先把要执行的内容列给用户确认。
- 删除类操作不可恢复。执行前先用 `--json` 查询并回显目标（ID、金额、备注、日期），确认无误再删。
- `import-file` 会先把文件上传到第三方存储再提交导入；`saving-delete --delete-bills`
  会连带删除关联账单。
- **敏感值**（密码、验证码、银行卡号、邀请码）只允许 stdin/TTY 隐藏输入
  （如 `--cardno-stdin`/`--code-stdin`），不写进命令行参数、脚本、日志或聊天记录；
  除非用户明确要求且环境安全，不要使用 `--show-sensitive`。

## 4. 标准写入流程

1. **查语境**：`qianji books`、`qianji categories`（写账前确认分类与账本），必要时 `qianji bills --json` 找目标 ID。
2. **执行**：写命令尽量加 `--json`。
3. **核验**：以输出中的结构化字段为准（`verified`/`status`/`confirmed` 等），**退出码只是辅助**。
   退出码 0 只表示命令流程完成——部分命令（如 `import-file`、`saving-*`、`installment-*`、
   `import-delete-pack`）在未能回拉核验时仍可能返回 0。
4. **如实报告**：`verified` 不为 true 时，报"已提交但未确认/待核对"，绝不谎称成功。
5. **结果不明时**：遇到 `WRITE_UNCONFIRMED`、超时、连接中断或上游结果不明，不要直接重试写操作；
   先用 `bills --json` 等只读命令确认是否已经落账，再决定下一步。

## 5. 输出与解析

- 需要程序解析时加 `--json`；业务错误（`QianjiError`）在 `--json` 下通常以 JSON 输出到 stderr，
  参数解析错误等仍可能是普通文本。
- 金额输入、校验与核验优先使用字符串/Decimal；部分历史接口载荷仍使用 JSON 数字（float），
  不要据此自行做浮点金额运算或四舍五入。
- `bills --limit` 控制条数（`--limit 0` 为全部，默认 50）；`search --limit` 同样生效
  （`0` 表示全部）。`search --json` 中 `count`/`total` 是总命中数，`returned` 是实际返回条数，
  `truncated` 表示结果是否被截断。

## 6. 批量导入

- **`import`**：本地解析 CSV 后直接写账单，默认使用这一条。
- **`import-file`**：先把文件上传到七牛/钱迹第三方存储，再提交导入包；
  只有用户明确要求平台导入并确认上传时才使用。
- CSV 必需列：`date,type,money,category`；可选列：`remark,currency,base_money,book,asset`；
  行内 `book` 优先于 `--book`，行内 `asset` 优先于 `--asset`；账号有资产时每行都须
  有资产（行内或默认），确需不关联才传 `--no-asset`。
- **没有 dry-run**：任何"小样本试跑"都会真实创建账单。不要在生产账本上试跑；
  需要验证时使用用户明确授权的测试账号/测试账本。
- `import` 会在写入前做整表校验，校验不通过则整体放弃（不会进入写入阶段）。

## 7. 常见语义坑

- **`budget-set`**：底层 `/budget/submitv2` 是全量替换接口，但 `qianji budget-set` 会自动先拉取
  当前预算集合、合并本次修改后整集提交——只改目标总预算/分类预算，其他预算不会被清空。
  删除单条预算用 `budget-delete`；可先 `qianji budget --month <YYYY-MM> --json` 查看现状。
- **`--tags`**：完全不传表示保留原标签；传不含标签 ID 的值（通常写成 `--tags ""`）表示清空。
- **分类/账本参数接受"名称或 ID"**：名称有歧义时先查 `categories`/`books` 用 ID。
- **`--flag` 是位掩码**：1 = 不计收支，2 = 不计预算，可叠加（如 3）。
- **外币**：仅非本位币会自动按汇率折算；给 `--currency` 时 `--money` 是原币金额，
  `--base-money` 可覆盖折算后的本位币金额。本位币账单不能传 `--base-money`；
  该说明适用于 `add`/`import`，`edit` 不支持 `--base-money`。
- **`edit` 未提供的字段保持原值**；`--income`/`--expense` 切换类型时必须同时给 `--category`。
- **金额**：账单 `add`/`edit` 最多两位小数且必须大于 0；资产金额允许 0，
  信用卡类资产允许负数——不要把账单规则套到所有命令。

## 8. 命令索引

- 命令全集以 `qianji --help` 为准；高级/维护命令以 `qianji advanced --help` 为准。
- 常用入口：`status` `books` `bills` `categories` `budget` `add` `import` `edit` `delete` `stats`。
- skill 自身管理：
  - `skill path` / `skill print`：查看随包路径 / 输出内容。
  - `skill install [--method auto|link|copy] [--force] [--target DIR]`：
    默认 `auto`（macOS/Linux 软链到包内目录，随 CLI 升级自动更新；Windows 或软链失败时复制）。
    `--force` 安全替换，真实目录会先备份；非 qianji 管理的外部软链拒绝覆盖。
  - `skill status [--json]`：查看安装方式、来源、版本、哈希一致性与是否悬空。
  - `skill uninstall`：只卸载 qianji 管理的安装。
  - 生命周期：卸载 CLI 前先 `qianji skill uninstall`；换 Python / 重建环境后用 `skill status` 检查，
    必要时 `skill install --force` 修复。

## 9. 禁止事项

- 不代用户输入密码/验证码；不把敏感值写进命令、脚本或日志。
- 不用 `--yes` 替代用户确认。
- 不以退出码 0 当作"写入已核验"；以 `verified` 等结构化字段为准。
- 不在生产账本上"试跑"导入。
- 不为查账直接启动 `qianji-mcp` 服务器。
- 不在一次调用里混合多个不相关写操作；拆开执行、逐条核验，便于定位失败。
