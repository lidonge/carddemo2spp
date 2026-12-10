# AWS CardDemo → S++ pilot

## 迁移范围与来源

试点覆盖 AWS CardDemo 的 **CBTRN02C** 日终交易过账和 **CBACT04C** 分类余额计息。过账覆盖卡号及账户查找、额度和到期校验、账户余额及周期借贷累计、分类余额和 rejects。计息覆盖主利率及 DEFAULT fallback、逐笔截断、利息流水、账户组切换和 EOF。S++ 场景执行金融规则及 quantum transfers。Python job adapter 负责键查找、定长文件、批次循环、文件错误映射和显示格式。APP/PHY 配置本地 H2 quantum journal，运行时 source transactions 由 Basic CLI 生成的 Java 执行。

上游钉在 `59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e`。保留了 Apache-2.0 [LICENSE](LICENSE) 及 Amazon [NOTICE](NOTICE)。检查了仓库中的许可文件、README 和 pilot 源文件/依赖的 copybook。未发现 pilot COBOL、copybooks 或 JCL 另有许可声明。Micro Focus 与 UniKix 的预编译 sample bundles、厂商运行时及可选 IMS/Db2/MQ 环境未用于 pilot 或训练。Oracle fixture 为合成数据。 [AWS CardDemo 固定版本](https://github.com/aws-samples/aws-mainframe-modernization-carddemo/tree/59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e)

清单按 Git 跟踪文件、扩展名大小写无关、物理行统计。共 44 个 COBOL 源文件、30,175 行，其中 25 个含有效 `EXEC CICS`，12 个是 core batch，7 个是其他非 CICS 组件。另有 62 个 copybooks、10,651 行，55 个 JCL、3,388 行，21 个 BMS、5,756 行。IDCAMS 扫描记录了 15 个不同的显式 cluster 名和 3 个 AIX 名。 [逐文件及 dataset 清单](evidence/inventory.md)

## Oracle 与文件对照

GnuCOBOL 3.1.2.0（Ubuntu 包 `3.1.2-5`，`-std=ibm`，Berkeley DB）直接编译并执行两个固定版本 COBOL 源文件。编译器及依赖按用户权限解包。JCL 的 DD 映射为每例独立文件，`INTCALC` 的 10 字节 PARM 通过 COBOL driver 传入，`CEE3ABD` runtime shim 保留诊断并将 abend 映射为进程退出码 99。冻结时钟使交易时间戳也可逐字节比较。pilot 已跑通的两个程序均直接使用 GnuCOBOL oracle。

| 文件 | 记录及索引 | 对应 copybook |
| --- | --- | --- |
| ACCTFILE | 300 字节，账户号 11 字节主键 | CVACT01Y |
| XREFFILE | 50 字节，卡号 16 字节主键。计息另按偏移 25 的 11 字节账户号读取 | CVACT03Y |
| TCATBALF | 50 字节，账户号 + 类型 + 分类组成 17 字节主键 | CVTRA01Y |
| DISCGRP | 50 字节，组 + 类型 + 分类构成 16 字节主键 | CVTRA02Y |
| DALYTRAN | 350 字节日交易，保持输入文件顺序 | CVTRA06Y |
| TRANFILE / TRANSACT | 350 字节。过账输出按交易 ID 为主键，利息流水为顺序文件 | CVTRA05Y |
| DALYREJS | 430 字节，350 字节原交易 + 80 字节拒绝原因 | CBTRN02C FD |

扩展检查对全部 12 个 core batch 源执行 GnuCOBOL syntax-only。9 个通过，其中两个 pilot 还做了实际文件执行。CBEXPORT 和 CBIMPORT 在该工具链报 `EXPORT-SEQUENCE-NUM` 未定义，CBSTM03A 引入的 `CUSTREC.cpy` 报 PICTURE 和括号语法错误。这三项只记录语法检查结果。在线程序需 CICS runtime，batch 以外的工具和选件未建 oracle。本 pilot 的 XREF alternate key 复现 CBACT04C 文件声明的唯一性，JCL 声明 NONUNIQUE 的一对多账户未纳入计息验证。JCL `TRANFILE` 的下游 AIX 和 z/OS 作业系统的异常语义按试点边界留在外部。

## 差分与代码量

| Program | COBOL 行 | S++ 行 | Cases | Diffs |
| --- | ---: | ---: | ---: | ---: |
| CBTRN02C | 731 | 102 | 76 | 0 |
| CBACT04C | 652 | 103 | 76 | 0 |

独立作业共 **152 例，0 差异**。差分比较定长文件完整字节、退出码与已覆盖的 abend 类别。每个 case 的输出记录数和 SHA-256 随报告保存。 [CBTRN02C 差分](evidence/CBTRN02C-difftest.json) · [CBACT04C 差分](evidence/CBACT04C-difftest.json)

行数按文件物理行计，前侧为整个 COBOL 程序（含 FD、文件操作、诊断和注释），后侧为对应 S++ 文件（含角色、计算、quantum 和场景）。另外有 56 行共享 APP/PHY。Python indexed 文件维护、JCL driver、格式和测试代码属于运行适配，未计入 S++ 行数。这个比例仅描述列出的文件。

1. **源缺陷，保留行为。** CBACT04C 在读取 EOF 时改写循环标记，随后退出循环。最终账户组流水已写出，余额及周期累计未结转。只有遇到下一组才结转前一组，oracle 覆盖空文件、单组、两组和中途 abend。
2. **过账顺序，保留行为。** 同时超限和过期时取过期。重复交易 ID 的写失败发生在分类余额和账户更新之后，测试确认这两笔改动在 abend 时可见。保留该顺序；public demo 不声称批次回滚语义。
3. **金额兼容。** 额度比较使用有符号 11 位临时字段和有符号 cycle debit。利息按分类逐笔截到分，非零利率产生流水，即使金额截为零。覆盖正负金额、字段溢出及周期清零。

## Qwen 与交付记录

两个 unit 均从 `cobol-ast` → `trace-skeleton` → `leadkit spec` 建卡。系统 Qwen 使用 `qwen3-coder-spp-c:latest` 从业务 SPEC 和 S++ skeleton 起草。草稿中的校验顺序和部分分支被采用，金额定宽规则、零利息流水与组累计由 lead 校正并差分。两份训练样本标记 `lead-corrected`。 [工具链、APP 和测试绑定记录](evidence/toolchain.md)

历史差异中，重复交易诊断结论由 lead 改判为 harness limit。计息初次起跑中的 BDB status 21 是 fixture loader 模式问题。 [差分 triage 记录](evidence/triage.md)

遗留文本由 job adapter 保留，包括四种拒绝原因、利息 memo `Int. for a/c <account>`、来源字段 `System`、日期和序号格式。S++ 中使用语义 Enum 和整数金额。CBTRN02C 和 CBACT04C 的 start/end、计数、文件错误及调试信息属于原 oracle 的日志输出，逐字节衡量覆盖账户、分类余额、交易和拒绝记录，并另外比较退出情况。

[一页网站样稿](DEMO.md)供维护者审核。训练集与代码均为本地交付。

## Round 2 · core batch

| Program | COBOL 行 | S++ 行 | Cases | Diffs | Defects / 兼容行为 | Qwen |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| CBACT01C | 430 | 40 | 69 | 0 | 首次零借方之前保留 7 个零字节，之后非零借方沿用 2525.00 | 采用零值 guard 和数组赋值，lead 修正参与者名、状态保留和常量 |
| CBACT02C | 178 | 25（共用） | 67 | 0 | APP 诊断最初少一位前导零，已修正 | 采用状态分流和单次输出，lead 修正参与者、常量并合并终止分支 |
| CBACT03C | 178 | 25（共用） | 67 | 0 | 两次 DISPLAY 保留，覆盖同账户多张卡 | 采用双次输出和终止条件，lead 修正参与者和终止分支 |
| CBCUS01C | 178 | 25（共用） | 67 | 0 | 两次 DISPLAY 保留，覆盖字段填充 | 采用成功状态和终止条件，lead 合并到共用 scenario |
| CBTRN01C | 494 | 29 | 74 | 0 | EOF 仍执行一次查找，保留 | 采用 EOF 抑制输出及查找顺序，lead 修正参与者与控制流 |
| CBTRN03C | 649 | 90 | 77 | 0 | 首条范围外交易结束扫描，EOF 重计最后金额，最后账户无 subtotal | 采用金额宽度及 page/subtotal 概念，lead 重排控制流并修正收尾累计 |
| CBSTM03A | 924 | 56 | 80 | 0 | 首读 EOF abend，HTML footer 省略金额，保留两项行为 | 采用客户优先和总额累计，lead 修正 EOF、类型和总额保留 |
| CBSTM03B | 230 | 39 | 74 | 0 | 不支持的操作返回各文件最近一次状态，未知 DD 保留调用方响应 | 采用未知 DD 和状态保留分支，lead 补齐按 DD 限制读操作 |
| CBEXPORT | 582 | 53 | 74 | 0 | 五路输入独立扫描，保留没有关联记录的导出行 | 采用序号及计数，lead 修正枚举跳转和 S++ 语法 |
| CBIMPORT | 487 | 34 | 71 | 0 | 未知记录写 ERROUT 后继续，验证段仅输出消息 | 采用类型分派和计数，lead 修正错误序号来源和计数宽度 |

CBACT01C 的 64 个生成用例和 5 个边界用例覆盖 107 字节 OUTFILE、110 字节 ARRYFILE、12/39 字节 VBRCFILE payload、原生 GnuCOBOL 变长 framing、退出码和缺失输入文件 abend。COBDATFT shim 依据公开汇编的 type 2 → type 2 分支复制日期字符，涵盖非标准分隔符。Octet 比较采用 ASCII DISPLAY 与 GnuCOBOL 的 4 字节记录头。z/OS BDW/RDW、DISPLAY 诊断和未注入的 I/O 故障仍待验证。 [差分明细](evidence/CBACT01C-difftest.json) · [公开 assembler](https://github.com/aws-samples/aws-mainframe-modernization-carddemo/blob/59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e/app/asm/COBDATFT.asm)

CBACT01C 先完成 SPEC，再用生产 tag `qwen3-coder-spp-c:latest` 起草。APP review 产生 0 个 holes，默认草稿缺少 testing transaction resource；共用 pilot APP 的 resource 通过 Basic CLI 和生成服务验证。编译后、手写作业级边界用例前运行 `leadkit tests CBACT01C`，工具报告缺少 native binding，未生成 `.spptest`。 [规则卡](specs/CBACT01C.json)

CBACT02C 逐字节比较完整 listing，包括 start/end、150 字节记录的尾部填充、主键顺序和缺失输入 abend。APP 文本来自 `app/locale/en.json`，由 pilot 风格的文件适配器渲染。APP review 有 0 个 holes，部署沿用已验证的 testing transaction resource。Native suite 工具报告缺少 binding。 [差分明细](evidence/CBACT02C-difftest.json) · [规则卡](specs/CBACT02C.json)

CBACT03C 比较完整 xref listing，包括同一账户的不同卡号、50 字节行的填充及每条记录连续输出两次。APP review 有 0 个 holes，native suite 工具报告缺少 binding。 [差分明细](evidence/CBACT03C-difftest.json) · [规则卡](specs/CBACT03C.json)

CBCUS01C 比较完整 500 字节记录及日志。三个 indexed listing 共用 25 行 S++，APP 配置分别指定 1、2、2 次输出。合并后 CBACT02C、CBACT03C 各 67 例重跑，报告和各自基线逐字节相同。CBCUS01C 的 APP review 有 0 个 holes，native suite 工具报告缺少 binding。 [差分明细](evidence/CBCUS01C-difftest.json) · [规则卡](specs/CBCUS01C.json)

CBTRN01C 比较 350 字节交易打印行、查找输出、六种 DD open 失败及退出码。EOF 迭代使用上次交易缓冲区或初始空白卡号做一次查找，但省略原始记录的打印。GnuCOBOL 隐式 CLOSE 警告保留在原始 job.log，差分投影比较业务 transcript 及 oracle abend shim。APP review 有 0 个 holes，native suite 工具报告缺少 binding。 [差分明细](evidence/CBTRN01C-difftest.json) · [规则卡](specs/CBTRN01C.json)

CBTRN03C 比较 133 字节 TRANREPT 所有输出记录、退出码及三种查找 abend。77 例覆盖分页、日期边界、同一账户不同卡的 subtotal、signed DISPLAY 溢出、零值抑制和最后一笔重复累计。APP locale 与文件适配器渲染标题、栏位和金额编辑。诊断日志和未注入的物理 I/O 故障留待验证。APP review 有 0 个 holes，native suite 工具报告缺少 binding。 [差分明细](evidence/CBTRN03C-difftest.json) · [规则卡](specs/CBTRN03C.json)

CBSTM03A 逐字节比较 80 字节文本和 100 字节 HTML 对账单，并比较退出码及 abend 类别。覆盖空交易文件、缺失 DD、账户及客户缺失、同账户多卡、有符号金额溢出和 51 × 10 表容量。APP locale 和文件适配器渲染文本及 HTML。APP review 有 0 个 holes，`leadkit tests` 缺少该程序的 native descriptor 与 binding。 [差分明细](evidence/CBSTM03A-difftest.json) · [规则卡](specs/CBSTM03A.json)

CBSTM03B 用独立的 COBOL driver 执行原版 subroutine。74 例比较每次调用返回的 2 字节状态和 1000 字节 record area，覆盖四个 DD 的 open/close、两类读取、EOF、键不存在、重复调用及未知操作。CBSTM03A 已接入这份 S++ dispatch，重跑 80 例的结果文件与先前完全相同。另重跑先前八项 batch，结果均为 0 diffs。APP review 有 0 个 holes，两项 statement 的 native suite 均缺少 typed binding。 [差分明细](evidence/CBSTM03B-difftest.json) · [规则卡](specs/CBSTM03B.json)

CBEXPORT 比较五类输入产生的 500 字节 EXPFILE 和完整应用 transcript。74 例覆盖空输入、孤立关联、二进制序号跨过 255、有符号金额极限、packed decimal 和缺失 DD。APP locale 渲染时间、计数和诊断，并按 CVEXPORT 处理字节布局。APP review 有 0 个 holes，native suite 工具报告缺少 typed binding。 [差分明细](evidence/CBEXPORT-difftest.json) · [规则卡](specs/CBEXPORT.json)

CBIMPORT 比较五个定长业务输出、132 字节 ERROUT 和完整应用 transcript。71 例覆盖同一业务键重复、跨字节的索引顺序、未知类型、错误序号保留低七位、有符号金额和缺失输入。GnuCOBOL FD 输出的 filler 保留零字节。原程序的验证段只打印消息，未知类型仍写入错误文件。APP review 有 0 个 holes，native suite 工具报告缺少 typed binding。 [差分明细](evidence/CBIMPORT-difftest.json) · [规则卡](specs/CBIMPORT.json)

### GnuCOBOL oracle 兼容

- **CBSTM03A** 用 `-std=ibm -ftab-width=4` 编译。默认 tab 展开会把 `CUSTREC.cpy` 的 PICTURE 子句推到 fixed-format 第 72 列之外。该选项只用于这份 oracle 的编译。Oracle patch 省略仅用于诊断的 z/OS PSA/TCB/TIOT 访问。实际运行加载原版 CBSTM03B。CEE3ABD shim 同时支持有参数和无参数调用。 [Statement patch](oracle/patches/CBSTM03A.patch)
- **CBEXPORT / CBIMPORT** 的 indexed SELECT 需要在关联 FD 记录中声明主键。Oracle 补丁在字节偏移 27 处暴露原有的 4 字节 `PIC 9(9) COMP` 序号，两侧保留 27 和 469 字节，记录仍为 500 字节。编译脚本仅对 scratch 副本打补丁。 [Export patch](oracle/patches/CBEXPORT.patch) · [Import patch](oracle/patches/CBIMPORT.patch)

三个可执行文件已由 GnuCOBOL 3.1.2 生成。三个程序均已通过作业级差分。

## CICS oracle 路线

在线程序逐项先试 **cb2j（cobol2java）**。已转换的 22 个流程在所用版本遇到下表问题，已提交的差分采用 GnuCOBOL 3.1.2 fallback，三个 Db2 流程另用 OCESQL 和 PostgreSQL。验收比较业务响应、COMMAREA 投影及适用的记录或 DB rows。 [CICS 技术证据](evidence/cics-oracle.md)

| Program | 当时的 cb2j 阻塞 |
| --- | --- |
| COACCT01 | 缺少 6 个 IBM MQ COPY，预处理在 CMQGMOV 停止 |
| COACTUPC | Missing DATA source declaration、未解析 CALL 和交易入口拆分失败 |
| COACTVWC | 两处 INPUT-PENDING 生成冲突的 DATA 88 声明 |
| COADM01C | SEND MAP 的 COADM1AO 缺唯一 DATA 标识 |
| COBIL00C | SEND MAP 的 COBIL0AO 无法解析，绕过终端后 FORMATTIME 拒绝 DATESEP |
| COCRDLIC | CCRDLIAO 标识缺失，绕过后 CRDSEL2A 接收类型不一致 |
| COCRDSLC | CCRDSLAO 标识缺失，绕过后 INFOMSGC 接收类型不一致 |
| COCRDUPC | EIBAID 未解析、RESP/RESP2 生成非法 Java 字段、VSAM 仓储映射为空 |
| CODATE01 | 缺少同一组 IBM MQ COPY，预处理在 CMQGMOV 停止 |
| COMEN01C | SEND MAP 的 COMEN1AO 缺唯一 DATA 标识 |
| COPAUA0C | 拒绝 EXEC DLI（293:16），SPEC-only |
| COPAUS0C | 拒绝 EXEC DLI（461:16），SPEC-only |
| COPAUS1C | 拒绝 EXEC DLI（439:16），SPEC-only |
| COPAUS2C | 较早版本拒绝 CURRENT DATE，710e8390 进入生成阶段后缺 +9(06) SQLCODE 显示格式 |
| CORPT00C | CORPT0AO 标识缺失，绕过后 ERRMSGC 接收类型不一致 |
| COSGN00C | COSGN0AO 标识缺失，绕过后无法解析 USERIDL OF COSGN00 |
| COTRN00C | COPY 日期初值、STARTBR 注释、未解析 EIBAID，以及 abbreviated conditions 生成 boolean/String 类型错误 |
| COTRN01C | COPY 日期初值。绕过后 EIB 长度固定为 0、AID 为空、TRANSACT 仓储名及映射错误 |
| COTRN02C | COTRN2AO 标识缺失，绕过后 Java 缺 NUMVAL／NUMVAL-C、VSAM record copy 不匹配，CSUTLDTC 缺 DATA 声明 |
| COTRTLIC | Db2 priming query 的 FETCH FIRST 解析失败，删去限制后 REDEFINES 子项超出底层存储 |
| COTRTUPC | 较早版本独立编译 CSUTLDWY 时缺 DATA 声明，710e8390 报 CARDDEMO-COMMAREA 的 group byte 类型不一致 |
| COUSR00C | COUSR0AO 标识缺失，绕过后无法解析 COMMAREA 下 NEXT-PAGE-NO 的 COPY 88 owner |
| COUSR01C | COUSR1AO 标识缺失，绕过后无法解析 FNAMEL OF COUSR01 |
| COUSR02C | COUSR2AO 标识缺失，绕过后无法解析 USRIDINL OF COUSR02 |
| COUSR03C | COUSR3AO 标识缺失，绕过后无法解析 USRIDINL OF COUSR03 |

cb2j Round 3 在 `fix/cics-vsam@710e8390` 完成 **COCRDUPC** 和 **COACTUPC** 的转换及 Java 编译，两项 H2 COMMAREA 读探针均返回 RESP=0、RESP2=0。COCRDUPC 从 CARDDAT 读到 CARD HOLDER，COACTUPC 沿 CXACAIX → ACCTDAT → CUSTDAT 读到 ALICE 和 GROUP00001。该轮验证范围为读路径，更新和 COMMAREA 返回字节仍待验收。本轮沿用已提交的 difftest。 [Round 3 读探针](evidence/cics-oracle.md#cb2j-round-3-card-and-account-read-probes)

S++ scenario 或 atomic service 承载校验、查找、更新和资金流转。APP 用普通 request 和 response 字段，BMS、屏幕导航及 SEND/RECEIVE MAP 属于原运行环境。

| Program | COBOL 行 | S++ 行 | Cases | Diffs | Defects | Qwen |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| COBIL00C | 572 | 77 | 80 | 0 | 重复交易写失败后仍扣余额，缺 XREF 仍写交易 | 采用确认、账户和余额 guard，lead 修正金额宽度、序号及 quantum transfer |
| COTRN02C | 783 | 206 | 112 | 0 | 交易 ID 回绕到 0，保留重复写入时的草稿和上一条流水的 filler | 采用字段检查顺序及写入结果分流，lead 修正确认、序号、查找顺序和语法 |
| COACCT01 | 620 | 43 | 79 | 0 | 原始 display key 按固定宽度比较，部分非数字键进入查找并返回缺失 | 采用请求 guard，lead 补齐查询绑定、缺失和读取失败 |
| COACTUPC | 4236 | 353 | 142 | 0 | 客户锁失败返回完成状态及错误消息，成功写入把 group 存入原 ZIP 字段 | 草稿混入 Java、码表和状态转移有误，lead 重写 |
| COACTVWC | 941 | 62 | 82 | 0 | Account master miss 后仍查 customer，后者 I/O 错误可覆盖前者 | 采用输入 guard，lead 补齐两级主档结果、响应投影与错误优先级 |
| COADM01C | 288 | 19 | 80 | 0 | 只验证 1 至 6，依赖 sign-on 路由，无二次用户类型检查。 | 采用范围检查，lead 修正空格解析和 S++ 语法 |
| COCRDLIC | 1459 | 173 | 93 | 0 | 续页键取满页后的下一条物理记录，零页码倒查减一后变成 1 | 采用有序行与位置标记的表示，lead 重写筛选、游标与错误处理 |
| COCRDSLC | 887 | 89（含共享卡主档新增 3 行） | 87 | 0 | 只按卡号读取，保留请求账号与卡所属账号不一致时返回详情的行为 | 采用直接与预选请求的分流，lead 重写校验、结果和 APP 查询绑定 |
| COCRDUPC | 1560 | 223 | 108 | 0 | 确认写入清空 CVV 和 filler，以请求账号替换原账号，响应仍显示原到期日 | 采用确认前置条件和锁后复核思路，lead 重写校验、COMMAREA、role patch 与 APP 写入 |
| CODATE01 | 524 | 18 | 70 | 0 | 忽略请求体，日期和时间来自同一次采样 | 采用 clock 整体投影，lead 修正参与者和场景调用 |
| CSUTLDTC | 157 | 56 | 94 | 0 | 日期文本与掩码经 CEEDAYS 校验后返回 80 字符状态行；日历规则（闰年、月日范围、1582-10-15 之前）在 S++，严重度即 RETURN-CODE | 解析与定宽状态行在 boundary，lead 补回严重度与消息码 |
| COMEN01C | 308 | 26 | 92 | 0 | 原程序无效选项后仍用该值索引目录，GnuCOBOL 的 U 用户选 99 会 SIGSEGV。 | 采用范围与安装状态判断，lead 修正优先级和 S++ 语法 |
| COPAUA0C | 1026 | 128 | 93 | 0 | 回复缓冲长度不复位，多条消息累积并截断到 200 字符；同账号第二条消息写明细键重复，以固定时钟触发 I004 严重错误 | decideAuthorization 草稿漏账户基准拒绝，lead 重写；updateAuthorizationSummary 4 个样本被符号门拒绝，lead 写；deriveAuthorizationKey 草稿改 4 行 |
| COPAUS0C | 1032 | 122 | 102 | 0 | PF7 回退后又被翻页逻辑加一，页号不会低于第 2 页；首次载入列表的同一次 ENTER 里输入的选择被忽略 | validateAccountEntry 原样采用；resolveSelection 只看第 1 行，lead 重写；planPageMove 两个分支漏赋页号，lead 改 8 行 |
| COPAUS1C | 604 | 94 | 86 | 0 | 摘要 GU 失败后流程继续，再报一次明细读错误（GP） | decideFraudAction、resolveFraudOutcome 原样采用；lookupDeclineReason 两条描述与原表不符，lead 改 6 行 |
| COPAUS2C | 244 | 128 | 30 | 0 | 重复键只变更 fraud action 和日期，撤销用 R 持久化。 | 采用状态和请求概念，重写时间、角色、事务及绑定 |
| CORPT00C | 649 | 175 | 109 | 0 | 反向日期区间仍提交。写入失败保留已接受的前缀。 | 采用类型优先级、月末规则及写入结果，lead 修正确认范围、日期编辑和场景调用 |
| COSGN00C | 260 | 79 | 79 | 0 | 大写仅作用于输入，只有精确类型 A 选择管理入口 | 采用凭据缺失优先级和阶段拆分，lead 修正查询绑定、错误分类和角色分流 |
| COTRN00C | 699 | 108 | 91 | 0 | 无效搜索仍重置页码，倒查短页保留上页页码及首键 | 采用页上限、lookahead 与状态概念，lead 修正校验、计数、边界和游标 |
| COTRN01C | 330 | 57 | 76 | 0 | 按文本精确查找，保留字母键与金额和描述字段的 legacy 输出宽度 | 采用 guard 顺序，lead 改用编译器支持的 APP repository 和结果投影 |
| COTRTLIC | 2098 | 382 | 45 | 0 | 第八条为下一页起点。确认期间改选或改过滤条件转回复核。 | 采用参与者拆分，重写 S++ 分页、确认和持久化 |
| COTRTUPC | 1702 | 256 | 33 | 0 | 写入保留 50 字节 host 尾空格，提交的键可以和原查询键不同。 | 草稿混入 Java 和样例数据，S++ 重写 |
| COUSR00C | 695 | 121 | 88 | 0 | 下一页定位失败后仍读一次，后续读取诊断覆盖起点诊断 | 草稿误判键宽且缺少业务分支，lead 重写 |
| COUSR01C | 299 | 65 | 82 | 0 | 保留提交大小写和任意非空用户类型，成功文案的 ID 截于首个空格 | 采用校验顺序和结果思路，lead 修正事务、查询和写入失败分类 |
| COUSR02C | 414 | 116 | 85 | 0 | 保存缺失键时，REWRITE 诊断覆盖 READ 的 NOTFND。相同资料跳过写入。 | 草稿只声明了 profile contract，lead 实现规则与持久化 |
| COUSR03C | 359 | 75 | 78 | 0 | 缺失键删除时，DELETE 的一般错误覆盖先前 NOTFND。成功清空资料。 | 采用操作分流与三字段 lookup，lead 修正诊断、锁和事务写入 |

### 在线试点 · cb2j oracle（COACTUPC / COCRDUPC）

维护者 12-04 规则要求用 cb2j 将 VSAM 转为 DB 表作为 oracle。转换器使用私有副本（`827d71fe1` 打包版，并用 `ed5f1b190` 复核），未接触维护者的转换器目录。只对 oracle 副本做三项源准备：展开 COPY、把屏幕 SEND MAP 改为 CONTINUE、将 `LENGTH OF ABEND-DATA` 写成 134。

- COACTUPC 仍在 `Missing DATA source declaration` 处中止，未生成 Java。
- COCRDUPC 生成了 Java，但存在以下问题：
  - 服务入口调用 `1100-RECEIVE-MAP`，不调用 `0000-MAIN`。
  - EIBCALEN 取 map 长度，EIBAID 为 null。
  - 共 23 个编译错误。
  - VSAM Repository 的 `toRow`/`toRecord` 为空，表名为 Java 表达式。转换器自带样例 CUSTCRUDP 也是同样结果。

要让它运行，需要手写各文件的 repository 并修补生成代码，DB 效果将不再来自 cb2j。按试点要求停在第一步，SPEC、S++、差分和训练样本均未产出。 [逐项证据与复现](evidence/cics-oracle.md)

## Handoff

Round 2 已完成其余 10 个 core batch 程序，共 720 例、0 diffs。两项 pilot 累计 152 例、0 diffs。最终重跑 12 个 batch 程序，872 例结果文件均与已提交证据逐字节一致。每个通过差分的 round 2 程序有一份 `lead-corrected` JSONL 训练样本，位于 `~/sppj/lora-data/carddemo-pairs/`。APP review 均未产生 holes，采用共用的已验证 testing transaction resource。Native suite 工具均报告缺少 typed binding，覆盖以可复现的作业级 fixtures 为准。本地分支尚未合入 master，harvest 留待合入后执行。

COBIL00C 和 COTRN02C 已完成 indexed fallback 差分。COTRN02C 的候选实现用生成的 S++ 服务执行规则，迁移 scaffolding 的交易样本存储和 legacy codecs 位于 `tools/transaction_add.py`（104 行）。响应消息及编号格式放在 APP locale。原版 CSUTLDTC 调用 CEEDAYS 兼容模块。APP review 产生 0 个 holes，沿用已编译及执行验证的 shared testing transaction resource。 `leadkit tests` 缺少该程序的 descriptor，未生成 native suite。 [COTRN02C SPEC](specs/COTRN02C.json) · [差分明细](evidence/COTRN02C-difftest.json)

COTRN00C 的 91 例比较业务列表字段、分页 COMMAREA 和完整只读交易索引。cb2j 的两条 abbreviated COBOL conditions 生成了 Java boolean/String 类型错误。迁移 codec 和 browse fixture 接口共 73 行，单独计为 scaffolding。APP review 有 0 个 holes，部署沿用编译并执行验证的 shared testing transaction resource。`leadkit tests` 和初轮 `leadkit triage` 均缺少该程序的 descriptor。 [COTRN00C SPEC](specs/COTRN00C.json) · [差分明细](evidence/COTRN00C-difftest.json) · [Triage](evidence/triage.md)

COTRN01C 的 76 例比较交易详情、消息、COMMAREA 和查询后的全部交易行。S++ 通过 APP 生成的 repository 查询 H2 交易表。测试装载和读取快照的 Java 代码有 61 行，legacy 编解码有 39 行，均单列为 scaffolding。APP review 有 2 个 holes（主键和查询），均拒绝无变更提案。Basic CLI 拒绝自动生成的 repository 语法，最终采用已验证的 APP 参数绑定和 100 字符描述列。 `leadkit tests` 缺少该程序的 descriptor。 [COTRN01C SPEC](specs/COTRN01C.json) · [差分明细](evidence/COTRN01C-difftest.json) · [APP repository](spp/transaction-journal.app)

COACTVWC 的 82 例比较账户和客户明细、消息、COMMAREA，以及 3 个只读数据集的完整行。GnuCOBOL fallback 保留原程序的 lookup 和金额编辑。金额格式、SSN 标点、定长消息和字段宽度由 APP locale 与 78 行迁移 codec 处理。APP review 有 0 个 holes，部署采用编译并执行验证的 shared testing resource。 `leadkit tests` 缺少该程序的 descriptor。 [COACTVWC SPEC](specs/COACTVWC.json) · [差分明细](evidence/COACTVWC-difftest.json) · [Oracle 限制](evidence/cics-oracle.md)

COACTUPC 的 142 例比较业务 response、COMMAREA 及完整账户、客户和 XREF 行。确认保存由 APP 生成的 H2 服务在一个 transaction 内锁定并复核两行，再写入两条记录。第二次写入的测试故障由 H2 约束触发，第一行随事务回滚。旧系统的固定宽度、诊断、group 在 ZIP 槽中的历史布局和定长 filler 在迁移边界重现。Scaffolding 单列为 Python codec 294 行、Java DB fixture 97 行、GnuCOBOL boundary generator 179 行。生产 Qwen 生成的草稿混入 Java，且误用州和区号码表，未采用其代码。APP skeleton 的绑定审查过程见 oracle 记录。`leadkit tests` 和 `leadkit triage` 报缺少程序 descriptor，手写差分补足覆盖。初轮 3 例均为候选侧必填诊断差异，已逐例修正。COTRN02C、COTRN01C 和 COACTVWC 回归共 270 例，结果文件与已提交版本逐字节一致。 [COACTUPC SPEC](specs/COACTUPC.json) · [差分明细](evidence/COACTUPC-difftest.json) · [Oracle 限制](evidence/cics-oracle.md)

COCRDLIC 的 93 例比较卡列表的账号、卡号及状态，完整的 150 字节卡主档记录，以及 COMMAREA 的用户、客户、筛选值、首尾游标、页码和续页标记。迁移适配器提供有序卡记录并渲染 APP locale，S++ 决定筛选结果、页码、续页方向和诊断。Python codec 65 行，GnuCOBOL oracle boundary 160 行，单列为 scaffolding。APP review 产生 0 个 holes，沿用已通过 Basic CLI 的 testing resource。`leadkit tests` 和 `leadkit triage` 缺少程序 descriptor，差分覆盖用手写边界与固定种子的 fixtures。 [COCRDLIC SPEC](specs/COCRDLIC.json) · [差分明细](evidence/COCRDLIC-difftest.json) · [Oracle 限制](evidence/cics-oracle.md)

COCRDSLC 的 87 例比较持卡人、到期月份与年份、卡状态、业务诊断、COMMAREA 用户和客户以及请求账号与卡号。S++ 使用 APP 生成的 H2 卡主档 repository，按精确卡号读取。差分对照 H2 查询后的卡主档业务字段，迁移 codec 从原 fixture 补回未进入业务表的 CVV 和 filler。Scaffolding 单列为 Python codec 36 行、Java fixture 49 行和 GnuCOBOL boundary 87 行。APP review 拒绝两个无改动提案，最终主键和查询绑定由 Basic CLI 生成并执行验证。`leadkit tests` 缺少程序 descriptor。COCRDLIC、COTRN01C、COACTUPC 的 311 例回归报告与已提交证据逐字节一致。 [COCRDSLC SPEC](specs/COCRDSLC.json) · [差分明细](evidence/COCRDSLC-difftest.json) · [APP repository](spp/card-master.app)

COCRDUPC 的 108 例比较响应、COMMAREA 的身份、主键、阶段及 before-image / draft 字段，以及每条 150 字节卡记录的 after-image。S++ 在一次 transaction 内读取并锁定卡主档，比较 before-image，再由锁定行扮演 patch Role 并写入。legacy 验证字段和 filler 的空格写入得到保留。同一 H2 主档连续确认两次后，卡片详情查询返回第二次更新的姓名。共享卡主档新增三个属性。Scaffolding 单列为 Python codec 112 行、GnuCOBOL boundary 143 行和共用 Java fixture 60 行。cb2j 的 G1–G10 继续阻止 DB oracle，本轮复现了 28 条未解析的 `EIBAID` 和 4 条 javac 语法错误。APP review 拒绝了无变更的查询提案，最终 bindings 由 Basic CLI 和 H2 验证。`leadkit tests` 和 `leadkit triage` 缺少 COCRDUPC descriptor。COCRDLIC、COCRDSLC 和 COACTUPC 的 322 例回归报告与已提交证据逐字节一致。 [规则卡](specs/COCRDUPC.json) · [差分明细](evidence/COCRDUPC-difftest.json) · [Oracle 限制](evidence/cics-oracle.md)

CORPT00C 比较 JOBS 队列的全部 80 字节记录、响应诊断与字段重置标记，以及 COMMAREA 的用户、用户类型、客户、账户和卡号。成功提交写入 17 条记录，含 `/*EOF`。月报选项优先，反向日期区间仍提交，部分写入失败保留已接受的记录。APP locale 渲染 JCL 和响应文案，77 行请求／格式适配与 101 行 oracle boundary 单独计为 scaffolding。APP 草稿没有持久化 holes，两项场景沿用已验证的 shared testing application。`leadkit tests` 缺少 native descriptor，未生成 `.spptest`。 [CORPT00C SPEC](specs/CORPT00C.json) · [差分明细](evidence/CORPT00C-difftest.json) · [Oracle 记录](evidence/cics-oracle.md#corpt00c-report-submission)

COACCT01 比较完整的 1000 字节 MQ reply 或 error payload，以及全部账户行。请求为四字节功能码和十一字节账户键。S++ 使用 APP 生成的主键 repository 查询账户，APP locale 渲染标签及有符号 DISPLAY 字段。53 行请求／格式适配和 91 行 oracle boundary 单列为 scaffolding。APP review 拒绝 1 个 query hole，最终绑定通过 Basic CLI 和 H2 差分。工具缺少 native descriptor，未生成 `.spptest`。 [COACCT01 SPEC](specs/COACCT01.json) · [差分明细](evidence/COACCT01-difftest.json) · [Oracle 记录](evidence/cics-oracle.md#coacct01-account-inquiry)

CODATE01 用单次时钟采样生成 1000 字节 MQ reply。70 例覆盖午夜、年末、闰日和小时的前导零。APP locale 保留日期时间格式和标签，16 行格式适配、44 行 oracle boundary 单列为 scaffolding。APP review 没有 holes，沿用 shared testing application。工具缺少 native descriptor，未生成 `.spptest`。 [CODATE01 SPEC](specs/CODATE01.json) · [差分明细](evidence/CODATE01-difftest.json) · [Oracle 记录](evidence/cics-oracle.md#codate01-system-clock-inquiry)

CSUTLDTC 以原程序加本项目 CEEDAYS 兼容模块为 oracle，94 例覆盖闰年与世纪年、4/6/9/11 月 31 日、月日为零、1582-10-14/15、年零与错月并存、非数字、分隔符错误、掩码不支持与紧凑掩码带尾字符。原程序把变长组整体移入 WS-DATE，状态行的日期字段以二进制长度 x000A 开头，APP 渲染按此还原。calendar 规则以外的校验顺序沿用 CEEDAYS 兼容模块，未对照真实 IBM LE（见 Oracle 记录）。 [CSUTLDTC SPEC](specs/CSUTLDTC.json) · [差分明细](evidence/CSUTLDTC-difftest.json)

累计完成 12 项 core batch 与 12 项 CICS，共 2,001 例、0 diffs。通过差分的程序逐项提交，训练样本保存在 `~/sppj/lora-data/carddemo-pairs/`。本地分支等待维护者审阅，harvest 留待合入 master 后执行。


COSGN00C 完成 79 例、0 diffs，比较业务响应、COMMAREA 业务字段和全部 80 字节 USRSEC after-images。APP 负责固定宽度和大写输入转换、响应文案和生成的 H2 主键查询。35 行 codec、49 行 Java fixture 与 74 行 GnuCOBOL boundary 单列为迁移 scaffolding。APP review 拒绝 1 个无改动的 query 提案。最终主键绑定经 Basic CLI 与 H2 验证。`leadkit tests` 缺少 COSGN00C native descriptor，未生成 `.spptest`。 [规则卡](specs/COSGN00C.json) · [差分明细](evidence/COSGN00C-difftest.json) · [Oracle 记录](evidence/cics-oracle.md#cosgn00c-sign-on)

COTRN01C、COACCT01 和 COCRDSLC 的 242 例回归报告与已提交证据逐字节一致。


COUSR00C 完成 88 例、0 diffs。测试覆盖双向分页、首尾键、页号回绕、维护操作分流和诊断优先级，比较公开用户字段、COMMAREA 与全量安全索引的 after-images。72 行 codec 提供按键定位的 fixture slice，140 行 GnuCOBOL boundary 单列为迁移 scaffolding。H2 用共享 fixture 校验 after-images。原生 APP range query 尚未覆盖。APP review 有 0 个 holes，沿用通过 Basic CLI 的 shared testing application。`leadkit tests` 和 `leadkit triage` 缺少 native descriptor。 [规则卡](specs/COUSR00C.json) · [差分明细](evidence/COUSR00C-difftest.json) · [Oracle 记录](evidence/cics-oracle.md#cousr00c-user-directory)

COUSR01C 完成 82 例、0 diffs，比较创建结果、字段清空标记、业务 COMMAREA 和全量 USRSEC after-images。S++ 在事务中调用 APP 生成的 H2 INSERT，失败后按主键区分重复键和一般写入失败。30 行 codec 与 79 行 GnuCOBOL boundary 单列为迁移 scaffolding。APP review 拒绝 1 个无改动的查询提案，最终绑定通过 Basic CLI 和 H2。工具缺少 native descriptor，未生成 `.spptest`。COSGN00C 与 COUSR00C 的 167 例回归报告逐字节复现。 [规则卡](specs/COUSR01C.json) · [差分明细](evidence/COUSR01C-difftest.json) · [Oracle 记录](evidence/cics-oracle.md#cousr01c-create-user)

COUSR02C 完成 85 例、0 diffs，比较业务响应、COMMAREA 与完整 USRSEC after-images。S++ 在一次事务内按键锁定后比较并 patch 四个字段，保留主键和 filler。APP 渲染诊断和成功消息。32 行 codec、初始 96 行 GnuCOBOL boundary（现与 COUSR03C 共用） 及 5 行 H2 故障 fixture 单列为迁移 scaffolding。APP review 拒绝 1 个无改动的提案，最终锁定和写入绑定通过 Basic CLI 和 H2。工具缺少 native descriptor，未生成 `.spptest`。 [规则卡](specs/COUSR02C.json) · [差分明细](evidence/COUSR02C-difftest.json) · [Oracle 记录](evidence/cics-oracle.md#cousr02c-user-profile-lookup-and-update)

COUSR03C 完成 78 例、0 diffs，比较响应、业务 COMMAREA 和完整 USRSEC after-images。S++ 锁定同一主键后通过 APP 删除；H2 外键约束模拟删除失败。37 行 codec、109 行共用 indexed maintenance boundary 与新增 H2 fault fixture 单列为迁移 scaffolding。APP review 拒绝 1 个无改动提案，最终 binding 通过 Basic CLI 和 H2。工具缺少 native descriptor，未生成 `.spptest`。COUSR02C、COUSR01C、COUSR00C 与 COSGN00C 的 334 例回归报告逐字节复现。 [规则卡](specs/COUSR03C.json) · [差分明细](evidence/COUSR03C-difftest.json) · [Oracle 记录](evidence/cics-oracle.md#cousr03c-user-profile-lookup-and-deletion)

COMEN01C 完成 92 例、0 diffs，比较 80 字节诊断与 121 字节业务 COMMAREA。11 个 pinned 菜单项均为 U，无占位。选项 11 检查 pending authorization 服务是否安装。原 COBOL 在给出无效选项诊断后仍按该值查目录。本地 GnuCOBOL 对 U 用户输入 99 触发 SIGSEGV，差分 oracle 的 scratch 程序先保护无效索引，S++ 返回无效选项。20 行迁移 codec 与共用 CICS boundary 单列为 scaffolding。APP review 有 0 个 holes，工具缺少 native descriptor。 [规则卡](specs/COMEN01C.json) · [差分明细](evidence/COMEN01C-difftest.json) · [Oracle 记录](evidence/cics-oracle.md#comen01c-standard-menu-business-rules)

COADM01C 完成 80 例、0 diffs，比较诊断和业务 COMMAREA。六个选项均已定义，原程序只验证选项范围。管理员入口权限来自 COSGN00C。25 行共用菜单 codec 和 60 行 GnuCOBOL CICS boundary 单列为迁移 scaffolding。APP review 有 0 个 holes，工具缺少 native descriptor。COMEN01C 的 92 例回归报告与已提交证据逐字节一致。 [规则卡](specs/COADM01C.json) · [差分明细](evidence/COADM01C-difftest.json) · [Oracle 记录](evidence/cics-oracle.md#coadm01c-administration-menu-business-rules)

累计完成 12 项 core batch 与 19 项在线流程，共 2,585 例、0 diffs。全量重跑的 31 份报告与各自已提交的 evidence 逐字节一致。四项新转换的 lead-corrected 训练对已保存到 `~/sppj/lora-data/carddemo-pairs/`。合入 master 后再运行 harvest。

COPAUA0C、COPAUS0C、COPAUS1C 已按要求只交 SPEC。新版 cb2j 仍拒绝三项的 EXEC DLI，业务验证等待 IMS runtime。

Round 11 完成三项 IMS 程序的 oracle 与 S++ 差分：COPAUA0C 93 例、COPAUS0C 102 例、COPAUS1C 86 例，共 281 例，0 diffs，分支 `feat/auth-online`。oracle 为 cb2j 转换的 Java 加仓内 runtime（H2 上的 DL/I、MQ stub、CICS 边界），共 17 项生成码补丁（D1 至 D17，D15 STRING 无 POINTER 已按 COBOL 语义修补，D12 经 COBOL 行核对保留补丁），每项记录 COBOL 行号、语言规则和 cb2j 偏差，补丁 diff 提交审查，cobol2java runtime 未改。比较屏幕每个字段的数据、属性和颜色字节、COMMAREA、XCTL、数据库 after-image 以及 fraud LINK 区的 200 字节明细映像。S++ 共 344 行（128、122、94，含 9 个 calculate 和 7 个单行 scenario）；消息循环、屏幕映像、COMMAREA、IMS 定位和 LINK 区为 362、569、291 行 Python scaffolding。`.spptest` 11 个文件、342 例，全部通过。K2 草稿 9 个 calculate：3 个原样采用，3 个改 18 行，2 个重写，1 个升级由 lead 写；加 `--difftest` 全量网格重跑后 7 个得到 0 差异候选，planPageMove 与 updateAuthorizationSummary 没有；候选均不比 lead 版更短更可读，全部保留 lead 版，leadkit outcome 已记录（3 原样、1 改、3 重写、2 升级）。 [oracle 与补丁](evidence/auth-oracle.md) · [K2 记录](evidence/auth-k2.md) · [A0C](evidence/COPAUA0C-difftest.json) · [S0C](evidence/COPAUS0C-difftest.json) · [S1C](evidence/COPAUS1C-difftest.json) [授权决策](specs/COPAUA0C.json) · [授权列表](specs/COPAUS0C.json) · [授权详情及 fraud](specs/COPAUS1C.json)

Round 9 交接时下一项为 **COTRTLIC**。GnuCOBOL 3.1.2、OCESQL 1.4.0 和 PostgreSQL 14.24 在用户目录下跑通实际 SQL probe，覆盖正反游标、COUNT、UPDATE、外键拒删及 after-image。原 COTRTLIC 正向浏览段已通过满页和不满页两个原始段 probe。全程序 oracle 仍需接入选项校验、反向翻页、确认、写入和业务响应，处理 SQLCODE 映射及事务。COTRTUPC 与 COPAUS2C 的 SPEC 已完成。三项 Db2 均待全程序差分。 [Db2 probe](evidence/cics-oracle.md#round-9-db2-oracle-probe) · [COTRTLIC](specs/COTRTLIC.json) · [COTRTUPC](specs/COTRTUPC.json) · [COPAUS2C](specs/COPAUS2C.json)

`tools/indexed.py` 在接手时已有一行新增的 `user-security` schema 别名。用户安全 oracle 使用已有的 `security` schema，该行保留在工作树中。

COTRTLIC 完成 45 例、178 次调用、0 diffs。比较 PostgreSQL 原程序和 S++ 生成服务的业务响应、COMMAREA 与交易类型和分类两张表的 after-images。APP 生成查询、锁和写入。迁移侧将定长字段和 SQL LIKE 模式转成词法及匹配事实。APP review 拒绝 6 个无变更的提案，最终绑定经 Basic CLI、javac 和 H2 验证。`leadkit tests` 缺少 native descriptor。`leadkit triage` 对本仓库的多步报告返回空分类，逐步核对后修正了 SQLCODE、分页和诊断。 [差分](evidence/COTRTLIC-difftest.json) · [Oracle](evidence/cics-oracle.md#cotrtlic-transaction-type-browse-and-selected-row-maintenance)

COTRTUPC 完成 33 例、115 次调用、0 diffs。覆盖查找、更新、缺失后新增、撤销、删除、外键拒删和大小写无变化。以 56 行 COBOL boundary、59 行 OCESQL 转换脚本和 87 行 Python 业务接口适配作为迁移 scaffolding。APP review 有 0 个 holes，最终绑定经 Basic CLI、javac 和 H2 验证。`leadkit tests` 缺少 native descriptor。COTRTLIC 的 45 例回归报告逐字节复现。 [差分](evidence/COTRTUPC-difftest.json) · [Oracle](evidence/cics-oracle.md#cotrtupc-transaction-type-maintenance)

COPAUS2C 完成 30 例、61 次调用、0 diffs。比较完整的 272 字节 LINK COMMAREA、业务诊断与 AUTHFRDS 全部 26 列。S++ 还原授权时间，APP 生成复合键查询和写入，重复路径只修改状态与报告日。数据库日期和 CICS 报告日期分别对照。55 行 COBOL boundary、50 行转换脚本、106 行 Python codec 和 75 行 H2 fixture 单列为迁移 scaffolding。APP review 拒绝 1 个无变更提案，最终绑定经 Basic CLI、javac 和 H2 验证。`leadkit tests` 缺少 native descriptor。 [差分](evidence/COPAUS2C-difftest.json) · [Oracle](evidence/cics-oracle.md#copaus2c-authorization-fraud-persistence)

Round 10 新增 108 例、354 次程序调用，0 diffs。累计完成 12 个 core batch 和 22 个在线流程，共 2,693 例、0 diffs。三个 IMS 程序的交付范围为已验证的 SPEC，停在本轮验收点，等待独立收尾任务。训练样本在本地 `~/sppj/lora-data/carddemo-pairs/`，harvest 待合入 master。 [新版 cb2j 失败记录](evidence/cics-oracle.md#round-10-db2-converter-attempts) · [Triage](evidence/triage.md#round-10-db2-program-level-difftest)

最终复跑的三份 Db2 报告与提交证据逐字节一致。COTRN01C、COUSR01C、COUSR02C 和 CBTRN02C 的 319 例回归也逐字节复现。原始 Db2 SQL probe 再次通过，含原 COTRTLIC 满页和短页探针。

## Round 11 · Basic functional suites

34 个程序的 2,693 个归档 difftest case 均在 S++ 侧重放并核对指纹。115 份 `.spptest` 共运行 3,481 个 Basic functional test，全部通过，0 失败，0 跳过。按原始 case ID 统计，2,652 例导出所有可测场景步骤，13 例只导出部分步骤，28 例无 native projection。后两类逐例记录了原因。 [逐程序结果及表达范围](evidence/spptest.md)

## Round 11 · Qwen Round K

34 个已转换程序共导出 43 个段落或业务区段的 SPEC → S++ pairs，保存在本地 training 数据目录。每项提供公开源码范围、最终 S++ 片段、通过的 difftest／Basic 用例及 review 标签。43 项均沿用整程序 pair 的 `lead-corrected` 标签，SPEC 全部通过 Leadkit render。三个 IMS 程序仍为 SPEC-only。 [映射、覆盖与导出记录](evidence/paragraph-pairs.md)

早期在线试点（COACTUPC、COCRDUPC 在 cb2j 第一轮停在转换阶段）的原始记录并入 [evidence/cics-oracle.md](evidence/cics-oracle.md) 末节；上表和 Round 3 说明为其后续进展。

## Round 12 · 其余工具与批处理程序

清单中的 44 个 COBOL 源文件在本轮前已有 38 个完成差分（12 个 core batch、25 个 CICS 和 CSUTLDTC）。本轮补齐其余 6 个非 CICS 组件，按源文件行数从小到大处理。

| Program | COBOL 行 | S++ 行 | Cases | Diffs | Defects / 兼容行为 | Qwen |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| COBSWAIT | 41 | 14 | 87 | 0 | 无业务规则。SYSIN 文本经 alphanumeric→`9(8) COMP` MOVE 转成百分之一秒，非右对齐数字属实现定义行为 | 一行传递，未起草 |
| COBTUPDT | 237 | 81 | 84 | 0 | 每次 SQL 调用把 RETURN-CODE 复位为 0，失败只有在其后没有 A/U/D 记录时才体现在步骤返回码；错误消息不清空，短消息保留上一条的尾部（`No records found.ALID`） | K2 起草 settleTypeChange，difftest 门 3/3 通过，原样采用；其余为单行 calculate 与场景，由 lead 写 |
| PAUDBUNL | 317 | 14 | 77 | 0 | 账号不是合法 COMP-3 数字的 summary 连同其 detail 不卸载，无消息；detail 也计入 summary 读数计数器（从不输出） | 一行判断，未起草 |
| DBUNLDGS | 366 | 14（与 PAUDBUNL 共用） | 77 | 0 | 同 PAUDBUNL；GSAM detail 记录只有 200 字节 detail，不带 summary 键（OPFIL2-REC 组好却未使用），无法据此装回父段 | 共用 PAUDBUNL 场景，未起草 |
| PAUDBLOD | 369 | 30 | 78 | 0 | 3100 段第二个 IF 嵌在第一个 IF 内（无 END-IF）：summary 不在库中（GU 回 GE）时 detail 被静默丢弃，无消息、不 abend；II 重复段保留原样继续；summary 键不做数字检查 | K2 起草 settleSegmentLoad，difftest 门 3/3 通过，原样采用 |
| CBPAUP0C | 386 | 100 | 87 | 0 | 删除条件两次检查 approved 计数、从不检查 declined；调整后的计数器从不 REPL；summary DLET 前一个调用是结束 detail 循环的 GNP（GE），IMS 以 DJ 拒绝，作业经 9999-ABEND 以 RC 16 结束（36 例）；中途 CHKP 丢失库位置，GN 回到第一个 summary，作业不结束；年龄按 YYDDD 相减，跨年多算约 635 天 | K2 两轮 0/3（均自造 DisplayBase 取模常数，未过符号门），lead 写 expireDetail（replaced）；变异体（`>` 代 `>=`）被门拒绝，15 例差异 |

COBSWAIT 是作业等待工具，WAITSTEP JCL 以 `00003600` 调用。Oracle 为原程序加本项目的 MVSWAIT shim：公开汇编把调用方的 fullword 交给 STIMER BINTVL，shim 改为打印同一 fullword，差分比较这个间隔值和退出码。87 例覆盖右对齐、左对齐、空行、无输入、9 位截断、只读第一行、带注释的 JCL 行、符号、小数点、逗号、空格、tab 和非法字符。GnuCOBOL 3.1.2 对该 MOVE 做 de-edit：跳过前导空白和一个符号，忽略数字间的空格和逗号，舍去小数部分，遇到其他字符或第二个小数点则得 0。z/OS 对非数字数据的同一 MOVE 结果不同（例如左对齐的 `100` 按字节取数字），因此这部分只代表 oracle 运行时；生产 JCL 的右对齐 8 位值在两者间一致。S++ 只承载间隔这一事实，等待本身由 APP/PHY 的定时器执行；SYSIN 解码为 28 行迁移 scaffolding（`tools/cobswait.py`）。 [规则卡](specs/COBSWAIT.json) · [差分明细](evidence/COBSWAIT-difftest.json) · [MVSWAIT shim](oracle/MVSWAIT.cob)

COBTUPDT 是 Db2 批处理，按 53 字节输入记录增加、修改或删除交易类型。Oracle 为原程序经 OCESQL 1.4.0 预编译、GnuCOBOL 3.1.2 编译，连接独立的 PostgreSQL 14.24 实例并加载固定版本的 TRNTYPE/TRNTYCAT DDL。DSN RUN 下整个步骤是一个 unit of work，正常结束时提交，失败的语句单独回滚；PostgreSQL 在语句失败后会中止整个事务，所以 scratch 副本在每条成功语句后 COMMIT、失败语句后 ROLLBACK，最终状态与 Db2 相同（程序从不 abend 或回滚）。零行 UPDATE/DELETE 按 SQLERRD(3) 还原 Db2 的 +100，SQLSTATE 23505/23503 映射为 Db2 的 -803/-532。84 例比较完整作业日志（逐字节）、返回码以及两张表的 after-image，覆盖新增、重复新增、修改（含相同文本、缺失、有子分类）、删除（含缺失、受 RESTRICT 外键保护）、注释行、小写/空格/数字动作码、错误消息覆盖的各种顺序、增改删同一代码、删后重加、空表、50 字符满宽和空描述、带空格的代码，以及 56 个固定种子的随机批次。S++ 在一个事务内锁定代码行，重复、缺失和有子分类在写入前判定；H2 没有外键，子分类检查写在 S++ 中。作业日志、80 字节消息缓冲和动作码到 Enum 的映射为 33 行迁移 scaffolding（`tools/transaction_type_batch.py`），oracle 预编译 62 行、boundary 15 行。缺少 INPFILE 时原程序不会到达 AT END 而无限循环，未纳入用例。K2（`qwen3-coder-spp-k2:latest`）经 `leadkit draft --from-spec --difftest` 起草 settleTypeChange，3 个样本均以 84 例 0 差异通过门，原样采用；把复位改为 1 的变体被门以 34 例差异拒绝。COTRTUPC 与 COTRTLIC 回归报告与已提交 evidence 逐字节一致。 [规则卡](specs/COBTUPDT.json) · [差分明细](evidence/COBTUPDT-difftest.json) · [Boundary](oracle/COBTUPDT-boundary.cob) · [K2 卡片](specs/cards/settleTypeChange.json) · [K2 报告](evidence/k2/util/settleTypeChange.report.json)

PAUDBUNL 用 GN/GNP 把待授权 IMS 库（DBPAUTP0，root PAUTSUM0、child PAUTDTL1）卸载成两个顺序文件。四个 IMS 批处理程序共用一条 oracle 路线（决策 A-163）：cobol2java master 4c1c32fb 能转换并编译三个 CALL 'CBLTDLI' 程序（javac 0 错误），CBPAUP0C 仍在 223:17 拒绝 EXEC DLI（C14），而且 cb2j 运行还需要带 GSAM、CHKP 和 DLET 后重新定位的 DL/I runtime，`Dli.java` 都没有；因此用 GnuCOBOL 3.1.2 运行原程序，CALL 'CBLTDLI' 由本项目的 C shim 提供，`IMSBATCH` 代替 DFSRRC00 按 PSB 顺序传 PCB。Shim 标注为 "IMS semantics defined by documented-subset shim, not a real IMS"，是 `Dli.java` 同一子集的第二份实现：序列字段按字节比较（合法正数包装键即数字顺序，与 Dli.java 一致），GU/GN/GNP/ISRT（root、当前父段下的 child、GSAM）/DLET/REPL/CHKP，状态码空白、GE、GB、GP、II、DJ、DA；成功的 get 才持有段，同一 PCB 上任何其他调用释放持有（IBM EXEC DLI DLET：retrieval 与 DLET 之间不得有其他命令），DLET 后定位在被删段之后，CHKP 丢失库位置（IBM CHKP 说明）。数据库以 201 字节记录装入和导出 after-image。差分比较作业日志（逐字节）、返回码、两个输出文件（逐字节）和数据库 after-image。77 例覆盖空库、乱序 fixture、同日多笔 detail、非法数字位、F 符号、非法符号、负账号、零与最大账号、文本字段含二进制字节和 12 个 summary。S++ 只有导出判定（14 行，与 DBUNLDGS 共用）；段布局、包装十进制编解码、库映像和日志为 `tools/pending_auth_batch.py` 中的迁移 scaffolding（四个程序共用 115 行，卸载作业 18 行）。GnuCOBOL 与 z/OS 的差异：有符号 binary/packed 字段的 DISPLAY 带前导符号并按存储位数输出（`S9(8) COMP` 为 `+0000000003`，z/OS 为 8 位尾部 overpunch）；F 符号的包装键 MOVE 时按字节复制，Enterprise COBOL 视 NUMPROC 可能改成 C；NUMERIC 类测试接受 C、D、F 符号（NUMPROC(PFD) 只接受 C、D）。 [规则卡](specs/PAUDBUNL.json) · [差分明细](evidence/PAUDBUNL-difftest.json) · [DL/I shim](oracle/CBLTDLI.c) · [区域驱动](oracle/IMSBATCH.cob) · [IMS oracle 记录](evidence/cics-oracle.md#round-12-ims-batch-dli-shim)

DBUNLDGS 与 PAUDBUNL 逻辑相同，但经 PSB DLIGSAMP 的两个 GSAM PCB 用 ISRT 写出。Shim 按 PCB 的 DBD 名（PASFLDBD/PADFLDBD）把记录追加到 DD PASFILOP/PADFILOP，长度取 DBD 的 RECORD（100/200）。源程序组好了带 summary 键的 OPFIL2-REC，却把 PENDING-AUTH-DETAILS 插入 detail GSAM，因此 detail 文件不带父键，保留该行为。77 例沿用 PAUDBUNL 的网格，0 diffs；S++ 共用 planSummaryUnload，scaffolding 只多一个输出通道选择。 [规则卡](specs/DBUNLDGS.json) · [差分明细](evidence/DBUNLDGS-difftest.json)

PAUDBLOD 把卸载文件装回库：先 ISRT 全部 summary，再对每条 detail 用限定 SSA `PAUTSUM0(ACCNTID EQ 键)` GU 父段后 ISRT。3100 段第二个 IF 没有 END-IF，嵌在 `IF PAUT-PCB-STATUS = SPACES` 之内，所以 GU 回 GE 时 detail 被静默丢弃，既无消息也不 abend，予以保留；II（已存在）只记日志继续；summary 键不做数字检查，detail 的父键不是合法数字则跳过。JCL 以 BMP 运行 PSBPAUTB（CMPAT=YES），oracle 用主入口传 I/O PCB 与 DB PCB；若经 `ENTRY 'DLITCBL' USING PAUTBPCB` 进入，BMP 会把 I/O PCB 当作库 PCB 传入，此处记为未决的源码疑点。78 例覆盖空文件、库中已有 summary/detail、文件内重复、父段缺失、非数字与 F 符号父键（GnuCOBOL 按字节复制到 SSA，F 符号键只匹配 F 符号 root）、多 summary 交错和往返布局。S++ 30 行，settleSegmentLoad 由 K2 起草，3/3 通过全量门，原样采用；文件读取、IMS 调用和日志为 31 行 scaffolding。 [规则卡](specs/PAUDBLOD.json) · [差分明细](evidence/PAUDBLOD-difftest.json) · [K2 报告](evidence/k2/util/settleSegmentLoad.report.json)

CBPAUP0C 是 EXEC DLI 的过期授权清理 BMP。Oracle 先用 `tools/dli_precompile.py` 把 GN/GNP/DLET 改成 CALL 'CBLTDLI'，CHKP 由 `tools/prepare_ims_purge.py` 改写（预编译器没有 CHKP 形式），生成的声明移入 WORKING-STORAGE，PAUTBPCB 掩码在入口指向 PCB(2)，即 PGM-PCB-MASK；ACCEPT FROM DATE/DAY 用 COB_CURRENT_DATE 冻结。按文档子集，summary 的 DLET 之前最后一个调用是让 detail 循环结束的 GNP（GE），不是读该 summary 的 GN，IMS 以 DJ 拒绝，作业显示 `AUTH SUMMARY DELETE FAILED :DJ` 并经 9999-ABEND 以 RC 16 正常返回，此前已删的 detail 保留删除。87 例中 36 例走这条路径。删除条件 `PA-APPROVED-AUTH-CNT <= 0 AND PA-APPROVED-AUTH-CNT <= 0` 从不看 declined 计数；调整后的计数器和金额从不 REPL，只影响删除判定。检查点频率与显示频率是 `X(5)` 文本，与 8 位数字计数器按文本比较（如 `00001` 要到第 1000 个 summary 才触发，`    1` 每次触发）；scaffolding 把文本换算成等价的数值阈值，节奏规则在 S++。中途 CHKP 丢失库位置，下一个 GN 回到第一个 summary，作业不会结束（探针：两个 summary、频率 `    1` 时 `CHKP SUCCESS` 计数无限增长），因此网格不含中途检查点。年龄是两个 YYDDD 数相减，跨年时多算约 635 天（`year_boundary_counts_yyddd`）；GnuCOBOL 的 `S9(4) COMP` 保留 10002，Enterprise COBOL TRUNC(STD) 会截成 0002，使 1 万天前的授权不过期（`ten_thousand_day_wrap` 记录的是 GnuCOBOL 结果）。S++ 100 行，含过期与计数调整、删除判定、检查点节奏和合计；PRM-INFO 解析、频率阈值换算、IMS 遍历和日志为 87 行 scaffolding。K2 起草 expireDetail 两轮均 0/3：每个样本都自造 DisplayBase/MaxInt 取模常数，未过符号门（第二轮卡片已写明不取模），由 lead 写，outcome 记为 replaced；用 `>` 代 `>=` 的变异体在门上 15 例差异被拒。 [规则卡](specs/CBPAUP0C.json) · [差分明细](evidence/CBPAUP0C-difftest.json) · [K2 报告](evidence/k2/util/expireDetail.report.json)

Round 12 新增 6 个程序、490 例，0 diffs。至此清单中 44 个 COBOL 源文件全部完成 S++ 转换与差分（12 个 core batch、25 个 CICS、7 个其他组件），累计 3,558 例、0 diffs（Round 10 前 34 个程序 2,693 例 + IMS 授权 3 个程序 281 例 + CSUTLDTC 94 例 + 本轮 490 例）。本轮新程序尚未导出 `.spptest`。
