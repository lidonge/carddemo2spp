# CardDemo to S++

这是 AWS CardDemo core batch 与 CICS 业务流程的本地迁移与逐字节差分项目。原始版本、许可、文件映射、行数与实测差分见 [REPORT.md](REPORT.md)。网站文案草稿见 [DEMO.md](DEMO.md)。

## Reproduce

需要 Linux x86-64、Python 3、Git、JDK 25、GnuCOBOL 的 Berkeley DB backend，以及支持 source transaction bounds 的 S++ Basic CLI。Ubuntu 22.04 上如无 `cobc`，setup 会把发行版的 GnuCOBOL 3.1.2 软件包解压到本项目的 NVMe scratch。Basic SDK 及依赖各自采用原许可，从单独安装的工具链读取。

```bash
export SPPJ=/path/to/sppj-toolchain-root   # holds jdk/, m2/ and the Basic build
export JAVA_HOME=$SPPJ/jdk/current
export CARDEMO_SDK_M2=/path/to/sdk-maven-cache
export BASIC_CLI_JAR=/path/to/spp-basic-cli.jar

tools/setup-oracle.sh
~/sppj/heavy.sh -- tools/build-spp.sh
mkdir -p .pilot-scratch/results
for program in CBTRN02C CBACT04C CBACT01C CBACT02C CBACT03C CBCUS01C CBTRN01C CBTRN03C CBSTM03A CBSTM03B CBEXPORT CBIMPORT COBIL00C COTRN02C COTRN00C COTRN01C COACTVWC COACTUPC COCRDLIC COCRDSLC COCRDUPC CORPT00C COACCT01 CODATE01 CSUTLDTC COBSWAIT PAUDBUNL DBUNLDGS PAUDBLOD CBPAUP0C COSGN00C COUSR00C COUSR01C COUSR02C COUSR03C COMEN01C COADM01C; do
    ~/sppj/heavy.sh -- python3 tools/difftest.py "$program" ".pilot-scratch/results/$program.json" || exit
done
python3 tools/inventory.py .pilot-scratch/upstream
```

`--case NAME` 可重放单个差分案例。job driver 为每例新建文件并使用固定的 COBOL clock。S++ 由 Basic CLI 生成 Java，runner 从生成的 APP 启动本地应用，并通过 scenario entry 执行。APP/PHY 注册 H2 quantum journal。Python 负责 JCL 式输入输出、legacy 文件顺序、定长记录格式和 APP locale 渲染；业务结果来自真实 oracle 或生成的 S++ 服务。批处理的合成 fixture 在 `tools/cases.py`。

可删除本项目的 `.pilot-scratch/` 以清理编译、上游 checkout 和测试临时文件。提交中的 evidence 供离线复核。项目不分发 GnuCOBOL、预编译的 AWS runtime bundles 或 S++ 工具链。
`.pilot-scratch/` 可包含 private cb2j 副本。发布、归档和演示分发时必须排除整个目录。

## Db2 oracle probe

安装 user-level Open COBOL ESQL 1.4.0 后，设置 `OCESQL_PREFIX` 指向安装目录，并把 PostgreSQL 14.24 的 `initdb`、`pg_ctl`、`psql` 加入 PATH。运行 `tools/probe-db2.sh`。脚本在 NVMe scratch 启动独立 PostgreSQL 实例，加载 pinned extension DDL，并通过 GnuCOBOL 执行从 COTRTLIC 提取的实际 SQL。探针覆盖游标、查询、修改和外键拒删，也运行原 COTRTLIC 正向翻页段，校验满页及不满页的 continuation。程序级差分另见 [Oracle 记录](evidence/cics-oracle.md#round-9-db2-oracle-probe)。

## Db2 program-level differential tests

Set the same PostgreSQL and OCESQL environment as the probe. Prepare the pinned
upstream with `tools/setup-oracle.sh` and the generated JVM candidate with
`tools/build-spp.sh`. Run the setup, build, and differential commands through
the maintainer's NVMe job runner.

```bash
~/sppj/heavy.sh -- tools/difftest-db2.sh COTRTLIC COTRTLIC-results.json
~/sppj/heavy.sh -- tools/difftest-db2.sh COTRTUPC COTRTUPC-results.json
~/sppj/heavy.sh -- tools/difftest-db2.sh COPAUS2C COPAUS2C-results.json
~/sppj/heavy.sh -- tools/difftest-db2.sh COBTUPDT COBTUPDT-results.json
```

Each run starts PostgreSQL on a private Unix socket, loads the pinned extension
DDL, and compares the original program with the generated S++ service.
`--case NAME` selects individual fixtures. These programs use the Basic CLI
build with APP range-query support, as documented in the [oracle evidence](evidence/cics-oracle.md).

## IMS authorization programs (COPAUA0C, COPAUS0C, COPAUS1C)

The oracle is the cb2j-converted Java with an in-repo runtime (H2 DL/I, MQ stub, CICS boundary) and the scratch source
patches listed in [evidence/auth-oracle.md](evidence/auth-oracle.md). The S++ decisions are in `spp/COPAUA0C.spp`,
`spp/COPAUS0C.spp` and `spp/COPAUS1C.spp`; `tools/auth_a0c.py`, `tools/auth_s0c.py` and `tools/auth_s1c.py` are the legacy
boundary scaffolding (message loop, map image, COMMAREA, IMS positioning, LINK area). Run, after `tools/build-spp.sh`:

```bash
~/sppj/heavy.sh -- tools/build-auth-oracle.sh COPAUS0C   # also COPAUA0C, COPAUS1C
cd tools && python3 auth_difftest.py COPAUS0C ../evidence/COPAUS0C-difftest.json
```

K2 drafting record and the `leadkit --difftest` gate (`tools/leadkit-gate.sh`): [evidence/auth-k2.md](evidence/auth-k2.md).
