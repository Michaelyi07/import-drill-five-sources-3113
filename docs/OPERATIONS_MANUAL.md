# 导入操作手册（会员空间平台 · 历史数据导入演练）

> 本手册随会员空间平台历史数据导入演练工单交付。所有数据均为虚构测试数据；不含任何客户名称。
> 适用环境：docker-compose（PostgreSQL 16 + Redis 7 + 后端 API，FastAPI/SQLAlchemy 2/Alembic）。

## 1. 导入前准备清单

| # | 事项 | 说明 |
|---|---|---|
| 1 | 源文件收集 | 按五类来源收集 CSV：`members.csv`（会员名册）、`contracts.csv`（合同台账）、`leases.csv`（租约台账）、`activities.csv`（活动记录）、`interactions.csv`（互动记录）。放入挂载目录（compose 内为 `/srv/data`，由 `IMPORT_DATA_DIR` 指定）。 |
| 2 | 列名核对 | 列名必须与本手册第 4 节速查表对应的字段名逐字一致（如 `member_no`、`amount_cents`），大小写敏感；多余列会被忽略，缺列按 `E_MISSING_REQUIRED` 处理。 |
| 3 | 编码 | 统一 UTF-8（允许 UTF-8 BOM）。Excel 导出请选「CSV UTF-8」，不要用 GBK/ANSI。 |
| 4 | 号码与编号列设为文本格式 | 在 Excel 中先选中手机号、编号列（`member_no`/`phone`/`contract_no`/`lease_no`/`activity_no`/`interaction_no`）→ 单元格格式改为「文本」，再粘贴数据；避免手机号被科学计数化（`1.38E+10`）、编号丢失前导零。金额列 `amount_cents` 同理必须保持纯整数字符（以「分」为单位），不得带千分位逗号或小数。 |
| 5 | 日期格式 | 统一 ISO 格式：日期 `YYYY-MM-DD`，时间 `YYYY-MM-DDTHH:MM:SS`。 |
| 6 | 环境与配置 | `DATABASE_URL`、`REDIS_URL`、`IMPORT_DATA_DIR`、`IMPORT_ROLLBACK_DAYS` 均从环境变量读取，不硬编码。 |
| 7 | 基线快照 | 导入前执行 `GET /api/v1/stats/table-counts` 记录各业务表未软删行数（回滚基线）。 |

## 2. 导入顺序与前置条件

固定顺序（逆序回滚依赖此顺序，禁止调整）：

```
会员名册 member_roster → 合同台账 contract_ledger → 租约台账 lease_ledger → 活动记录 activity_record → 互动记录 interaction_record
```

前置条件：

1. 前一类已正式提交（`POST /api/v1/imports/{category}/commit` 返回 `status=committed`）。乱序提交会被拒绝（`E_BATCH_ORDER`，HTTP 409）。
2. 引用完整性：合同台账引用的 `member_no`、租约台账引用的 `contract_no`、活动/互动记录引用的 `member_no` 必须在先导入的批次中已存在（未软删），否则该行按 `E_UNKNOWN_MEMBER_REF` / `E_UNKNOWN_CONTRACT_REF` 拒绝。
3. 每类先预演：`POST /api/v1/imports/{category}/rehearse`（零副作用 dry run），预演通过后才正式提交。

## 3. 每一步的检查点与对账通过标准

每个批次（预演与提交后）自动产生检查项，结果记录在批次详情（`GET /api/v1/imports/batches/{batch_id}`）：

| 检查项 | 类型 | 通过标准 |
|---|---|---|
| `CHK_ROW_ACCOUNTING` | 对账（非缺陷） | `total = applied + skipped`，即源文件每一行要么导入要么被明确拒绝，无行丢失 |
| `CHK_NATURAL_KEY_UNIQUE` | 对账（非缺陷） | 提交后该业务表未软删行的自然键无重复（SQL 侧分组计数，SQL 查询内不含 `deleted_at IS NOT NULL` 漏判） |
| `CHK_ISSUE_PROFILE` | 预埋缺陷相关 | 实际问题集合与 `answer_key.json` 预埋缺陷集合完全一致（不多、不少、不错位） |
| `CHK_DEF_R<行号>_<代码>` | 预埋缺陷相关 | 每个预埋缺陷按 `answer_key.json` 的预期呈现：`expected=fail`（该行被拒绝）或 `expected=warn`（该行带告警导入） |

**对账通过标准**：所有非缺陷检查项 `passed=true`；所有缺陷相关检查项 `passed=true` 且 `actual` 与 `answer_key.json` 的预期失败/告警一致。任何一项不满足即停止导入并排查。

另有一项可选的人工对账：导入完成后 `GET /api/v1/stats/table-counts` 的增量应等于各批次 `applied` 行数之和。

## 4. 问题代码速查表

> 全部问题代码、含义与处理办法。代码定义唯一来源：`backend/app/issues.py`（`tools/check_issue_codes.py` 校验本表与代码双向集合差为空）。`fail` = 该行不导入；`warn` = 该行导入但带告警。

| 代码 | 含义 | 处理办法 |
|---|---|---|
| E_MISSING_REQUIRED | 必填列为空 | 补齐源文件后重新预演；该行不导入 |
| E_DUP_NATURAL_KEY | 自然键（member_no/contract_no/lease_no/activity_no/interaction_no）在文件内重复 | 保留一行、去重源文件；重复行不导入 |
| E_INVALID_PHONE | 手机号不符合大陆手机号格式 1[3-9]xxxxxxxxx | 行带告警导入；事后在平台内更正号码 |
| E_AMOUNT_NOT_INTEGER_CENTS | 金额列不是整数「分」（统一约定：金额以分存整数） | 源文件改为整数分；该行不导入 |
| E_UNKNOWN_MEMBER_REF | 引用的 member_no 在未软删会员名册中不存在 | 先导入被引用会员或改正 member_no；该行不导入 |
| E_UNKNOWN_CONTRACT_REF | 引用的 contract_no 在未软删合同台账中不存在 | 先导入被引用合同或改正 contract_no；该行不导入 |
| E_DATE_RANGE_INVALID | 日期区间无效（结束早于开始） | 修正日期后重新预演；该行不导入 |
| W_FUTURE_DATE | 业务日期在未来（晚于导入日 1 天以上） | 行带告警导入；确认日期是否有意为之 |
| W_AMOUNT_NEGATIVE | 金额为负（如退款类调整） | 行带告警导入；确认符号是否有意为之 |
| E_BATCH_ORDER | 提交顺序违反固定顺序（名册→合同→租约→活动→互动） | 先提交前置类别；本次提交被拒绝（HTTP 409） |
| E_UNKNOWN_BATCH | 引用的批次 id 不存在 | 用 `GET /api/v1/imports/batches` 核对批次 id |
| E_NOT_COMMITTED | 对非 committed 状态批次发起回滚 | 只有 committed 批次可回滚 |
| ROLLBACK_EXPIRED | 批次超出回滚期限（IMPORT_ROLLBACK_DAYS，默认导入后 7 天） | 不再允许回滚，改用人工更正批次 |
| LATER_BATCH_EXISTS | 存在更晚提交且未回滚的批次（LIFO 保护），回滚被拒绝 | 先按逆序回滚更晚批次，再重试（HTTP 409，响应含 later_batch_ids） |

## 5. 回滚流程与期限

**流程**（LIFO，后进先出）：

1. 尝试回滚最早批次会被拒绝：`POST /api/v1/imports/batches/{batch_id}/rollback` 返回 `409 LATER_BATCH_EXISTS`（响应体含 `later_batch_ids` 与 `later_categories`）——这是预期保护行为，用于验证回滚链完整。
2. 按逆序逐批回滚：互动记录 → 活动记录 → 租约台账 → 合同台账 → 会员名册；每次回滚返回报告（`soft_deleted` 计数、`rolled_back_at`）。
3. 回滚实现为**软删除**（写 `deleted_at`，绝不物理删行）；回滚后执行 `GET /api/v1/stats/table-counts`，各业务表未软删行数必须等于导入前基线。
4. 全程记录日志；回滚后如需重导，先修源文件再按第 2 节顺序重跑。

**期限**：批次导入后 `IMPORT_ROLLBACK_DAYS`（环境变量，默认 7 天）内可回滚；超期返回 `409 ROLLBACK_EXPIRED`，此后只能走人工更正批次（新导入 + 软删旧行），禁止物理删除。

## 6. 客户确认单签收流程

1. 演练完成后，运营导出三份证据：端到端演练日志（含五类导入与对账结果）、回滚演练日志（含 LATER_BATCH_EXISTS 拒绝记录与基线恢复断言）、批次明细（批次 id、行数、问题清单）。
2. 填写《导入确认单》：演练日期 / 演练耗时 / 五类批次行数统计 / 命中的问题代码与处理结果 / 基线恢复确认 / 遗留事项。
3. 双方签字：实施方签字 → 客户数据负责人签字确认 → 确认单归档，作为正式切换（第 7 节）的前置条件。
4. 确认单未签收前不得进行正式切换；签字后 7 天内未切换的需重新演练一次（环境与数据可能已漂移）。

## 7. 正式切换前的旧台账冻结窗口安排

1. 冻结窗口：正式切换当天 00:00 起至切换验证完成，旧台账（Excel/纸质台账）进入**只读冻结**：任何人不得再增改旧记录，新增数据一律记录在「冻结期增量登记表」。
2. 冻结开始时备份旧台账终版快照（文件哈希留档）。
3. 切换验证按第 3 节对账标准执行；验证通过、确认单签收后解冻，冻结期增量按第 2 节顺序补导一次。
4. 若切换失败需回退：在回滚期限内按第 5 节逆序回滚本批导入，解冻旧台账继续使用，冻结期增量登记表并入下次演练。
