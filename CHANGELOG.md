# Changelog

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 格式。
版本号严格遵循语义化版本（SemVer）：MAJOR 为不兼容的 API 修改，
MINOR 为向后兼容的新功能（递增时 PATCH 归零），PATCH 为向后兼容的问题修复。
版本号由开发者按变更类型写入 pyproject.toml，CI 只在该版本未发布过时发版，
Release 说明取自本文件对应版本的小节（缺失时 CI 按提交摘要补写）。

## [0.7.0] - 2026-12-03

### Added

- **借贷创建**：`qianji loan-add` 命令与 `qianji_create_loan` 工具。走 `/asset/submit` 的借贷形态——type 恒为 5、stype 51 借入 / 52 借出（此前把 51/52 当 type 填是借贷始终不进列表的根因）；金额传正数、符号由方向决定（借入为负、借出为正）；loanInfo 用混淆键 `{a, b, c?, e, f}`、日期 yyyy-MM-dd；起始日期缺省今天、到期日期可选；对方资产（extra.accountId）与备注（extra.remark）可选；icon/color 用资产类型表自带值。写入后回拉 `/asset/listloan` 核验名称与金额。
- **借贷结清**：`qianji loan-finish` 命令与 `qianji_finish_loan` 工具（`/asset/finish {did}`）。结清后借贷 status 变为 1、extra 写入 ftime；已结清时幂等直接返回。写入后回拉核验状态。

### Fixed

- `asset-delete` / `qianji_delete_asset` 现在能删除**已结清的借贷**：已结清借贷（status 1）不在普通资产列表中，此前按名称/ID 解析不到、客户端也查不到；现 CLI/MCP 解析与客户端删除均回退到借贷列表查找，并核验资产与借贷两处均已消失。

### Notes

- 实测证据：2026-12-03 在测试账号用建好的 CLI 全流程实测——借入 100 元（带到期日与备注）、借出 50.5 元各建一笔并回拉核验通过；借入一笔经 `loan-finish` 结清（回拉 loan_status=1、extra.ftime 已写）；两笔探针随后删除（含已结清借贷的删除回退路径），回拉确认借贷列表为空、资产恢复为原两个夹具。离线测试 72 个全过，MCP 工具 74 → 76。

## [0.6.1] - 2026-12-03

### Fixed

- 修复分类批量创建（`/category/submitmultiple`）必失败的问题：v 载荷此前按 JSON 字符串数组提交，真实服务端回 `Transaction aborted`；正确格式为 JSON **对象数组** `[{"name": 名称}, ...]`。客户端改为对象数组提交，并优先用服务端返回 `list` 中的 id 逐个回拉核验（保留逐名回拉兜底）。

### Notes

- 实测证据：2026-12-03 Phase 1 真实账号实测（22/30 PASS）中该项为唯一真 bug；主会话探针用对象数组格式批量建 2 个父分类成功，随后子分类创建、子分类迁移（movesubcate）、改层级升/降（changelevel）均回拉核验 PASS，探针已清理。其余未 PASS 项均为环境所限（测试账号 0 个账本、无存钱/周期/分期实例、标签组样本不足），非代码缺陷，详见 README 已知限制。

## [0.6.0] - 2026-12-03

### Added

- 本地账单工具（纯本地、不碰新端点）：关键词搜索 `qianji search` / `qianji_search_bills`（匹配备注、描述与分类名）、CSV 导出 `qianji export` / `qianji_export_bills_csv`（列与导入格式对齐）、重复账单检测 `qianji duplicates` / `qianji_find_duplicates`（同账本/同日/同类型/同金额/同分类/同备注成组）。
- 分类进阶：批量创建 `category-add-multiple` / `qianji_create_categories`（`/category/submitmultiple`）、子分类迁移 `category-move` / `qianji_move_subcategory`（`/category/movesubcate`）、改层级 `category-level` / `qianji_change_category_level`（`/category/changelevel`）、删除前检查 `category-delete-check` / `qianji_category_delete_check`（`/category/deletecheckv2`）、图标库 `category-icons` / `qianji_category_icons`（`/category/iconlist`）。
- 资产进阶：删除前检查 `asset-delete-check` / `qianji_asset_delete_check`、资产详情 `asset-info` / `qianji_asset_info`、资产排序 `asset-reorder` / `qianji_reorder_assets`、资产类型表 `asset-types` / `qianji_asset_types`、银行列表 `banks` / `qianji_banks`。
- 排序与账本可见性：标签组/标签排序（`tag-reorder-group` / `tag-reorder`）、账本隐藏/显示（`book-hide` / `book-show`，开关型端点已做幂等）、账本排序（`book-reorder`）。
- 计划类写操作（计划须先在 App 里创建）：存钱计划存入/取消存入/删除（`saving-deposit` / `saving-cancel-deposit` / `saving-delete`）、周期任务开关/删除/重置计数（`repeat-toggle` / `repeat-delete` / `repeat-reset`）、分期删除/提前还款（`installment-delete` / `installment-prepay`），以及共享账本成员列表 `book-members` / `qianji_book_members`。
- 只读调研面：共享账本邀请码生成与按码查账本（`book-invite-code` / `book-info-by-code`）、账本类型表、用户卡片列表 `cards` / `qianji_user_cards`、第三方导入平台表/导入包/包内账单（`import-platforms` / `import-packs` / `import-pack-bills`）、登录记录 `login-records` / `qianji_login_records`、个人资料 `profile` / `qianji_user_profile`。

### Notes

- 本版写操作均带回拉核验，离线测试 65 个全过。受测试环境限制，本版新增端点尚待在测试账号上逐项实测复核（见 README 已知限制的「待实测清单」）；此前版本已实测的功能不受影响。
- 仍未提供：分类排序（`/category/reorder3` 的 v 载荷未确证）、usercard 写入（卡片提交 JSON 字段未确证）、第三方账单导入的上传/确认流程、加入/复制/退出/删除共享账本、改密码与个人资料写入——原因见 README 已知限制。

## [0.5.0] - 2026-12-03

### Added

- 批量改账/删账：`qianji batch-modify` / `batch-delete` 命令与 `qianji_batch_modify_bills` / `qianji_batch_delete_bills` 工具（`/billbatch/modify`、`/billbatch/deletev2`）。改账可统一改分类/备注/日期/账本；values 键名以官方 App 为准（分类键为 category 而非 cateid，传错键服务端会静默不生效，本工具提交后逐笔回拉核验防此坑）。带退款/报销关联或资产关联的账单会被整体拒绝。
- 资产隐藏/显示：`qianji asset-hide` / `asset-show` 命令与 `qianji_set_asset_hidden` 工具（`/asset/visible` 为状态开关，工具先查状态、幂等处理）。
- 只读列表：存钱计划（`qianji savings` / `qianji_saving_plans`）、周期记账任务（`repeats` / `qianji_repeat_tasks`）、分期计划（`installments` / `qianji_installments`）。

### Notes

- 存钱计划/周期记账/分期的「创建」仍未提供：三者的列表与端点均已确证，但创建载荷经多组实测仍被服务端拒绝（存钱计划 submit 在 did 多种格式、规则多组形状下均回参数错误），为避免假成功只开放只读；在 App 内创建的计划可用本工具查看。

## [0.4.0] - 2026-12-03

### Added

- 转账与信用卡还款：`qianji transfer` / `qianji repay` 命令与 `qianji_transfer` / `qianji_repayment` 工具。money 为来源总出账，可带手续费或优惠（二选一），账单金额 = 出账 − |手续费/优惠| 即目标实际入账；成功标准含回拉账单核对与两资产余额变动核对。协议依据官方 4.5.6 客户端逆向与参考实现，含费情形已在真实服务端验证余额口径。
- 资产删除：`qianji asset-delete` 与 `qianji_delete_asset`（`/asset/delete`，参数名为 did；回拉核验确实消失）。
- 分类全套：创建改走现行端点 `/category/submitv2`，`category-add --parent` 支持子分类；新增 `category-edit` / `category-delete` 命令与 `qianji_update_category` / `qianji_delete_category` 工具。
- 标签全套：`qianji tags`、`tag-group-add/edit/delete`、`tag-add/edit/delete/archive` 命令与对应的 8 个 MCP 工具（submitgroup 的 v 为组名纯字符串；submittag 的 v 为 JSON；归档端点为状态开关，本工具做了幂等处理）。

### Notes

- 本版多项协议来自官方 Android 4.5.6 客户端网络层的全量逆向（端点名与参数名逐一核对），全部写操作均已在测试账号实测并回拉核验。
- 仍未提供：借贷创建（登记通道未研究通）、账本创建与预算写入（接口与载荷已确证，但需钱迹会员账号验证）。

## [0.3.0] - 2026-12-03

### Added

- 外币账单：`qianji add --currency USD`（MCP `qianji_add_bill` 同步支持 currency / base_money）。money 为原币金额，按币种表 baseprice 汇率折算本位币存储（汇率 HALF_UP 10 位、金额 HALF_EVEN 2 位，官方口径），extra.curr 记录原币；`--base-money` 可按实际结算额覆盖折算。
- 批量记账与 CSV 导入：`qianji import --file bills.csv` 与 MCP `qianji_add_bills`。一次 changelist 提交、逐笔回拉核验；导入前全量校验（分类/类型/金额/日期），任一行有误整体放弃并逐行报因。
- 币种查询：`qianji currencies` 命令与 `qianji_currencies` 工具（本位币 = baseprice 为 1 的币种）。

### Fixed

- 分类解析改为合并全量目录（/category/listv2）：此前只查同步快照，而快照仅含账单实际引用过的分类，从未用过的分类会被误报「找不到分类」。

## [0.2.0] - 2026-12-03

### Added

- 资产创建与编辑：`qianji asset-add` / `qianji asset-edit` 命令与 `qianji_create_asset` / `qianji_update_asset` MCP 工具，走 `/asset/submit` 通道（服务端分配 ID、自动记录初始余额），写入后回拉核验。
- 分类创建：`qianji category-add` 命令与 `qianji_create_category` MCP 工具，可建支出/收入一级分类并指定账本与图标，写入后回拉核验。

### Notes

- 账本创建接口同样存在，但需要钱迹会员且载荷未在会员账号验证，本版不提供；子分类的父级字段经多组实测不被接受，暂不支持。

## [0.1.5] - 2026-12-03

### Fixed

- 更正 v0.1.4「已知限制」的错误结论：资产并非不能创建 — 漏探了 App 使用的 submit 动作，`/asset/submit` 已实测可创建与编辑资产（服务端分配 ID、自动记录初始余额）；账本、分类同样存在 submit 创建动作（存在性已确认，载荷待研究）。标签仍未找到创建通道。该结论已同步更正到 README。

## [0.1.4] - 2026-12-03

### Fixed

- 归一化账单时为服务端生成的账单（如退款单，原始记录无 remark 字段）补齐 `remark` 空串，修复下游读取备注时的 KeyError。

### Documentation

- README 新增「已知限制」：资产、账本、分类、标签均无法通过接口创建（已逐项实测探测），只能在钱迹 App 内新建，本工具仅读取与引用；资产余额由账单驱动，无直接修改接口。

## [0.1.3] - 2026-12-03

### 新增

- **改账**：`qianji edit` / `qianji_update_bill`，可改金额、分类、收支类型、备注、日期；以原始账单全量回填只覆盖变更项。实测要点：回填必须把 `status` 置 2（待同步标记），原样回填拉到的 status=1 会被服务端当作无变更跳过；服务端回拉附带的展示字段（bookname 等）需先剔除。带资产关联/图片/外币/标签/未知字段或已关联退款报销的账单拒绝编辑
- **删账**：`qianji delete` / `qianji_delete_bill`，走 syncall 的 dellist；删后回拉确认不存在才算成功；已关联退款报销的账单拒绝删除
- **资产与负债查询**：`qianji assets` / `qianji_assets`（`/asset/list`，含分组与余额）、`qianji debts` / `qianji_debts`（`/asset/listloan` 借入/借出）
- **退款**：`qianji refund` / `qianji_create_refund`（`/bill/refund2`），支持部分退款，累计退款额本地校验不超过原支出；成功以回拉查到关联的 type=20 退款账单为准
- **报销**：`qianji reimburse` / `qianji_reimburse_bill` + `qianji cancel-reimburse` / `qianji_cancel_reimbursement`（`/baoxiao/baoxiao`、`/baoxiao/cancelbaoxiao`）；`add` 新增 `--reimbursable` 记待报销支出（type=5）
- **新版报销启用**：`qianji upgrade-reimbursement` / `qianji_upgrade_reimbursement`（`/baoxiao/upgradev2` 一次性账号迁移）；未启用的账号调用报销会得到明确的 `REIMBURSE_UPGRADE_REQUIRED` 提示，不自动执行迁移
- 以上写操作均已在真实服务端用测试账号完成全生命周期验证（记账→改账→退款→删账、待报销→报销→取消报销）；离线测试增至 30 个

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
