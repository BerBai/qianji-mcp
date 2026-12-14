# qianji-mcp

钱迹（Qianji）非官方 CLI 与只读 MCP 服务器：核心功能零第三方 Python 依赖。
让支持 MCP 的客户端（Muse、Codex 等）查询你的钱迹账本、账单、分类、预算、做本地统计；CLI 同时支持常用记账与账本管理操作。

> ⚠️ **非官方项目**，与钱迹官方无关联，也未获其授权或背书。钱迹没有公开的云端 API；
> 本项目是 clean-room 互操作性实现，协议行为仅依据公开资料和黑盒请求/响应观察整理，
> 不包含 APK、反编译产物、官方客户端源码或未授权第三方源码。来源与许可见
> [PROVENANCE.md](PROVENANCE.md) 和 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
> 本项目仍需模拟客户端画像访问私有接口，接口可能随时变更，也可能违反
> [钱迹用户协议](https://docs.qianjiapp.com/user_agreement.html)中关于反向工程和
> 未经授权第三方工具的限制。官方已发布[破解行为封禁说明](https://docs.qianjiapp.com/blogs/about_crack.html)，
> 服务端可能检测非官方客户端或异常调用，导致登录权限受限、功能限制、同步异常或永久封禁。
> 请优先使用专用测试账号、先备份数据，并自行评估账号、数据与合规风险。

## 特性

- **CLI 查询 + 常用写操作**：记账（含外币与批量导入）、改账、删账、退款、报销/取消报销、转账、信用卡还款、资产增删改、分类增删改（含子分类）、标签全套。多数写入后自动回拉核验；无法回拉的少数场景会明确返回 `verified=false` 或“未确认”。使用标签功能时工具会自动开启账号标签开关（tagon），无需手动开启。
- **MCP 永久只读**：MCP 仅暴露只读工具；默认 `core` 暴露 11 个只读核心工具，设置 `QIANJI_MCP_TOOLSET=full` 后暴露 16 个只读工具。所有写操作仅在 CLI 提供。专用 PII 工具（卡包、登录记录、个人资料、成员、邀请码等）不暴露；分类/资产/账单等业务查询仍可能返回明细，字段白名单已在 round 3 收敛。raw text 默认隐藏，只有显式 `include_raw_text=true` 才返回，并在结果中标记 `untrusted_data=true`。
- **核心零依赖**：核心功能零第三方 Python 依赖，只使用 Python 3 标准库，需 Python 3.9+；模板在线刷新可能调用系统 `curl`，失败时回退内置模板。推荐用 pipx/uv 安装后使用 `qianji` 与 `qianji-mcp` 命令。
- **金额无损**：ID 与金额全程按字符串 + Decimal 处理，不用 float。
- **诚实报错**：上游返回未知结构时直接报错，绝不把异常说成「没有数据」；写入结果不明确时报「未确认」，绝不谎报成功。

## 工具一览

> 下表是 CLI 能力与工具命名参考。MCP 永久只读：默认 `core` 暴露 11 个只读核心工具，`QIANJI_MCP_TOOLSET=full` 时暴露 16 个只读工具；所有新增、修改、删除、排序、隐藏、存入、开关、迁移等写操作均只在 CLI 提供。
>
> 专用 PII 工具（卡包、登录记录、个人资料、成员、邀请码等）不暴露；分类/资产/账单等业务查询仍可能返回明细，字段白名单已在 round 3 收敛。raw text 默认隐藏，只有显式 `include_raw_text=true` 才返回，并在结果中标记 `untrusted_data=true`。
>
> Core 11：`status`、`books`、`bills`、`categories`、`budget`、`stats`、`assets`、`tags`、`currencies`、`search_bills`、`find_duplicates`。Full 只读 16：在上述 11 个之外增加 `debts`、`saving_plans`、`repeat_tasks`、`installments`、`asset_info`。

| 工具名 | CLI 作用（MCP 永久只读） |
|---|---|
| `qianji_status` | 登录态、主币种、账本列表 |
| `qianji_books` | 账本列表（可含隐藏账本） |
| `qianji_bills` | 按账本 + 日期范围查账单 |
| `qianji_categories` | 分类层级 |
| `qianji_budget` | 月/年预算、已用、剩余 |
| `qianji_stats` | 本地统计：收支汇总、分类汇总、月度趋势（退款在发生期抵扣原分类；转账/信用卡还款/报销单列） |
| `qianji_add_bill` | **记一笔普通账单**（支出/收入/待报销；支持外币：currency 给原币币种、自动折算并记录原币；支持 tags 打标签；写入后回拉核验） |
| `qianji_add_bills` | **批量记账**（数组一次提交，逐笔核验；支持 tags） |
| `qianji_currencies` | 币种表与本位币（baseprice 折算价） |
| `qianji_update_bill` | **修改一笔账单**（金额/分类/类型/备注/日期/标签/flag） |
| `qianji_delete_bill` | **删除一笔账单**（仅 CLI；不可恢复） |
| `qianji_assets` | 资产账户列表（余额与分组） |
| `qianji_create_asset` | **新建资产账户**（名称 + 初始余额；写入后回拉核验） |
| `qianji_update_asset` | **修改资产账户**（名称/余额/图标/颜色/备注） |
| `qianji_create_category` | **新建分类**（支出/收入，可指定账本；parent 给父分类时建子分类） |
| `qianji_update_category` | **修改分类**（名称/图标） |
| `qianji_delete_category` | **删除分类**（仅 CLI） |
| `qianji_transfer` | **资产间转账**（可带手续费/优惠；余额变动核验） |
| `qianji_repayment` | **信用卡还款**（资产间划转） |
| `qianji_delete_asset` | **删除资产**（仅 CLI） |
| `qianji_tags` | 标签组与标签列表 |
| `qianji_create_tag_group` / `qianji_update_tag_group` / `qianji_delete_tag_group` | **标签组增删改**（删除仅 CLI） |
| `qianji_create_tag` / `qianji_update_tag` / `qianji_delete_tag` / `qianji_archive_tag` | **标签增删改与归档**（删除/归档仅 CLI） |
| `qianji_batch_modify_bills` | **批量改账**（仅 CLI；仅本人创建的账单；统一改分类/备注/日期/账本/标签/flag，逐笔核验） |
| `qianji_batch_delete_bills` | **批量删账**（仅 CLI；仅本人创建的账单） |
| `qianji_set_asset_hidden` | **隐藏/显示资产** |
| `qianji_saving_plans` / `qianji_repeat_tasks` / `qianji_installments` | 存钱计划 / 周期记账 / 分期计划列表（只读） |
| `qianji_debts` | 借入/借出记录 |
| `qianji_create_loan` | **新建借入/借出**（方向决定金额符号，起止日期/对方资产可选） |
| `qianji_finish_loan` | **借贷结清**（仅 CLI） |
| `qianji_create_refund` | **对一笔支出退款**（可部分退） |
| `qianji_reimburse_bill` | **报销一笔待报销账单** |
| `qianji_cancel_reimbursement` | **取消报销关系**（仅 CLI） |
| `qianji_upgrade_reimbursement` | 一次性账号迁移：启用新版报销（仅 CLI；账号级，慎用） |
| `qianji_search_bills` | 关键词搜索账单（本地匹配备注/描述/分类名） |
| `qianji_export_bills_csv` | 导出账单 CSV 文本（仅 CLI；完整账单数据） |
| `qianji_find_duplicates` | 重复账单检测（本地：同日同额同分类同备注成组） |
| `qianji_create_categories` | **批量新建分类**（可带父分类批量建子分类） |
| `qianji_move_subcategory` / `qianji_change_category_level` | **子分类迁移父级 / 分类改层级**（升一级或降为子分类） |
| `qianji_category_delete_check` / `qianji_asset_delete_check` | 删除分类/资产前检查（仅 CLI；只读维护） |
| `qianji_category_icons` / `qianji_asset_types` / `qianji_banks` / `qianji_book_types` | 分类图标库 / 资产类型表 / 银行列表 / 账本类型表（仅 CLI；只读目录） |
| `qianji_asset_info` | 资产详情（只读） |
| `qianji_reorder_assets` / `qianji_reorder_books` / `qianji_reorder_tag_groups` / `qianji_reorder_tags` | **资产/账本/标签组/标签排序** |
| `qianji_set_book_hidden` | **隐藏/显示账本** |
| `qianji_book_members` | 共享账本成员列表（仅 CLI；只读） |
| `qianji_create_saving_plan` | **新建存钱计划**（custom 目标金额型 / fixedAmount 定额周期型，其余 mode 可自备 rule 整表，写入后回拉核验） |
| `qianji_saving_deposit` / `qianji_saving_cancel_deposit` / `qianji_delete_saving_plan` | **存钱计划存入/取消存入/删除**（取消存入/删除仅 CLI） |
| `qianji_create_repeat_task` | **新建周期记账任务**（会员功能；周期类型/值/开始日期/金额/分类，写入后回拉核验） |
| `qianji_toggle_repeat_task` / `qianji_delete_repeat_task` / `qianji_reset_repeat_count` | **周期任务开关/删除/重置计数**（任务可由 `qianji_create_repeat_task` 创建，也可先在 App 中创建；删除/重置仅 CLI） |
| `qianji_create_installment` | **新建分期计划**（须挂信用卡资产，创建即生成首期账单，核验以提交响应为准） |
| `qianji_delete_installment` / `qianji_prepay_installment` | **分期删除/提前还款**（仅 CLI） |
| `qianji_budget_set` / `qianji_budget_delete` | **设置/删除预算**（删除仅 CLI；会员功能；总预算或分类预算，全量替换语义、先拉全量合并后整集提交） |
| `qianji_book_invite_code` / `qianji_book_info_by_code` | 共享账本邀请码生成 / 按邀请码查账本（仅 CLI；敏感能力） |
| `qianji_user_cards` | 卡包卡片列表（仅 CLI；银行卡/存折/债券/信用卡卡号整理器，非资产；卡号默认脱敏） |
| `qianji_create_user_card` / `qianji_update_user_card` / `qianji_delete_user_card` / `qianji_reorder_user_cards` | **卡包卡片增删改与排序**（仅 CLI；PII；删除不可恢复） |
| `qianji_reorder_categories` | **分类排序**（数字嵌套数组，第一组为顶层分类） |
| `qianji_create_credit_asset` | **新建信用卡资产**（账单日/还款日/出账日归属开关/额度） |
| `qianji_set_asset_statend` | **设置资产统计截止月**（仅隐藏资产可用） |
| `qianji_update_user_profile` | **改个人资料**（仅 CLI；改名/头像） |
| `qianji_login_records` / `qianji_user_profile` | 登录记录 / 个人资料（仅 CLI；只读 PII） |

> 第三方账单导入（支付宝/微信/银行等 CSV）、导入包管理和导入模板仅在 CLI 的 `advanced` 命令中提供，不进入 MCP。`advanced` 只是命名空间别名，不是权限或隐藏边界。原因是这类文件本身是完整账单数据，且上传链路涉及外部存储和文件名处理，不适合作为模型可调用的工具暴露。

## 安装

推荐用 [pipx](https://pipx.pypa.io/) 或 [uv](https://docs.astral.sh/uv/) 安装为独立命令。

正式版（可复现，指向 `v1.1.1` tag）：

```bash
pipx install "git+https://github.com/BerBai/qianji-mcp.git@v1.1.1"
# 或
uv tool install "git+https://github.com/BerBai/qianji-mcp.git@v1.1.1"
```

装好后得到两个命令：`qianji`（CLI）和 `qianji-mcp`（只读 MCP 服务器）。也可以克隆仓库后在仓库目录 `pip install .`。

随包提供 agent skill（供 Codex 等使用），一条命令即可安装：

```bash
qianji skill install                 # 默认软链到 $CODEX_HOME/skills/qianji（未设置时 ~/.codex/skills/qianji）
qianji skill install --method copy   # 快照模式（复制，不随 CLI 升级变化）
qianji skill status                  # 查看安装方式、版本与是否悬空
qianji skill uninstall               # 卸载前清理（先于 pipx/uv uninstall）
qianji skill path                    # 查看随包 SKILL.md 位置
qianji skill print                   # 直接输出内容
```

默认 `auto`：macOS/Linux 创建目录软链（随 CLI 升级自动更新），Windows 或软链失败时回退复制并明确提示。
卸载 CLI 前请先执行 `qianji skill uninstall`，避免留下悬空软链；换 Python 版本后可用 `qianji skill status` 检查。

skill 与 CLI 在同一个 wheel/sdist 中发布，`metadata.version` 与包版本由 CI 和发布门禁强制一致。

开发版（跟进最新修复）：把上面的 `@v1.1.1` 替换为 `@dev`。

> `v0.11.1` 及更早的 tag/release 属于历史版本，未纳入本分支的 clean-room 来源基线，也不受本分支 MIT 授权覆盖；请勿继续使用。当前仍以 manual-only release 和独立审批作为发布门禁。

## 快速开始

### 1. 登录（只做一次）

```bash
qianji login
```

- 邮箱普通输入，密码无回显输入；密码只在本机即时 MD5 后发送，**明文不落盘、不进日志**。该摘要在上游协议中仍可视为登录凭据，请勿复用其他账号密码，并确保本机与配置目录可信。
- 配置目录默认 `~/.config/qianji-mcp`（0700）；`session.json` 只含 uid / utoken / devid（0600），
  设备 ID 存同目录 `device.json`（0600）；写入使用随机临时文件 + 原子替换。可用环境变量 `QIANJI_CONFIG_DIR` 改目录。
- 旧版脚本模式放在 `~/qianji-mcp/` 的会话文件会被自动读取（回退兼容）。
- 这两个文件是敏感文件，**不要提交、不要分享**。`qianji logout` 可删除本机会话。
- **请求频率**：钱迹服务端对密集请求会间歇回 ec=9002「请求错误」（2026-12-04 实测，疑似按频率限流）。客户端内置限速：同一进程内相邻请求至少间隔 1 秒（环境变量 `QIANJI_MIN_INTERVAL_MS` 可调，设 0 关闭）；纯读接口遇 9002 自动退避重试（8 秒、20 秒各一次），写接口不自动重试（防重复落账）。批量操作请勿再在外部并发猛打。

### 2. 自检（可选）

```bash
qianji status        # 登录态与账本列表
qianji stats --month 2026-11
```

### 3. 接入 MCP 客户端

Muse：

```bash
Muse mcp add --scope user qianji -- qianji-mcp
Muse mcp list   # 应显示 qianji ✓ Connected
```

通用 MCP 配置（JSON）：

```json
{
  "mcpServers": {
    "qianji": {
      "command": "qianji-mcp"
    }
  }
}
```

Codex `~/.codex/config.toml`：

```toml
[mcp_servers.qianji]
command = "qianji-mcp"

[mcp_servers.qianji.env]
QIANJI_MCP_TOOLSET = "core"
```

会话过期时重跑 `qianji login` 再重启客户端会话即可。

### 4. MCP 只读与输出边界

- **永久只读 core / full**：MCP 永久只读，仅提供只读工具。默认 `core` 暴露 11 个只读核心工具；设置 `QIANJI_MCP_TOOLSET=full` 后暴露 16 个只读工具。所有写操作仅在 CLI 提供。
- **专用 PII 工具边界**：卡包、登录记录、个人资料、成员、邀请码等专用 PII 工具不暴露；分类/资产/账单等业务查询仍可能返回明细，字段白名单已在 round 3 收敛。MCP 也不暴露删除、批量改删、账号迁移、结清等破坏性工具；CLI 危险命令仍需 `--yes`，或在交互终端中确认。
- **敏感字段**：卡包查询与卡片写入仅在 CLI 提供；`cards`、`card-add`、`card-edit` 默认脱敏。完整卡号只允许在 stdin/stdout 均为 TTY 时通过 `--show-sensitive` 并二次确认显示；`card-add`/`card-edit` 的卡号输入使用 `--cardno-stdin` 或 TTY 隐藏提示，禁止通过 argv 传卡号。
- **输出边界**：MCP 返回的分类/资产/账单等数据仍会发送给 MCP 客户端，并可能进入模型上下文、客户端日志或会话历史。raw text 默认隐藏，只有显式 `include_raw_text=true` 才返回，并在结果中标记 `untrusted_data=true`。请只在可信客户端中使用，避免把输出粘贴到公开渠道。

## 命令行（CLI）

终端里直接查；CLI 还保留 MCP 未暴露的敏感与维护能力。高级/维护命令可用 `qianji advanced <command> ...` 访问，但 `advanced` 只是命名空间别名，不是权限或隐藏边界；旧的平铺写法仍兼容，命令仍会出现在顶层 help：

```bash
qianji status                                   # 登录态与账本
qianji books                                    # 账本列表
qianji bills --month 2026-11                    # 某月账单
qianji stats --month 2026-11                    # 某月收支统计
qianji stats --from 2026-01-01 --to 2026-03-31  # 区间统计
qianji budget --month 2026-11                   # 预算与剩余
qianji categories                               # 分类层级
qianji add --money 12.50 --category 餐饮 --book 日常收支  # 记一笔支出（写入后自动核验）
qianji add --money 8000 --category 工资 --income --book 日常收支
qianji add --money 99 --category 交通 --reimbursable --book 日常收支  # 记一笔待报销支出
qianji add --money 12.50 --category 餐饮 --book 日常收支 --asset 现金钱包  # 记一笔支出并挂到资产
qianji edit --id <账单ID> --money 15.00         # 改账
qianji edit --id <账单ID> --asset 现金钱包      # 改挂资产（--asset -1 解除关联）
qianji delete --id <账单ID>                     # 删账（不可恢复）
qianji refund --id <支出ID> --money 4.00        # 退款（可部分退）
qianji reimburse --id <待报销ID> --money 99     # 报销
qianji add --money 100 --currency USD --category 餐饮 --book 日常收支   # 外币账单：100 美元按汇率折本位币并记录原币
qianji add --money 100 --currency USD --base-money 668 --category 餐饮 --book 日常收支  # 以实际结算额为准
qianji currencies                               # 币种表与汇率
qianji import --file bills.csv --book 日常收支  # CSV 批量导入（见下）
qianji assets                                   # 资产账户与余额
qianji asset-add --name 现金钱包 --money 100    # 新建资产（写入后自动核验）
qianji asset-edit --id <资产ID> --money 250     # 改资产余额/名称等
qianji asset-delete --id <资产ID>               # 删资产
qianji asset-hide --id <资产ID>                 # 隐藏资产（asset-show 恢复）
qianji batch-modify --ids <ID1,ID2> --category <分类ID>   # 批量改账（仅本人账单）
qianji batch-delete --ids <ID1,ID2>             # 批量删账（仅本人账单）
qianji savings                                  # 存钱计划（只读）
qianji repeats                                  # 周期记账任务（只读）
qianji installments                             # 分期计划（只读）
qianji transfer --from <转出资产ID> --to <转入资产ID> --money 100 --book 日常收支   # 转账（--fee/--discount 可选）
qianji repay --from <还款资产ID> --to <信用卡资产ID> --money 500 --book 日常收支        # 信用卡还款
qianji category-add --name 宠物                 # 新建支出一级分类
qianji category-add --name 猫粮 --parent 宠物   # 新建子分类
qianji category-edit --id <分类ID> --name 宠物用品        # 改分类
qianji category-delete --id <分类ID>            # 删分类
qianji tags                                     # 标签组与标签
qianji tag-group-add --name 场景                # 新建标签组
qianji tag-add --name 出差 --group 场景 --color "#FF0000" # 新建标签
qianji debts                                    # 借入/借出
qianji loan-add --name 张三 --money 1000 --direction borrow --start 2026-12-01 --end 2027-03-01 --book 日常收支  # 新建借入
qianji loan-finish --id <借贷ID>                # 借贷结清
qianji search --keyword 拉面                    # 关键词搜索账单（本地）
qianji export --file bills-out.csv              # 导出账单 CSV（本地，文件权限 0600）
qianji duplicates                               # 重复账单检测（本地）
qianji category-add-multiple --names 宠物,旅行,数码   # 批量建分类
qianji category-move --id <子分类ID> --parent <父分类ID>  # 子分类迁移
qianji category-level --id <分类ID>             # 子分类升为一级（--parent 则降级）
qianji category-delete-check --id <分类ID>      # 删分类前检查
qianji asset-info --id <资产ID>                 # 资产详情
qianji asset-reorder --ids <资产ID1>,<资产ID2>  # 资产排序
qianji book-hide --book <账本ID>                # 隐藏账本（book-show 恢复）
qianji book-members --book 日常收支             # 共享账本成员
qianji saving-create --name 旅行基金 --total 3000   # 新建存钱计划（--mode fixedAmount 为定额周期型）
qianji saving-deposit --id <计划ID> --money 100 # 存钱计划存入
qianji repeat-create --money 9.99 --category 餐饮 --type month --values 1 --start 2027-01-01 --book 日常收支  # 新建周期记账任务（会员功能）
qianji repeat-toggle --id <任务ID>              # 周期任务开关
qianji installment-create --asset <信用卡资产ID> --money 1200 --category 餐饮 --count 12 --start 2027-01-01  # 新建分期计划
qianji installment-delete --id <分期ID>         # 删除分期计划
qianji budget-set --money 3000 --month 2026-11 --book 日常收支  # 设置总预算（会员功能；--category 分类名 = 分类预算）
qianji budget-delete --category <分类ID> --month 2026-11 --book 日常收支  # 删除一条分类预算
qianji cards                                    # 用户卡片（只读；cards/card-add/card-edit 默认脱敏）
qianji cards --show-sensitive                   # 显示完整卡号（仅 TTY + 二次确认）
qianji advanced import-platforms                # 第三方导入平台全表（只读，服务端下发）
qianji advanced import-template --out tpl.csv   # 获取官方 13 列导入模板（推荐写文件）
qianji advanced import-template --raw > tpl.csv # 非 TTY stdout 必须显式 --raw
qianji advanced import-file --file tpl.csv --pt 模板导入 --book 日常收支  # 第三方导入（确认时会显示文件/资产/平台和七牛上传提示）
qianji advanced import-delete-pack --id <包ID>  # ⚠ 删包会连带删除该包全部账单，不可恢复
qianji login-records                            # 登录记录（只读）
qianji profile                                  # 个人资料（只读）
```

- 不带 `--book` = 全部账本合计；`--book 账本名或 bookid` 只看单个账本。
- 写操作在账号有多个账本时必须显式传 `--book`；交互终端未给时会列出账本供选择，非交互未给会报 `BOOK_REQUIRED`。单账本账号可省略，例如 `qianji add --money 12.50 --category 餐饮`。
- 账号有资产时，`add` / `import` / `repeat-create` 必须指定付款/收款资产：`--asset <名称或 ID>` 把账单挂到资产，交互终端未给时会列出资产供选择，非交互未给报 `ASSET_REQUIRED`，不会静默记成不关联资产的账单；确需不关联时显式传 `--no-asset`（成功结果会标注未关联）。`edit --asset` 改挂、`edit --asset -1` 解除关联。写入后会核验资产余额变动；退款自动继承原支出资产并核验余额回补（退款单不可编辑，改挂须删退款单后重新退款）。
- 除 `login` / `logout` 外，所有命令支持 `--json` 输出机器可读结果。

CSV 导入格式（首行表头，除 date/money/category 外均可留空）：

```csv
date,type,money,category,remark,currency,base_money,book,asset
2026-12-01,支出,12.50,餐饮,午饭,,,,现金钱包
2026-12-02,支出,100,餐饮,美元餐,USD,,,现金钱包
2026-12-03,收入,8000,工资,,,,,储蓄卡
```

type 可填 支出/收入/待报销；currency 给出时 money 为原币金额；book 列可逐行指定账本；asset 列可逐行指定付款/收款资产（行内优先于 `--asset` 默认值，账号有资产时每行都须有资产，确需不关联传 `--no-asset`）。全部行校验通过才提交，任一行有误整体放弃并逐行报因。

## 测试

```bash
python3 -m unittest discover -s tests -v
```

538 个离线测试（假传输层/桩客户端，不连真实账号）：签名对照、登录（密码只发 MD5）、同步分页与大整数 ID 无损、退款抵扣统计、预算参数编码、未知结构报错、CLI 口径（全账本/单账本/月份范围）、写入全家桶（记账/改账/删账/退款/报销/转账/还款/批量改删/资产与分类与标签的增删改、借贷创建与结清、本地搜索/导出/查重、分类批量建与迁移/改层级、资产与账本排序、账本隐藏、存钱计划创建与存入/删除、周期记账创建与管理、分期创建与删除、预算设置/删除的全量替换防误清，含回拉核验口径）、多账本写入选账本（非交互拒绝、交互选择、单账本免选、显式主账本、导入逐行账本）、按账本遍历拉取（-1 起拉后过滤、非主账本记账核验）、资产挂账（建账余额核验、改挂/解除、删账回滚、批量改不改 assetid、非法 asset_id 零提交、未指定资产 `ASSET_REQUIRED` 拒绝与交互选择、导入逐行资产、退款继承原资产）、权限边界（档位判定、普通用户目标写请求零提交断言（首次档位判断可能先发一次 `/client/init` 只读请求）、会员放行、8888 会员翻译兜底）。

## 版本规范

严格遵循 [SemVer](https://semver.org/lang/zh-CN/)：MAJOR 为不兼容的 API 修改，MINOR 为向后兼容的新功能（递增时 PATCH 归零），PATCH 为向后兼容的问题修复。版本号写在 `pyproject.toml`。发布保持 manual-only：release 仅通过 GitHub Actions 的 `workflow_dispatch` 手动触发，运行前必须确认 clean-room 来源/第三方声明审查和独立审批，不会在 push dev 时自动发版；已发布过的版本不会重复发版。

### 发布与供应链状态

- 正常发布不再在 workflow 中直接提交或 push `dev`。版本变更应通过一个 release PR 同时更新 `pyproject.toml`、`qianji_mcp/__init__.py`、`CHANGELOG.md` 和 `qianji_mcp/skills/qianji/SKILL.md`（`metadata.version`）；合并后在 `dev` 手动触发，审批通过才在同一个已合并 commit 上创建 annotated tag。`main` 保留为旧历史基线。
- 恢复发布只接受指向 `origin/dev` 祖先的 annotated tag，并要求 tag、`pyproject.toml`、`__init__.py`、`skills/qianji/SKILL.md` 四处版本一致。只有 draft release 允许补建/修复；已 published 的资产不可删除或替换，必须发新版本或走独立 break-glass 流程。
- release build 会在发布前重跑 actionlint 和 pinned gitleaks；发布包生成覆盖完整 bundle 的 `BUNDLE.sha256`（wheel/sdist/`dist/SHA256SUMS`/`__init__.py`/`CHANGELOG.md`/`commit_sha`），只读验证 job 和写发布 job 都先校验完整 bundle，再校验 dist SHA256SUMS、wheel/sdist 元数据及与已检出 commit 的一致性，避免只相信 artifact 中的元数据。
- CodeQL 现在覆盖 `main` 与 `dev` 的 pull request/push，并保留每周 schedule 和手动触发；`main` 与 `dev` 均启用 branch protection，`actionlint`、Secret scan、全部 Python 矩阵和 `Analyze Python` 是强制 required checks。
- Dependabot security updates 已启用；Actions 已固定到 SHA，仓库级 `sha_pinning_required` 已强制，允许的 Actions 已收紧到 `actions/*` 和 `github/codeql-action/*`（2026-12-06 实际状态）。
- `release` environment 当前为 `prevent_self_review=true`、`can_admins_bypass=false`，并限制到 protected branches；reviewer 仍只有 `BerBai`，所以还不是独立审批。`main` 与 `dev` 已启用 branch protection，`v*` tag ruleset 已禁止删除/移动，仓库 immutable releases 已启用（新 release 适用；历史 v0.11.1 不会追溯变更）。独立 release reviewer 仍是待补项。精确的 `gh api` 审计/重应用命令见 [CONTRIBUTING.md](CONTRIBUTING.md#repository-protection-runbook)。
- 构建工具已精确固定到 `build==1.4.4`、`twine==6.2.0`、`setuptools==82.0.1`，唯一版本源是 `pyproject.toml` 的 dev extra；CI/release 通过 `tools/check_build_tools.py` 动态校验，sdist smoke 使用 `--no-build-isolation`。仍没有 hash lock/`--require-hashes`，这是已知剩余硬化项。Dependabot 当前建议的 `setuptools==84.1.0` 在 2026-12-05 的 PyPI 尚不可安装，因此两个 setuptools 告警继续按上游补丁待发布跟踪，不擅自固定到无法构建的版本。

## 普通用户与会员权限边界

钱迹不少功能是会员专属。本工具把这条边界落到了客户端（单一事实源：`qianji_mcp/client.py` 的 `ENTITLEMENTS`）：**普通用户的目标写请求会在提交前被本地拦截**；首次判断会员档位时可能先发一次 `/client/init` 只读请求，但不会提交目标写请求，并明确提示这是会员功能；服务端返回的 8888/9002 只作兜底翻译（档位识别不了或服务端规则变化时）。账号档位由 `/client/init` 的 `userinfo.viptype/vipstart/vipend` 判定（普通账号三者均为 `-1`，2026-12-04 实测），`qianji profile` / `qianji_user_profile` 的返回里带 `membership` 字段；字段缺失无法判定时按普通用户保守口径执行。会员账号下，限额类拦截一律放行（会员口径未验、不臆造上限），只保留写入后的回拉核验。

| 功能 | 普通用户 | 会员 | 证据 | 工具行为 |
|---|---|---|---|---|
| 标签总数 | 上限 6 个 | 未验 | 实证（App 亲验；超限后 App 标签页空白） | 建标签前先计数，达上限直接拦截 |
| 每笔账单标签数 | 限 1 个 | 可用 | 实证（App 亲验 + 服务端行为吻合）；2026-12-04 会员账号双标签账单回拉两 ID 齐全 | 新建/改账/批量改账提交前拦截多标签 |
| 预算 | 不可用 | 可用 | 官方会员清单 + 服务端实测（回 8888）；2026-12-04 会员账号列表正常返回；同日测试账本内 submitv2 建/删分类预算实测成功（changelist 为全量替换集）；同日免费账号复核坐实：/budget/list 回 8888「请升级会员后再使用此功能」、budget_set 写流程第一步拉集合即被拒（读+写门槛坐实） | 读取/设置/删除前端拦截 |
| 多账本 | 不可用 | 可用 | 官方会员清单 + 服务端实测；2026-12-04 会员账号建测试账本成功；同日隐藏/排序以测试账本为靶实测通过、顺序已还原 | 账本隐藏/排序前端拦截（创建账本未提供） |
| 共享账本 | 不可用 | 可用 | 官方会员清单；2026-12-04 会员账号成员列表/邀请码实测通过 | 成员列表/邀请码前端拦截 |
| 周期记账 | 不可用 | 可用 | 官方会员清单 + 实测坐实：2026-12-04 会员账号按实体 @SerializedName 方言载荷（data.start / repeat.value / fromid / targetid）提交成功、回拉一致、删除干净；免费账号未实测创建、维持保守拦截 | 创建/开关/删除/重置计数前端拦截 |
| 分期管理 | 可用 | 可用 | 官方会员清单曾列会员功能，但实测无门槛：2026-12-04 会员账号按方言载荷（starttime / feetype="ave"）创建实测成功、首期账单自动生成、清理闭环；单期计划创建即完结不进 list；同日免费测试账号同载荷实测提交成功、生成账单可删、余额还原 | 无前端拦截（v0.11.1 摘除） |
| 存钱计划（写入） | 可用 | 可用 | 2026-12-04 结案：9002 真因是旧载荷 rule 缺 mode 键、startInSec 应为 start（注解方言），修正后会员账号创建/存入/删除全链路实测通过；同日免费测试账号用修正载荷全链路实测通过、列表归零——无会员门槛 | 无前端拦截（v0.11.1 摘除） |
| 资产负债表 & 资产趋势、账单图片、高级导出 | 不可用 | 可用 | 官方会员清单 | 工具未提供这些功能 |

## 已知限制

- **借贷已支持创建与结清（v0.7.0）**：走 `/asset/submit` 的借贷形态（type 恒 5、stype 51 借入 / 52 借出，金额符号由方向决定，loanInfo 用混淆键），已在测试账号双向实测。注意已结清的借贷（status 1）不再出现在普通资产列表中，只能经借贷列表查到；`asset-delete` 已兼容按 id 删除已结清借贷。借贷的对方账户仅作登记（extra.accountId），不联动对方资产余额。
- **存钱/分期/周期记账均已可创建（v0.11.0）**：三者的创建都栽在同一类问题上——服务端读的是实体 @SerializedName 注解方言而非 Java 字段名。存钱的 9002 已结案：旧载荷 rule 缺 `mode` 键、且 FixedAmount 的 `startInSec` 应为 `start`，残缺 rule 被前置校验拒绝，与会员门槛无关；修正后会员账号创建/存入/删除全链路实测通过，且免费测试账号同日实测全链路通过——存钱无会员门槛，v0.11.1 已摘除其前端拦截（`saving-create` / `qianji_create_saving_plan`，mode 只开放 custom 与 fixedAmount，其余 mode 可自备 rule 整表）。分期旧探针卡「请设置首期消费时间」是 `starttime` 键缺失（另 feetype 真值是 `ave` 不是 `average`）；免费测试账号同日实测提交成功、无会员门槛，v0.11.1 同步摘除分期前端拦截；`installment-create` / `qianji_create_installment` 已按方言实现（仅信用卡分期 TYPE_CREDIT，TYPE_LOAN 未实测未开放），注意单期计划创建即完结、不进分期列表，删除这类计划时返回 verified=false 并注明无法回拉核验；提前还款当前也只返回 verified=false，提示到 App 核查计划状态。周期记账见 `repeat-create`（仅支出/收入任务）。
- **预算写入已提供（v0.11.0），账本创建仍未提供**：`/budget/submitv2` 已在会员账号实测（2026-12-04 测试账本内建/删分类预算成功）——其 changelist 是 (账本, 周期) 范围的**全量替换集**，`budget-set` / `budget-delete` 一律先拉全量集合、合并/剔除后整集提交并回拉核验其余行无损，绝不盲提局部集；服务端不接受 money=0 的行，删除请用 budget-delete。`/book/submit` 虽已在会员账号验证通过，本工具仍暂不提供账本创建（隐藏/显示、排序、成员列表、邀请码已提供）。
- **报销需要一次性账号迁移**：未迁移的账号报销会报错，需先运行 `qianji upgrade-reimbursement`（账号级操作，工具不会自动执行）。
- **分类排序已提供（v0.8.0）**：`/category/reorder3`，v 为数字嵌套数组 `[[顶层 id…], [父 1 的子 id…], …]`（第七轮实测确证），`qianji category-reorder` / `qianji_reorder_categories`。
- **账单标签已提供（v0.8.0）**：新建账单可带标签（extra.tags = tagId 字符串数组）；改账按铁律——changelist 更新项顶层 `"tags"` 与 extra.tags 必须同时出现才落 extra；批量改账支持 `values.tags`（`[]` 清空）与 `values.flag`（位义 1=不计收支、2=不计预算，可叠加）。**单标签限制（普通用户口径，见「普通用户与会员权限边界」）**：普通用户一笔账单只能挂 1 个标签——传 2 个以上时服务端会丢弃整段 extra（改账还会清掉原有标签/flag），工具会在提交前直接拒绝多标签，不让这种提交落到服务端；会员可否多标签未验，会员账号下放行提交、保留回拉核验。
- **信用卡资产创建已提供（v0.8.0）**：`qianji asset-add --credit` / `qianji_create_credit_asset`（type=2/stype=21，credit 描述性键 `{"statedate", "paydate", "statein", "limit"}` 原样落库）。四个键的真实语义（2026-12-04 实际请求字段实证）：statedate=账单日（1-31）；paydate=还款日字符串（纯数字=当月该日、带 `d` 后缀=次月该日，如 `"5d"`=次月 5 号）；statein=**出账日账单归属开关**（0=算当期、1=算上一期）——旧版误标为「免息期天数」，v0.9.1 已纠正并加 0/1 校验，钱迹的免息期是 App 按账单日/还款日现算的展示值、不落库；limit=额度。
- **usercard 卡包写入已提供（v0.8.0）**：增删改排序全套（`qianji card-add/card-edit/card-delete/card-reorder`），卡包是银行卡/存折/债券/信用卡的卡号整理器（非资产）；服务端给卡号加空格分段、缺省补默认 bankicon。卡号输入用 `--cardno-stdin` 或 TTY 隐藏提示，`--cardno` argv 已被拒绝；完整卡号显示需要 `--show-sensitive` + TTY + 确认。
- **第三方账单导入写链路仅在 CLI 提供（v0.8.0；v0.9.0 补全）**：`qianji advanced import-file`（拿七牛凭证 → HTTPS multipart 上传 → submitfile → 确认落账）与 `qianji advanced import-delete-pack`。上传文件名固定为 `import.csv`，原始文件名只提交给 `/import/submitfile`，不拼进 multipart。MCP 不暴露这组工具。CSV 支持官方 13 列表头（时间,分类,二级分类,类型,金额,账户1,账户2,备注,账单标记,手续费,优惠券,标签,账单图片）与旧 7 列简化表头，工具自动识别并在返回里标注格式；官方模板可用 `qianji advanced import-template --out tpl.csv` 获取，stdout 需要 `--raw`。导入平台 `--pt`/`pt` 可传平台码或平台名（平台表由服务端下发，共 16 家，具体以 `qianji advanced import-platforms` 返回为准）。确认时会显示文件/资产/平台，并明确提示 `import-file` 会先上传到七牛/钱迹第三方存储；`--yes` 只是自动化授权，不是人工交互确认。逐列落账口径（2026-12-04 实测）：手续费落 `extra.transfee` 正值、优惠券落负值；账单标记 不计收支/不计预算/nc&nb → flag 1/2/3；标签列免费账号被服务端解析但落账丢弃（会员专属、不建标签）；账单图片列照常落账；导入不调整账户余额。本工具自有的 CSV 导入（`qianji import`）不受影响。
- **⚠ CLI 删导入包会连带删除该包全部已落账账单**：这是官方「已导入管理 → 删除」的语义（即撤销这次导入），不可恢复。删包前务必确认包 id；工具在 CLI 帮助、执行前警告与返回里均有标注。
- **重复文件导入会被服务端判重拒绝**：同一份文件已确认落账后，服务端按文件**内容**判重（换文件名、重新上传再提交也一样），回 ec=8888 +「此文件已经导入过，请勿重复导入」；工具已把该组合翻译为 `IMPORT_REPEAT_FILE` 并给出指引，不再误报成「登录失败」（2026-12-04 实测坐实；客户端协议常量 ERROR_REPEAT_FILE=8001 未在实测中出现）。
- **导入包内账单列表是已知限制**：`/import/packbills` 在官方 App 4.5.6 里是**零调用的死代码**（全仓交叉引用无调用方、签名停留在旧形态），生产服务端未注册该 action——工具的请求构造与 App 等价、并非调错。`qianji advanced import-pack-bills` 因此在客户端侧直接返回 UNSUPPORTED 已知限制错误，不再发请求；包内账单可用普通账单查询按账单顶层 `packid` 字段筛选查看（App 本身靠 submitfile 响应内嵌的 billList 展示包内账单）。
- **资产统计截止月与改资料已提供（v0.8.0）**：`qianji asset-statend`（仅隐藏资产可用）与 `qianji profile-update`（改名/头像）。
- **共享账本的加入/复制/退出/删除暂不提供**：端点已确证（`/book/addbycode`、`/book/copy`、`/book/quit`、`/book/delete`），但退出与删除不可逆、复制可能受会员限制，邀请码生成与按码查看、成员列表等仅保留为 CLI 高敏能力，不进入 MCP。`book-invite-code` 默认只显示掩码，完整邀请码需要 `--show-sensitive` + TTY + 确认；`book-info-by-code` 使用 `--code-stdin` 或 TTY 隐藏输入，不再接受 argv 邀请码。
- **账号类只剩改密码未提供**：登录记录、个人资料可查，改资料（`/user/update`）已提供；改密码走验证码流程（`/account/setpwd` 需短信/邮箱验证码），暂不提供。
- **v0.6.x 实测进度（2026-12-03 Phase 1，22/30 PASS）**：分类批量创建的 v 格式已确证为 JSON 对象数组 `[{"name": …}]`（v0.6.1 已修复字符串数组导致的 `Transaction aborted`）；子分类迁移/改层级、资产排序、资产详情、资产/分类删除前检查、只读目录（资产类型/银行/分类图标）与 D 组只读端点（登录记录、个人资料、导入平台/包、usercard 列表）均已在真实账号实测 PASS。标签排序因当时测试账号只有 1 个标签组且组内标签不足 2 个而未覆盖；后续 v0.8.1 已在测试账号补测两组双向排序通过。该条保留 v0.6.x 的环境限制记录，后续版本已补齐周期任务创建/管理以及存钱、分期相关写入的实测。
- **早期测试账号 0 账本的环境限制**：v0.6.x 时测试账号没有任何账本，而新建账本被会员门槛挡住，因此当时没有覆盖账本隐藏/显示、账本排序、共享账本成员列表、邀请码生成与按码查账本；后续已在有账本的会员测试账号补测通过。若未来服务端载荷格式变化，工具会以「未确认」报错而不会谎报成功。

## 协议笔记（踩过的坑）

- 签名与客户端画像按互操作所需的协议事实、公开资料和实际请求/响应观察独立实现；实现来源与 clean-room 边界见 [PROVENANCE.md](PROVENANCE.md)。
- **请求头大小写坑**：钱迹服务端按**全小写**头名读取 `vs` 等画像字段且大小写敏感。
  Python `urllib` 会把头名首字母大写（`vs` → `Vs`），服务端读不到版本号，
  一切已认证接口统一返回 `ec=8888`「当前版本太旧」。本项目因此用 `http.client`
  逐字发送小写头名。`ec=8888` 也复用为登录失败码，排查时先看 `em` 原文。
- 无账本的新账号 `/client/init` 不返回 `books` 字段，缺失即空列表。

## 写操作提示

- CLI 删除账单、资产、分类、批量删除和删除导入包均可能不可恢复；首次使用建议在测试账本验证，或先导出备份。
- 批量改账和批量删账只允许操作当前账号本人创建的账单；共享账本中其他成员创建的账单会被本地拒绝。
- 写/删除目标优先使用 ID。按名称解析时，如果命中多个账本、资产或分类，工具会拒绝执行并要求改用 ID。
- 写入后工具会回拉核验，但网络中断或上游异常仍可能导致结果不确定；遇到“未确认”不要盲目重试，先查询实际状态。
- CLI 危险命令默认要求交互确认；非交互环境请显式加 `--yes`。
- `qianji export --file` 生成的账单 CSV 默认权限为 0600；无 `--file` 时必须显式 `--raw`，且拒绝在 TTY 上直接输出。
- `qianji export --json` 输出结构化 JSON；`qianji advanced import-template --out` 写文件，stdout 必须 `--raw`。

## 使用边界与免责声明

- 本项目是非官方互操作性工具，与钱迹官方无关联，也未获其授权或背书。
- 本项目不实现会员/付费内容破解，也不保证绕过任何风控。客户端包含请求节流以减少误触发限流，但服务端仍可能识别非官方客户端或异常调用，并实施限流、功能限制、同步异常或封禁。会员能力最终由上游服务端判定。
- 本项目模拟客户端请求头与签名以实现互操作，可能违反[钱迹用户协议](https://docs.qianjiapp.com/user_agreement.html)，特别是其中关于反向工程、反向汇编/编译和未经授权第三方工具的限制。使用前请评估账号与法律风险，并备份数据、优先使用专用测试账号。
- 使用限制和风险提示是安全建议，不构成 MIT 之外的附加许可限制；请勿用于批量/后台同步等异常调用模式。
- 本分支的 MIT 许可只覆盖维护者有权授权的代码。`fangzhengjin/qianji-mcp` 的 MIT 声明与完整许可文本见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。MIT 不授予钱迹服务、账号、接口访问、商标、官方素材或第三方内容的任何权利。
- 请勿提交、分享或上传会话文件、密码摘要、账单数据或其他敏感信息。

## License

本分支原创代码采用 [MIT](LICENSE)。第三方声明、版权和完整 MIT 文本见
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)；来源边界与 clean-room 方法见
[PROVENANCE.md](PROVENANCE.md)。MIT 仅适用于维护者有权授权的代码。
