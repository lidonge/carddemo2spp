# CardDemo to S++ pilot

这是 AWS CardDemo 两个 batch jobs 的本地迁移试验。原始版本、许可、文件映射、行数与实测差分见 [REPORT.md](REPORT.md)。网站文案草稿见 [DEMO.md](DEMO.md)。

## Reproduce

需要 Linux x86-64、Python 3、Git、JDK 25、GnuCOBOL 的 Berkeley DB backend，以及支持 source transaction bounds 的 S++ Basic CLI。Ubuntu 22.04 上如无 `cobc`，setup 会把发行版的 GnuCOBOL 3.1.2 软件包解压到本项目的 NVMe scratch。Basic SDK 及依赖各自采用原许可，从单独安装的工具链读取。

```bash
export JAVA_HOME=/home/lidong/sppj/jdk/current
export CARDEMO_SDK_M2=/path/to/sdk-maven-cache
export BASIC_CLI_JAR=/path/to/spp-basic-cli.jar

tools/setup-oracle.sh
~/sppj/heavy.sh -- tools/build-spp.sh
mkdir -p .pilot-scratch/results
~/sppj/heavy.sh -- python3 tools/difftest.py CBACT01C .pilot-scratch/results/CBACT01C.json
~/sppj/heavy.sh -- python3 tools/difftest.py CBTRN02C .pilot-scratch/results/CBTRN02C.json
~/sppj/heavy.sh -- python3 tools/difftest.py CBACT04C .pilot-scratch/results/CBACT04C.json
python3 tools/inventory.py .pilot-scratch/upstream
```

`--case NAME` 可重放单个差分案例。job driver 为每例新建文件并使用固定的 COBOL clock。S++ 由 Basic CLI 生成 Java，runner 从生成的 APP 启动本地应用，并通过 scenario entry 执行。APP/PHY 注册 H2 quantum journal。Python 负责 JCL 式输入输出、legacy 文件顺序和定长记录格式；业务结果来自真实 oracle 或生成的 S++ 服务。批处理的合成 fixture 在 `tools/cases.py`。

可删除本项目的 `.pilot-scratch/` 以清理编译、上游 checkout 和测试临时文件。提交中的 evidence 供离线复核。项目不分发 GnuCOBOL、预编译的 AWS runtime bundles 或 S++ 工具链。
