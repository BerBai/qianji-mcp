# qianji-mcp

钱迹（Qianji）CLI 与 MCP 服务器：纯 Python 3 标准库实现，零第三方依赖。
让支持 MCP 的客户端（Muse、Codex 等）查询你的钱迹账本、账单、分类、预算、做本地统计，并可记一笔普通账单。

> ⚠️ **非官方项目**，与钱迹官方无关。钱迹没有公开的云端 API，本项目基于公开研究资料
> 调用其私有云端接口（客户端画像仿安卓 App，设备名 MCP），接口随时可能变更。**仅供个人学习与自用查询**，
> 请勿用于批量/后台同步等异常调用模式，账号风险自负。

## 特性

- **查询 + 常用写操作**：记账（含外币与批量导入）、改账、删账、退款、报销/取消报销、转账、信用卡还款、资产增删改、分类增删改（含子分类）、标签全套。每次写入后自动回拉核验，核验通过才算成功。
- **零依赖**：只用 Python 3 标准库，系统自带 `python3` 即可运行，不需要 venv / pip install。
- **金额无损**：ID 与金额全程按字符串 + Decimal 处理，不用 float。
- **诚实报错**：上游返回未知结构时直接报错，绝不把异常说成「没有数据」；写入结果不明确时报「未确认」，绝不谎报成功。

## 工具一览

| 工具 | 作用 |
|---|---|
| `qianji_status` | 登录态、主币种、账本列表 |
| `qianji_books` | 账本列表（可含隐藏账本） |
| `qianji_bills` | 按账本 + 日期范围查账单 |
| `qianji_categories` | 分类层级 |
| `qianji_budget` | 月/年预算、已用、剩余 |
| `qianji_stats` | 本地统计：收支汇总、分类汇总、月度趋势（退款在发生期抵扣原分类；转账/信用卡还款/报销单列） |
| `qianji_add_bill` | **记一笔普通账单**（支出/收入/待报销；支持外币：currency 给原币币种、自动折算并记录原币；写入后回拉核验） |
| `qianji_add_bills` | **批量记账**（数组一次提交，逐笔核验） |
| `qianji_currencies` | 币种表与本位币（baseprice 折算价） |
| `qianji_update_bill` | **修改一笔账单**（金额/分类/类型/备注/日期） |
| `qianji_delete_bill` | **删除一笔账单**（不可恢复） |
| `qianji_assets` | 资产账户列表（余额与分组） |
| `qianji_create_asset` | **新建资产账户**（名称 + 初始余额；写入后回拉核验） |
| `qianji_update_asset` | **修改资产账户**（名称/余额/图标/颜色/备注） |
| `qianji_create_category` | **新建分类**（支出/收入，可指定账本；parent 给父分类时建子分类） |
| `qianji_update_category` | **修改分类**（名称/图标） |
| `qianji_delete_category` | **删除分类** |
| `qianji_transfer` | **资产间转账**（可带手续费/优惠；余额变动核验） |
| `qianji_repayment` | **信用卡还款**（资产间划转） |
| `qianji_delete_asset` | **删除资产** |
| `qianji_tags` | 标签组与标签列表 |
| `qianji_create_tag_group` / `qianji_update_tag_group` / `qianji_delete_tag_group` | **标签组增删改** |
| `qianji_create_tag` / `qianji_update_tag` / `qianji_delete_tag` / `qianji_archive_tag` | **标签增删改与归档** |
| `qianji_batch_modify_bills` | **批量改账**（统一改分类/备注/日期/账本，逐笔核验） |
| `qianji_batch_delete_bills` | **批量删账** |
| `qianji_set_asset_hidden` | **隐藏/显示资产** |
| `qianji_saving_plans` / `qianji_repeat_tasks` / `qianji_installments` | 存钱计划 / 周期记账 / 分期计划列表（只读） |
| `qianji_debts` | 借入/借出记录 |
| `qianji_create_refund` | **对一笔支出退款**（可部分退） |
| `qianji_reimburse_bill` | **报销一笔待报销账单** |
| `qianji_cancel_reimbursement` | **取消报销关系** |
| `qianji_upgrade_reimbursement` | 一次性账号迁移：启用新版报销（账号级，慎用） |

## 安装

推荐用 [pipx](https://pipx.pypa.io/) 或 [uv](https://docs.astral.sh/uv/) 安装为独立命令：

```bash
pipx install git+https://github.com/BerBai/qianji-mcp.git
# 或
uv tool install git+https://github.com/BerBai/qianji-mcp.git
```

装好后得到两个命令：`qianji`（CLI）和 `qianji-mcp`（MCP 服务器）。
也可以克隆仓库后在仓库目录 `pip install .`。

## 快速开始

### 1. 登录（只做一次）

```bash
qianji login
```

- 邮箱普通输入，密码无回显输入；密码只在本机即时 MD5 后发送，**明文不落盘、不进日志**。
- 会话存 `~/.config/qianji-mcp/session.json`（0600，只含 uid / utoken / devid），
  设备 ID 存同目录 `device.json`（0600）；可用环境变量 `QIANJI_CONFIG_DIR` 改目录。
- 旧版脚本模式放在 `~/qianji-mcp/` 的会话文件会被自动读取（回退兼容）。
- 这两个文件是敏感文件，**不要提交、不要分享**。`qianji logout` 可删除本机会话。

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
```

会话过期时重跑 `qianji login` 再重启客户端会话即可。

## 命令行（CLI）

终端里直接查（与 MCP 工具同一口径）：

```bash
qianji status                                   # 登录态与账本
qianji books                                    # 账本列表
qianji bills --month 2026-11                    # 某月账单
qianji stats --month 2026-11                    # 某月收支统计
qianji stats --from 2026-01-01 --to 2026-03-31  # 区间统计
qianji budget --month 2026-11                   # 预算与剩余
qianji categories                               # 分类层级
qianji add --money 12.50 --category 餐饮        # 记一笔支出（写入后自动核验）
qianji add --money 8000 --category 工资 --income --book 日常收支
qianji add --money 99 --category 交通 --reimbursable   # 记一笔待报销支出
qianji edit --id <账单ID> --money 15.00         # 改账
qianji delete --id <账单ID>                     # 删账（不可恢复）
qianji refund --id <支出ID> --money 4.00        # 退款（可部分退）
qianji reimburse --id <待报销ID> --money 99     # 报销
qianji add --money 100 --currency USD --category 餐饮   # 外币账单：100 美元按汇率折本位币并记录原币
qianji add --money 100 --currency USD --base-money 668 --category 餐饮  # 以实际结算额为准
qianji currencies                               # 币种表与汇率
qianji import --file bills.csv                  # CSV 批量导入（见下）
qianji assets                                   # 资产账户与余额
qianji asset-add --name 现金钱包 --money 100    # 新建资产（写入后自动核验）
qianji asset-edit --id <资产ID> --money 250     # 改资产余额/名称等
qianji asset-delete --id <资产ID>               # 删资产
qianji asset-hide --id <资产ID>                 # 隐藏资产（asset-show 恢复）
qianji batch-modify --ids <ID1,ID2> --category 餐饮   # 批量改账
qianji batch-delete --ids <ID1,ID2>             # 批量删账
qianji savings                                  # 存钱计划（只读）
qianji repeats                                  # 周期记账任务（只读）
qianji installments                             # 分期计划（只读）
qianji transfer --from 现金钱包 --to 银行卡 --money 100   # 转账（--fee/--discount 可选）
qianji repay --from 银行卡 --to 信用卡 --money 500        # 信用卡还款
qianji category-add --name 宠物                 # 新建支出一级分类
qianji category-add --name 猫粮 --parent 宠物   # 新建子分类
qianji category-edit --id <分类ID> --name 宠物用品        # 改分类
qianji category-delete --id <分类ID>            # 删分类
qianji tags                                     # 标签组与标签
qianji tag-group-add --name 场景                # 新建标签组
qianji tag-add --name 出差 --group 场景 --color "#FF0000" # 新建标签
qianji debts                                    # 借入/借出
```

- 不带 `--book` = 全部账本合计；`--book 账本名或 bookid` 只看单个账本。
- 所有命令支持 `--json` 输出机器可读结果。

CSV 导入格式（首行表头，除 date/money/category 外均可留空）：

```csv
date,type,money,category,remark,currency,base_money,book
2026-12-01,支出,12.50,餐饮,午饭,,
2026-12-02,支出,100,餐饮,美元餐,USD,
2026-12-03,收入,8000,工资,,,
```

type 可填 支出/收入/待报销；currency 给出时 money 为原币金额；book 列可逐行指定账本。全部行校验通过才提交，任一行有误整体放弃并逐行报因。

## 测试

```bash
python3 -m unittest discover -s tests -v
```

51 个离线测试（假传输层/桩客户端，不连真实账号）：签名对照、登录（密码只发 MD5）、同步分页与大整数 ID 无损、退款抵扣统计、预算参数编码、未知结构报错、CLI 口径（全账本/单账本/月份范围）、写入全家桶（记账/改账/删账/退款/报销/转账/还款/批量改删/资产与分类与标签的增删改，含回拉核验口径）。

## 版本规范

严格遵循 [SemVer](https://semver.org/lang/zh-CN/)：MAJOR 为不兼容的 API 修改，MINOR 为向后兼容的新功能（递增时 PATCH 归零），PATCH 为向后兼容的问题修复。版本号写在 `pyproject.toml`，推送到 main 后 CI 仅当该版本未发布过时才发版（打 tag、构建、按 CHANGELOG 对应小节生成 Release 说明）；已发布过的版本不会重复发版。

## 已知限制

- **借贷（借入/借出）暂不能创建**：借贷资产经资产提交通道可建出普通资产，但不进借贷列表；借贷登记的通道尚未研究通，本工具只提供借贷的只读查询。
- **存钱计划/周期记账/分期暂不能创建**：三者的列表接口已通（可查看 App 内创建的计划），但创建载荷经多组实测仍被服务端以参数错误拒绝，尚未研究通。
- **账本与预算写入暂不能用**：创建/写入接口与载荷均已确证（`/book/submit`、`/budget/submitv2`），但两项功能都需要钱迹会员，尚未在会员账号上验证，本工具暂不提供（预算读取不受影响）。
- **报销需要一次性账号迁移**：未迁移的账号报销会报错，需先运行 `qianji upgrade-reimbursement`（账号级操作，工具不会自动执行）。

## 协议笔记（踩过的坑）

- 签名与画像依据公开参考实现（见致谢），并与官方 Android 4.5.6 客户端的原生签名库反汇编结果交叉核对，公式一致。
- **请求头大小写坑**：钱迹服务端按**全小写**头名读取 `vs` 等画像字段且大小写敏感。
  Python `urllib` 会把头名首字母大写（`vs` → `Vs`），服务端读不到版本号，
  一切已认证接口统一返回 `ec=8888`「当前版本太旧」。本项目因此用 `http.client`
  逐字发送小写头名。`ec=8888` 也复用为登录失败码，排查时先看 `em` 原文。
- 无账本的新账号 `/client/init` 不返回 `books` 字段，缺失即空列表。

## 致谢

协议研究参考了以下公开项目：

- [cloverstd/qianji-bridge](https://github.com/cloverstd/qianji-bridge) — 认证与签名文档、接口参考
- [fangzhengjin/qianji-mcp](https://github.com/fangzhengjin/qianji-mcp) — 经真实账号验证的客户端画像

## License

MIT
