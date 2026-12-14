# Changelog

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 格式。
版本号严格遵循语义化版本（SemVer）：MAJOR 为不兼容的 API 修改，
MINOR 为向后兼容的新功能（递增时 PATCH 归零），PATCH 为向后兼容的问题修复。
版本号由开发者按变更类型写入 pyproject.toml；Release workflow 仅在手动 `workflow_dispatch` 且该版本未发布过时发版，
Release 说明必须来自本文件对应版本的小节（缺失时 release workflow 失败，不再按提交摘要补写）。

## [Unreleased]

暂无。

## [1.2.0] - 2026-12-14

### Added

- 记账选账本：多账本账号交互式写入时可列出账本供选择；成功结果回显账本名，JSON 新增 `book_name`。
- 资产挂账：`qianji add --asset`、`qianji edit --asset`（含 `-1` 解除关联）；MCP 写 handler 预留 `asset` 参数（MCP 仍只读）；客户端在提交前后核验资产余额变动。

### Changed

- 多账本账号的记账类写操作（`add` / `import` / `transfer` 等）非交互未指定账本时以 `BOOK_REQUIRED` 拒绝，不再默认落主账本；自动化脚本须显式传 `--book`（MCP 写 handler 同步要求 `book`/`bookid`，MCP 本身仍只读）。
- 账号有资产时，记账类写操作（`add` / `import` / `repeat-create`）未指定付款/收款资产以 `ASSET_REQUIRED` 拒绝，不再静默记成不关联资产的账单；交互终端会列出资产供选择，确需不关联时显式传 `--no-asset`（MCP 写 handler 同步要求 `asset` 或 `no_asset=true`）。`import` 新增逐行 `asset` 列与默认 `--asset`。

### Fixed

- 按账本拉取账单改为从 `-1` 完整遍历后按账本过滤，修复直拉非主账本被服务端回 `wrong page` 的问题。
- 修复此前建账 `assetid` 写死 `-1`、备注写入付款账户但实际未挂资产的问题。
- 退款单补挂原支出资产：服务端生成的退款单不继承原支出的 `assetid`，退款后自动补挂回同一资产并核验余额回补（退款关联 `refundsid` 不变）；退款单可经 `edit --asset` 改挂/解除，其余字段仍不可编辑。

## [1.1.1] - 2026-12-08

### Changed

- `qianji skill install` 默认改为软链安装（`--method auto`：macOS/Linux 软链，Windows 或软链失败时复制）；新增 `--method link|copy`、`qianji skill status`、`qianji skill uninstall`。
- 软链安装随 CLI 升级自动更新；`--force` 对真实目录先备份，拒绝覆盖非 qianji 管理的外部软链。

### Fixed

- `qianji skill install` 默认目标改为遵循 `$CODEX_HOME`（未设置时仍为 `~/.codex/skills/qianji`），避免自定义 Codex 目录时装错位置。

## [1.1.0] - 2026-12-08

### Added

- 新增 `qianji skill path|print|install` 子命令：skill 随 wheel/sdist 一起发布，可一键安装到 `~/.codex/skills/qianji`。
- `qianji_mcp/skills/qianji/SKILL.md` 纳入包数据；其 `metadata.version` 与 `pyproject.toml`、`__init__.py` 统一，由 CI 与 release 门禁强制校验一致。

### Changed

- skill 源文件从仓库顶层 `skills/qianji/` 移入包内 `qianji_mcp/skills/qianji/`，全仓只保留一份 skill 和一份版本号。

### Fixed

- `saving-delete` 未核验时不再宣称"核验通过"，改为输出"已提交但未确认"并附带状态与错误。
- `search --limit` 真正生效（0 = 全部）；JSON 中 `count`/`total`、`returned`、`limit`、`truncated` 保持一致。
- `login` 要求交互式终端（TTY），非交互环境直接报 `[LOGIN_REQUIRES_TTY]`，不读取输入。

## [1.0.0] - 2026-12-06

首个 clean-room 正式版本：请求/签名兼容层独立实现，来源、第三方许可和发布门禁已落地。

### Changed

- MCP 永久只读：默认 `core` 暴露 11 个只读工具，`QIANJI_MCP_TOOLSET=full` 暴露 16 个只读工具；所有写操作仅在 CLI 提供。
- MCP 输出边界：专用 PII 工具不暴露；分类/资产/账单等业务查询仍可能返回明细，字段白名单已在 round 3 收敛。raw text 默认隐藏，只有显式 `include_raw_text=true` 才返回，并在结果中标记 `untrusted_data=true`。
- 第三方账单导入链路仅保留在 CLI `advanced`；MCP 不再暴露导入、导入模板和导入包管理工具。`advanced` 只是命名空间别名，不是权限或隐藏边界。

### Removed

- 从 MCP 移除 6 个第三方导入工具：`qianji_import_file`、`qianji_import_template`、`qianji_import_delete_pack`、`qianji_import_platforms`、`qianji_import_packs`、`qianji_import_pack_bills`。
- 从 MCP 移除破坏性、专用 PII 工具和未验证能力，包括删除/批量改删/账号迁移/结清、卡包、登录记录、个人资料、成员与邀请码、完整 CSV 导出、提前还款等；CLI 继续保留。

### Security

- **MCP 字段白名单 / untrusted_data**：查询输出收敛到字段白名单；专用 PII 工具不暴露，但分类/资产/账单等业务查询仍可能返回明细。raw text 默认隐藏，显式 `include_raw_text=true` 才返回，结果标记 `untrusted_data=true`。
- **session 权限**：会话/设备文件读取拒绝符号链接和权限过宽的旧版文件；目录 0700、文件 0600，使用随机临时文件 + 原子替换，并清理残留 `.tmp`。
- **CLI terminal 注入**：终端输出清洗控制字符，避免备注/名称中的 ANSI/控制序列注入终端。
- **client 同步预算**：同步分页与响应设置预算上限，避免无界拉取和内存放大。
- **release asset SHA256 / release gate**：release 构建生成并校验 `SHA256SUMS`；draft release 上传并校验资产后才发布；发布仅 `workflow_dispatch` 手动触发，并要求 clean-room 来源审查和独立审批。
- **治理文件**：补充 `CODEOWNERS`、`SECURITY.md`、`CONTRIBUTING.md`、`CODE_OF_CONDUCT.md`、issue/PR 模板和 Dependabot。
- CLI 导入加固：第三方 CSV 导入在读取/上传前校验普通文件、拒绝 symlink、限制大小/行数/表头，上传使用固定 HTTPS 与固定 multipart 文件名；危险命令需要确认。
- CLI 安全加固（P1/P2）：批量改删补本人账单 ownership 检查，写/删除目标改为 ID 优先并对名称歧义拒绝，卡号默认脱敏，危险命令确认与导出文件权限同步加固。
- **Clean-room 来源基线**：本分支从孤儿根提交重建，不继承旧历史、tag 或 release artifact；移除来源研究痕迹和 APK 派生错误码定义，新增 `PROVENANCE.md`、`THIRD_PARTY_NOTICES.md`，并重新实现请求装配、签名计算与错误映射。MIT 只覆盖本分支中有权授权的代码；历史版本不受该授权覆盖。

### Fixed

- 全量实测六项修复（2026-12-06/07 免费测试账号线上复验全过）：分期列表查询不再被分页参数干扰而恒空；资产/信用卡新建的回拉核验只比对回拉行实际提供的字段，不再误报未确认；标签组名超长时按服务端 10 字截断口径核验；周期任务新建核验容忍回拉缺省字段为空；首期在未来的分期计划改以列表回拉核验，不再误报；分类改层级按当前层级分流（一级降级/子分类升级走 changelevel、子分类换父走 movesubcate）。
- CLI 敏感输入边界：禁用 argparse 缩写，拒绝 `--cardno`/`--code` 等 argv 写法并避免错误回显完整卡号；卡包客户端错误统一脱敏；`asset-delete` 仅在资产不存在时才回退借贷解析。
- 写操作完整性：批量记账部分成功不再报成整批拒绝；写入已接受后的回拉失败保留 accepted/retryable 状态；继承多标签账单编辑前执行权限拦截；异步导入只接受精确 key 匹配。
- 数据核验与并发：预算全量替换增加范围锁和提交前快照复检；补齐账单/周期任务/卡包字段回拉；删包检查无关账单意外消失；分期查询包含隐藏信用卡。
- MCP/session：当前会话损坏或权限不安全时 fail closed；日期范围严格校验；stats 输出递归清洗；分类名按账本隔离；JSON-RPC 通知不再返回响应。
- Release/供应链：构建工具版本改为 pyproject 单一来源并增加 Python 3.9/3.10 无依赖启动回退；完整 bundle manifest 绑定 commit；release 验证与写发布拆分；normal/recovery 均只允许从 `dev` 触发。
- 修正 README 默认工具数、MCP 永久只读/专用 PII/字段白名单/`untrusted_data` 边界、`--json` 适用范围、v0.8.0 发版状态、`statedate` 范围和 pyproject 描述。
- 清理公开文档中不可访问的资料编号与脚本引用，避免读者依赖仓库外材料。
- 发布前重新运行全量离线测试并更新测试数量；本小节不固化测试数。

## [0.11.2] - 2026-12-05

### Fixed

- 分页列表去重：服务端部分端点忽略 `page` 参数、每页回同一批数据，`_paged_list` 改为按 id 去重、整页无新 id 即停；修复周期任务列表把 1 个任务返回 50 份、连带 `create_repeat_task` 差集核验误报失败的问题，也消除了每次列表打满 50 次请求的频控风险。
- 分期计划列表口径纠正：`/installment/list` 按资产 id 返回计划（旧实现传 `did="-1"` 恒为空），`list_installments` 改为遍历信用卡资产逐个查询后按计划 id 合并去重。
- 重置周期任务计数改为已知限制：`/repeat_task/resetcount` 在生产服务端未注册（实测被明确拒绝），`reset_repeat_count` 按 packbills 先例直接抛 UNSUPPORTED 并说明，不再发注定失败的请求。

## [0.11.1] - 2026-12-04

### Fixed

- **存钱/分期的会员前端拦截摘除（实测无门槛、原拦截是拦错）**：v0.11.0 给存钱写入与分期管理加了普通用户前端拦截，但免费账号的结论一直被旧载荷的方言错误污染、从未用修正载荷验过。2026-12-04 在免费测试账号用现 client 原样载荷复核（免费账号实测）：存钱 submit/deposit/delete 全链路通过、列表归零；分期 submit 成功、首期账单自动生成、删账单后信用卡余额还原——**两项均无会员门槛**。现摘除 `create_saving_plan` / `saving_deposit` / `saving_cancel_deposit` / `delete_saving_plan` 与 `create_installment` / `delete_installment` / `prepay_installment` 的 `_require_member` 拦截，ENTITLEMENTS 两项 free 改「可用」并写入实测证据，`MEMBER_GATED_PATHS` 同步摘除存钱/分期路径（兜底翻译不再把这两族的空文案 8888 误翻成会员门槛）；CLI/MCP/README/实测记录的「会员功能」措辞同步改准。
- **预算门槛口径坐实（拦截保留）**：同批复核中，免费账号 /budget/list 回 8888「请升级会员后再使用此功能」，`budget_set` 写流程第一步拉全量集合即被拒——预算读+写门槛坐实，ENTITLEMENTS「预算」evidence 改为免费账号实测被拒的坐实口径，拦截不变。
- **分期回执核验误报 WRITE_UNCONFIRMED（回执 money 口径）**：免费账号实测发现 submit 回执 `install.money` 恒为 0（服务端回执字段口径、不回带提交金额；计划实际已建成、首期账单生成与卡余额变动均可证），旧核验拿它与提交金额比对必误报，且异常在返回前抛出、计划 id 未能捕获（已完结的单期计划不进 list，无从按 id 删除）。现核验判据改为：install 的 assetid/totalcount/totalmoney 逐项一致、starttime 与 data.cateid 在回执回带时一致、生成账单的资产/分类/每期分摊额（(总额+总手续费)/期数）一致，`money` 不再参与比对；并先捕获 install.id 再做核验，核验不过时错误信息带 id 供调用方核查/删除、勿直接重试。FakeServer 回执同步建模 money=0，新增会员/免费两档回归测试各一例。

### Notes

- 离线测试 190 个全过（门控目标写请求零提交清单摘除存钱/分期 7 项；新增免费档位存钱+分期直达服务端的放行测试 1 个、分期回执 money=0 口径回归测试 2 个）。

## [0.11.0] - 2026-12-04

### Added

- **存钱计划创建（`saving-create` / `qianji_create_saving_plan`，会员功能）**：2026-12-04 剩余功能探测结案——存钱写家族的 9002 不是会员门槛、也不是整族拦截，真因是旧载荷方言错误：rule 缺 `mode` 键、FixedAmountDepositRule 的 `startInSec` 注解键应为 `start`，残缺 rule 被服务端前置校验以 9002 拒。修正载荷后会员真实账号 submit → deposit 0.01 → delete 全链路实测通过、零残留（delete 回执 `{"trans": "1", "bills": "0"}`）。client 新增 `create_saving_plan`（提交响应 planid/快照差集定位新计划 + name/rule 逐项回拉核验）；参数面只开放字段集已逐项实测的 custom（目标金额型）与 fixedAmount（定额周期型），其余 mode（fixedAmount12/36、daily365、weekly52、reverseWeekly52、random）留 `rule` 整表自备口与 `_build_saving_rule` 扩展点，未实测不臆造。既有 `saving_deposit` 核验加强（回拉 transactions 定位金额一致的新记录并返回 trans_id；存入不生成账本账单、billid=null 为实测口径）、`delete_saving_plan` 返回带上游删除计数；三处 `suspected=True` 疑似口径全部撤销，改走普通会员拦截（免费账号用修正载荷未验、维持保守拦截并如实标注）。
- **分期创建（`installment-create` / `qianji_create_installment`，会员功能）**：旧探针卡 8888「请设置首期消费时间」同为方言病——首期时间键应为 `starttime`、费率类型 `feetype` 真值是 `"ave"`（非 `"average"`，另有 first/last）。修正载荷后会员账号实测：submit 成功、首期账单自动生成于默认账本、删除账单后信用卡余额还原。client 新增 `create_installment`（仅 TYPE_CREDIT 信用卡分期；TYPE_LOAN=2 载荷差异未实测、不开放），**核验以提交响应 {install, bills} 为准**（install 字段逐项 + 生成账单的 assetid/cateid），不只靠 list——单期计划创建即完结（status=-1）、不进 /installment/list，返回 `listed` 如实标注，生成账单 ID 在 `bill_ids`（与计划的关联：同 assetid + 同名 remark + 同源 packid，删账单用 delete-bill）。`delete_installment` 同步修正：不在活跃列表的计划不再误判「不存在」，照常提交删除（服务端接受），但无法回拉核验、返回 verified=false 并注明。
- **预算写入（`budget-set` / `budget-delete` / `qianji_budget_set` / `qianji_budget_delete`，会员功能）**：2026-12-04 会员账号在测试账本内实测 submitv2 建/删分类预算成功，并摸清删除语义：**changelist 是 (bookid, flts) 范围的全量替换集**（删除 = 整集剔除该行、清空传 `"[]"`；money=0 回提被服务端以 8888「保存预算失败，参数错误」拒）。client 新增 `budget_set` / `budget_delete`，硬约束落地：先拉当前全量集合 → 合并变更/剔除目标 → 整集提交（行按 Budget.toAPIJson 口径去 category/createtime 两键透传）→ 回拉核验目标生效且其余行（budgetid → money）逐项无损，杜绝盲提局部集误清同范围其它预算。总预算（flag=1）与分类预算（flag=2）均可设/删；新建总预算行的 cateid 取 `-1`（沿用钱迹「无分类」的 -1 约定，此点未单独实测、已在代码与文档标注）。
- **权限表证据升级**：ENTITLEMENTS 中「存钱计划（写入）」改写为结案口径（free 改「未验（旧探针被载荷错误污染）」、member 改「可用」）；「分期管理」evidence 补创建实测；「预算」evidence 补写入实测与全量替换语义；「多账本」evidence 升级为会员实测坐实（2026-12-04 以测试账本为靶：隐藏/取消隐藏、排序移位/还原均回拉核验、基线顺序逐项还原——功能本已存在，仅改证据文案）。

### Fixed

- **`__version__` 与 pyproject 脱节**：`qianji_mcp/__init__.py` 的手写字面量自 0.8.0 起未再更新。现改为运行时从 `importlib.metadata` 读发行版本（源头即 pyproject），未安装（源码直跑）时回退到与 pyproject 一致的字面量，并新增离线测试断言两者恒等，防再次漂移。
- **存钱 9002 的兜底翻译撤销**：call() 层此前对存钱写家族的 9002 有一段「疑似会员门槛/整族拦截」特殊翻译，真因（载荷方言）结案后已不成立，现 9002 在所有路径一律原样抛出通用口径，不再误导。离线测试同步改断言（存钱路径 9002 → QIANJI_9002 直通）。

### Notes

- 离线测试 187 个全过（新增 22：存钱创建方言/全链路/参数校验、分期创建响应核验/单期删除口径/参数校验、预算全量替换防误清与删除语义、会员门控目标写请求零提交清单扩充、CLI/MCP 入口、__version__ 与 pyproject 一致性守护）。免费账号上存钱/分期/预算写入仍未实测（旧探针结论被载荷错误污染作废），工具维持普通用户前端拦截、会员放行 + 回拉核验。

## [0.10.0] - 2026-12-04

### Added

- **周期记账创建（`repeat-create` / `qianji_create_repeat_task`，会员功能）**：2026-12-04 深挖定论——服务端处理器读的是实体 `@SerializedName` 注解方言而非 Java 字段名：日期键是 `data.start`（String yyyy-MM-dd，不是 startDate/startdate/start_date）、周期取值数组键是 `repeat.value`（单数）、资产键是 `fromid`/`targetid`、任务层时间戳键是 `createtime`/`updatetime`、回拉行 id 键为 `id`。纯方言载荷已在会员真实账号 + 测试账本实测：提交成功、回拉字段逐项一致、删除干净无残留。client 新增 `create_repeat_task`（提交前快照差集定位新任务 + 逐字段回拉核验；本地校验日期格式/金额/周期类型枚举/周期值），CLI 与 MCP 各加入口；普通用户仍走前端会员拦截（免费账号未实测创建、维持保守口径并在权限表如实标注）。参数面取舍：`bill_type` 只开放 0 支出 / 1 收入——转账类任务的 type 编码未实测、不臆造；结束条件（end_date/end_count）、执行时间、标签为可选参数。离线新增 9 个测试（方言载荷断言、回拉核验、参数校验零提交、分类范围不符时上游文案透传、会员门控目标写请求零提交、CLI/MCP 入口）。
- **请求频率优化（客户端限速 + 纯读退避重试）**：2026-12-04 实测钱迹服务端对密集请求间歇回 ec=9002「请求错误」（连纯读接口也中招，数十分钟量级；同期单次/拉开间隔的请求正常，判断为按频率限流）。`QianjiClient.call` 现统一限速：同一实例内相邻请求至少间隔 1 秒（环境变量 `QIANJI_MIN_INTERVAL_MS` 可调、设 0 关闭；注入假传输层的离线测试缺省不限速）；纯读接口（资产/账本/分类/标签等 24 条只读路径）遇 9002 按 8 秒、20 秒退避自动重试至多 2 次；**写接口不自动重试**——结果未知时重提可能重复落账，仍把错误抛给调用方核查。离线新增 5 个测试（间隔补足、关闭限速、读重试成功、读重试耗尽、写零重试）。

### Fixed

- **8888 会员误标（门控路径上的参数校验被翻成「会员未开通」）**：2026-12-04 会员账号实测——`/repeat_task/submit` 等门控路径上的 8888 也可能是纯参数校验（「请选择账本」「此分类不存在」「请设置开始执行日期」），此前仅凭路径就翻成 MEMBERSHIP 是误标。现只有 em 提到会员/升级/开通、或 em 为空且路径在门控表内时才按会员门槛翻译，其余原样抛出上游文案；存钱写家族的 9002 文案同步修正——终身会员账号上仍被同样拒绝，「会员门槛」猜测已被推翻、真因未定。离线新增 1 个测试（门控路径参数校验文案直通）。
- **预算列表个别行缺 `used` 字段即报 BUDGET_STRUCTURE**：2026-12-04 会员账号实测——个别预算行不带 `used`，客户端校验过严误报结构错误。现缺 `used` 按 0 计、`money` 缺失才报错；离线新增 1 个测试。
- **账本专属分类创建误报 WRITE_UNCONFIRMED**：2026-12-04 会员账号实测——`/category/submitv2` 带 bookid 建账本专属分类成功落库，但 `/category/listv2` 恒只回全局分类，回拉查不到。现回拉查不到时改以提交响应行（服务端回显的创建行）核验，字段一致即接受；离线 FakeServer 的 listv2 同步按真实口径建模（只回全局分类），离线新增 1 个测试。

### Notes

- 离线测试 165 个全过。会员实测口径同步更新：多标签/预算读取/共享账本/新建账本会员可用已坐实，存钱写入会员门槛说已推翻，周期记账创建已按 @SerializedName 方言规格打通并实现（详见 README 权限表与实测记录）。

## [0.9.1] - 2026-12-04

### Fixed

- **信用卡 `statein` 语义纠正（旧版误标「免息期天数」）**：2026-12-04 实际请求字段实证——该模型只有 8 个字段（账单日、还款日值/日、额度、出账日归属开关、共享额度三件），**没有免息期天数字段**；服务端描述性键 `statein` 对应字段 e `stateDateInLastCycle`，是「出账日账单算在上一期」开关（0=算当期、1=算上一期）。钱迹的免息期是 App 按账单日/还款日现算的展示值（其 FAQ 定义为出账日含到下一期还款日含的天数），不落库。client `_validate_credit` 现强制 statein 只能是 0 或 1（传天数会在提交前被拦下并说明原因）、statedate 校验 1-31、paydate 校验格式；CLI `--statein`/`--paydate` 帮助、MCP `qianji_create_credit_asset` 描述与参数说明、README 与实测记录已同步纠正。paydate 口径同时明确：纯数字=当月该日，带 `d` 后缀=次月该日（`"5d"`=次月 5 号，App 的 buildPayDateValue/isLaterPayDate 实证；次月语义经用户 App 显示亲验）。
- **新建资产被 ec=9002 拒绝时给出疑似原因**：2026-12-04 实测：密集探针提交后的一段时间里，`/asset/submit`（及 `/asset/list`）间歇回 9002「请求错误」，其间同账号、同资产数量下单次创建又曾成功——「资产数量上限」假设已被推翻，形态更像短时风控/频率限制（未坐实）。`submit_asset` 现把该错误翻译为带原因提示与「停止密集重试、稍后再试」指引，不再只抛原始「请求错误」。
- **信用卡资产 money 可为负（欠款）**：2026-12-04 测试账号单次干净实测——原始 `/asset/submit` 提交信用卡资产 money=-123.45，服务端原样落库（`money` 与 `extra.initmoney` 均为 `-123.45`，`/asset/info` 回拉一致），探针已删。`submit_asset` 现允许 asset_type=2 时 money 为负（新建与编辑均放行，编辑时按原资产类型判定），普通资产仍须 >= 0；离线新增 1 个测试（信用卡 -5000 落库 + 普通资产负数仍被拒）。
- **paydate 回拉核验误报 WRITE_UNCONFIRMED**：提交 `paydate="5d"` 后服务端回执与 `/asset/info` 只回 `"5"`（d 后缀不经 API 回显），客户端逐字比对把已建成的卡误报未确认。现 paydate 核验按去 d 后缀的日号比对；离线 FakeServer 同步按服务端行为建模（落库回读不带 d）。

### Notes

- **paydate `d` 后缀的 API 回显口径（已定性）**：2026-12-04 实测——提交 `paydate="5d"`（次月 5 号），提交回执与 `/asset/info` 回拉的 credit.paydate 均为 `"5"`，d 后缀不经 API 回显；但用户当日亲验 App 端还款日显示正确（次月口径无误），即次月语义在服务端有保留、只是该接口字段不回显后缀。statedate/statein/limit 均原样回显。
- 离线测试 148 个全过（新增 4：statein 传天数被拦且零写入、statein=1 落库、paydate 坏格式批量拒绝、信用卡负数 money 落库）。全部修复已于 2026-12-04 在测试账号实测复验（招商信用卡以 -5000 建卡、回拉核验通过、App 显示经用户亲验正确）。

## [0.9.0] - 2026-12-04

### Added

- **导入平台按名解析**：平台表完全由服务端下发（`/import/platforms`，2026-12-04 实拉全表 16 家：77 模板导入、66 支付宝账单、102 微信账单、101 鲨鱼记账、11 Timi记账、33 随手记、103 网易有钱、104 iCost、44 有鱼记账、55 微记账、88 圈子账本、105 京东账单、108 喵喵记账、1 钱迹、99 口袋记账、22 挖财记账；码在响应的 `id` 字段）。`import-file` 的 `--pt` 与 `qianji_import_file` 的 `pt` 现可传平台码或平台名（含「支付宝」这类去「账单」后缀的简称，唯一命中才解析），client 新增 `resolve_import_platform` / `import_platform_rows`；导入返回带解析后的 pt 与平台名。CLI `import-platforms` 改为清单式输出。
- **官方 13 列模板支持 + 模板获取命令**：新增 `qianji import-template` 命令与 `qianji_import_template` 工具——直拉官方静态模板 `Qianji_MuBan_V10.csv`（res.qianjiapp.com，curl + 浏览器 UA，CDN 会拦缺省 UA），拉不到时回退内置的官方模板原文（2026-12-04 实拉落档，与在线文件逐行一致）。导入链路识别表头格式（official13 / legacy7 / unknown）并在返回中标注；官方 13 列（时间,分类,二级分类,类型,金额,账户1,账户2,备注,账单标记,手续费,优惠券,标签,账单图片——以官方文件真实列序为准）与旧 7 列简化表头并行兼容。2026-12-04 测试账号逐列实测：二级分类、双账户转账、手续费（落 `extra.transfee` 正值）、优惠券（落 `extra.transfee` 负值）、账单标记（不计收支/不计预算/nc&nb → flag 1/2/3）、还款（type=3）、报销（type=5）、收入均正确落账；标签列服务端能解析（包内 tagstr）但免费账号落账时被丢弃、不建标签（会员专属）；账单图片列照常落账（images 带 URL）；导入不调整账户余额（与官方指南一致）。
- **CLI 补 `import-delete-pack` 命令**（此前只有 MCP）：执行前先向 stderr 打印删包警告，返回带 warning 字段。

### Fixed

- **重复文件导入的报错不再误导**：同一份文件已确认落账后再次提交，服务端按**文件内容**判重、回 ec=8888 + 「此文件已经导入过，请勿重复导入」——8888 的缺省翻译是「登录失败」，会把用户带偏。现 `call()` 层先于缺省翻译拦截该组合，抛 `IMPORT_REPEAT_FILE` 并给出处理指引（删原包或改文件内容）。2026-12-04 实测坐实：同 key、同内容换 key、确认后重提四种形态均验证；客户端协议常量 `ERROR_REPEAT_FILE=8001` 全程未出现，服务端现行口径以 8888+文案为准。
- **packbills 已知限制依据修正**：定性由「网页通道未开放」改为研究结论——该 action 在官方 App 4.5.6 里是零调用的死代码、生产服务端未注册，工具的请求构造与 App 等价、并非调错（接口行为研究）。行为不变（仍客户端侧 UNSUPPORTED、不发请求），client/CLI/MCP/README/实测记录五处文案已统一。

### Notes

- **删包危险性全面标注**：删导入包会**连带删除该包全部已落账账单**（官方「已导入管理 → 删除」语义），不可恢复——client 返回、CLI（新增命令，执行前 stderr 警告 + 帮助文本）、MCP 工具描述、README 与实测记录均已醒目标注。
- 离线测试 144 个全过（新增 15：平台解析、13 列识别、重复文件翻译、删包警告、模板获取的 live/builtin 两路、CLI/MCP 表面）。

## [0.8.1] - 2026-12-04

### Fixed

- **标签组排序回拉误报**：`/tag/list` 末尾恒有一个系统默认组（id 为空、sort=1000、服务端固定置尾），`reorder_tag_groups` 此前把默认组也算进提交与回拉核验，导致排序必然误报失败（服务端实际排序已生效）。现提交与核验只针对用户组。已在测试账号实测复验：建两组双向 reorder 均核验通过。
- **CLI `card-add` 缺省类型必失败**：parser 的 `--type` 缺省值是字符串 `"0"`，直传 client 被拒（client 只认 int 或命名类型），缺省调用必报 PARAM。CLI 层新增类型转换（数字字符串转 int、命名类型透传），`card-add`/`card-edit` 共用，并补 3 个回归测试。已在测试账号实测复验：缺省参数建卡成功。
- **import_pack_bills 已知限制明示**：`/import/packbills` 在官方客户端 4.5.6 中确证存在，但网页画像路由未开放该 action——主会话在测试账号用现成导入包以四种参数形态实测均回 "Action 'packbills' was not found on handler 'import'"，与包状态无关，属已知限制、非参数问题。此前工具把服务端原文直接抛给用户；现改为客户端侧直接抛 UNSUPPORTED 已知限制错误（不再发请求），并指引改用普通账单查询按账单顶层 `packid` 查看包内账单。README 与实测记录同步标注为已知限制。

### Notes

- 本版为 v0.8.0 全量实测（264 用例）抓到的 3 个真 bug 的修复版，离线测试 129 个全过。

## [0.8.0] - 2026-12-04

### Added

- **分类排序**：`qianji category-reorder` 命令与 `qianji_reorder_categories` 工具（`/category/reorder3`，v = 数字嵌套数组 `[[顶层 id…], [父 1 的子 id…], …]`，服务端按下标重写 sort；回拉 sort 与顺序核验）。
- **账单标签**：新建账单支持带标签（`qianji add --tags` / `qianji_add_bill` 的 tags 参数，extra.tags = tagId 字符串数组）；改账支持标签与 flag（`qianji edit --tags/--flag` / `qianji_update_bill`，按铁律——changelist 更新项顶层 `"tags"` 与 extra.tags 同时出现才落库，缺一则 extra 被清；flag 位义 1=不计收支、2=不计预算，可叠加）；批量改账支持 `values.tags`（`[]` 清空）与 `values.flag`（`qianji batch-modify --tags/--flag` / `qianji_batch_modify_bills`）。未传 tags/flag 时原值保留。
- **信用卡资产创建**：`qianji asset-add --credit` 命令与 `qianji_create_credit_asset` 工具（`/asset/submit`，type=2/stype=21；credit 线上键名是 `credit`，描述性键 `{"statedate", "paydate", "statein", "limit"}` 原样落库，混淆键 a–h 不可用；icon/color 取类型表）。写入后经 `/asset/info` 回拉 credit 核验。
- **卡包写入**：卡包（银行卡/存折/债券/信用卡的卡号整理器，非资产）增删改排序全套——`qianji card-add/card-edit/card-delete/card-reorder` 与 `qianji_create_user_card` / `qianji_update_user_card` / `qianji_delete_user_card` / `qianji_reorder_user_cards`（`/usercard/submit` 的 v=toSubmitJson，images 是数组的 JSON 字符串；服务端给卡号加空格分段、缺省补默认 bankicon，核验时卡号只比数字）。
- **第三方导入写链路**：`qianji import-file` 命令与 `qianji_import_file` / `qianji_import_delete_pack` 工具（`/common/uploadtoken {dt: "3"}` 拿七牛 token → 七牛 http 表单上传（key 用 `importfile/` 前缀）→ `/import/submitfile` → `/import/confirmresult` 确认落账（回拉带 packid 的账单核验）→ `/import/deletepack` 清理；模板 pt=77 的 CSV 列序：日期,类型,金额,分类,子分类,账户,备注）。
- **小件**：资产统计截止月 `qianji asset-statend` / `qianji_set_asset_statend`（`/asset/statend`，v=YYYYMM，仅隐藏资产可用，落 extra.emonth）；改个人资料 `qianji profile-update` / `qianji_update_user_profile`（`/user/update`，v 只含变更字段）。
- **标签开关自动开启**：写标签 / 给账单挂标签时，工具自动开启账号标签开关（tagon）：先查 `/client/init` 的 userconfigs.tagon，未开启则调 `/user/updateconfig` 置 `{"tagon": 1}` 并回拉确认（结果在客户端实例内缓存）；纯读操作不触发。tagon 只是普通用户开关（可开可关），与报销的一次性迁移不同，无需确认。
- **建分类提示 App 出现时延**：建分类成功提示中说明 App 侧约 30 分钟节流（App 分类只存本地库、非强制刷新 30 分钟内不重复拉 listv2，账单页下拉刷新不碰分类），避免新建分类后在 App 里一时看不到被误认为失败。
- **普通用户与会员权限边界落地**：client 新增 `ENTITLEMENTS` 权限边界表单一事实源（逐项标注普通/会员口径与证据等级：实证、官方会员清单、未验）；账号档位由 `/client/init` 的 `userinfo.viptype/vipstart/vipend` 判定（2026-12-04 实测普通账号三者均为 -1），`qianji profile` / `qianji_user_profile` 返回带 `membership`，另有 `client.entitlements()` 只读出口。**前端拦截（主防线）**：普通用户口径下——建标签前先数标签总数、达上限 6 个直接拦截（超限会让 App 标签页空白，绝不先提交）；预算读取、存钱计划写（存入/取消/删除，疑似会员口径）、周期记账写（开关/删除/重置）、分期写（删除/提前还款）、多账本（隐藏/排序）、共享账本（成员/邀请码）在提交目标写请求前直接拦下并提示会员功能；首次档位判断可能先发一次 `/client/init` 只读请求；账单多标签拦截文案改为权限边界口径（普通用户每笔限 1 个标签、会员未验，不再表述为服务端问题）。会员档位下上述限额类拦截全部放行（不臆造会员上限）、保留回拉核验；档位无法判定时按普通用户保守口径。**服务端码翻译（兜底）**：`call` 层把会员门槛的 8888（em 含会员字样或路径在门控表内、且非版本文案）与存钱写家族的 9002 统一翻成 MEMBERSHIP 错误并点名功能，其余 8888/9002 保持原口径。

### Fixed（发版前实测修复，未发布）

- **信用卡资产核验误报**：服务端把提交的 limit 10000.0 回成 10000，核验改按 Decimal 数值比较，不再因格式不同误报 WRITE_UNCONFIRMED。
- **导入链路**：submitfile 的包实际嵌在响应 `data.pack` 下（顶层无 id），且未确认的包不进 packs 列表——客户端改为解包 `data.pack`（并保留轮询 packs 作兜底）；确认落账的核验改认账单**顶层** `packid` 字段（实测导入账单没有 extra）。
- **账单多标签防损**：实测确证 extra.tags 传 2 个以上标签时服务端会丢弃整段 extra（改账还会连带清掉账单原有标签/flag）——新建/改账/批量改账在提交前直接拒绝 2 个以上标签（UNSUPPORTED），一笔账单经接口只能挂 1 个标签；单标签的新建/改账/批量与「只改金额保留标签」均已实测通过。
- **分类列表漏显子分类**：CLI `categories` 与 MCP `qianji_categories` 此前从同步结果拼分类列表，而 sync 只带与账单相关/增量的分类子集（实测全量 39 个、sync 只回 5 个），刚建的子分类（如「三餐」下的「早餐」）不显示。改走 `/category/listv2` 全量目录（client 新增公开方法 `list_categories`），按目录树序展示（父分类后紧跟其子分类）；账单列表（CLI 与 MCP `qianji_bills` 新增 `category_name`）、搜索、CSV 导出与统计的分类名/层级解析改为 sync ∪ 全量目录合并（以全量为准），挂在新子分类下的账单不再显示空分类名、统计归并一级分类正确。

### Notes

- 实测证据：离线测试 126 个全过（含权限边界新增 19 个：档位判定、普通用户目标写请求零提交断言——首次档位判断可能先发一次 `/client/init` 只读请求；预热档位缓存后，被拦操作在 FakeServer 侧目标写请求计数为 0、会员放行、8888/9002 翻译兜底）。真实账号实测（一次性验收流程）11/13 PASS：标签组与单标签新建、批量改 tags+flag、分类 reorder3、信用卡资产、usercard 全周期、导入全链路、statend、改名往返、清理与终态回基线均 PASS；仅 B2/B3 两项 FAIL——脚本预期「一笔账单挂 2 个标签」，与服务端多标签丢弃 extra 的实测行为冲突（详见 Fixed 第三条）；后经 App 实证，单标签为普通用户权限口径（每笔限 1 个标签），口径已定，按此发布。权限边界专项实测（2026-12-04，零写脏）：测试账号档位识别为 free（vip 三字段 -1）、标签计数 4 与账号实际一致、2 标签建账被提交前拦截且账单数前后不变、预算读取被前端拦截（MEMBERSHIP，未发请求）。
- MCP 工具 76 → 86（新增 10 个）。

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

- 转账与信用卡还款：`qianji transfer` / `qianji repay` 命令与 `qianji_transfer` / `qianji_repayment` 工具。money 为来源总出账，可带手续费或优惠（二选一），账单金额 = 出账 − |手续费/优惠| 即目标实际入账；成功标准含回拉账单核对与两资产余额变动核对。协议依据实际客户端请求行为整理，含费情形已在真实服务端验证余额口径。
- 资产删除：`qianji asset-delete` 与 `qianji_delete_asset`（`/asset/delete`，参数名为 did；回拉核验确实消失）。
- 分类全套：创建改走现行端点 `/category/submitv2`，`category-add --parent` 支持子分类；新增 `category-edit` / `category-delete` 命令与 `qianji_update_category` / `qianji_delete_category` 工具。
- 标签全套：`qianji tags`、`tag-group-add/edit/delete`、`tag-add/edit/delete/archive` 命令与对应的 8 个 MCP 工具（submitgroup 的 v 为组名纯字符串；submittag 的 v 为 JSON；归档端点为状态开关，本工具做了幂等处理）。

### Notes

- 本版多项协议来自实际客户端请求行为（端点名与参数名逐一核对），全部写操作均已在测试账号实测并回拉核验。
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
  - 写入走 `/bill/syncall`，载荷按实际请求行为整理；数字字段以真正的 JSON 数字 token 编码（长 ID 不丢精度）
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

- 核心功能零第三方 Python 依赖；模板在线刷新可能使用 `curl` 并回退内置模板；ID 与金额全程字符串 + Decimal，无损处理
- 传输层用 `http.client` 逐字发送全小写请求头：钱迹服务端按小写头名读取画像字段且大小写敏感，`urllib` 会把头名首字母大写，导致所有已认证接口返回 ec=8888「当前版本太旧」
- 会话存 `~/.config/qianji-mcp/`（文件 0600），密码只在本机即时 MD5 后发送，从不落盘
- 严格只读：代码中不存在任何写接口调用；未知上游结构直接报错，不伪装成空数据
