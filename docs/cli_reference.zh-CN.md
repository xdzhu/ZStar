# ZStar 命令行参考

BEC、声子、IR、Raman 的统一取样及续算见 [Unified 谱学教程](unified_spectroscopy.zh-CN.md)。

ZStar 按科学对象组织公共命令。凡是需要实际计算的工作流，都尽量采用同一套生命
周期：

```text
pre -> job (optional) -> run -> stat -> post
```

- `pre` 生成输入，并写入 `.zstar/<family>.json` 工作流清单。
- `run` 串行执行已准备的阶段，自动跳过已完成阶段并支持断点续算。
- `job` 为整条串行链生成一个 shell、Slurm 或 Torque 驱动脚本。
- `stat` 汇总准备、运行、完成、失败和阻塞状态。
- `post` 校验并收集科学结果。

`prepare`、`status`、`collect`/`deal` 和 `script` 仍作为兼容别名可用；新文档与
自动化应使用上面的规范短动词。

## 公共命令树

| 功能族 | 规范动作 | 用途 |
| --- | --- | --- |
| `zstar bec` | `pre/job/run/stat/post` | 极化、APT/BEC 与 `BORN`；支持 ABACUS + PYATB、VASP、CP2K、QE。 |
| `zstar phonon` (`ph`) | `pre/job/run/stat/post/irrep/spectrum` | 位移、串行力计算、力常数、频率、Gamma 点不可约表示、有限波矢声子能带与 DOS。 |
| `zstar spectra` | `pre/job/run/stat/post` | ABACUS + PYATB、VASP、CP2K、QE 的 IR 与 Raman 工作流。 |
| `zstar piezo` | `pre/job/run/stat/post` | 三维 proper 压电 `e`、弹性 `C` 和应变系数 `d`；ABACUS + PYATB 或 VASP 原生路线。 |
| `zstar dielectric` (`diel`) | `static` (`zero`)、`freq`、`optics` | 晶格静态响应、频率相关振动响应与电子光学响应。 |
| `zstar backend list` | `--check`、`--json`、`--discover` | 列出已实现能力，并可检查本机程序或第三方插件。 |
| `zstar config` | `init/show/set/check` | 分层管理计算软件路径与运行配置。 |
| `zstar response` | `validate/import-bec/import-abacus/import-phonopy/intrinsic` | 计算器无关响应文档及低维本征响应。 |
| `zstar density` | `vasp-cube/qe-input/qe-sidecar/cp2k-block/sidecar` | 电荷密度导出适配器与来源 sidecar。 |
| `zstar stru` | `convert/wyckoff` | 结构转换与对称性检查。 |
| `zstar data` | `db/qnep` | 可追溯 BEC/High-K 数据库和 qNEP 训练数据。 |
| `zstar skill` | `install/path/preflight` | 安装或检查随包发布的 agent skill，并执行只读预检查。 |
| `zstar pot` | 选项驱动 | 轴向曲线、平面图、方向曲线、真空势差和镜面对称破缺。 |

旧的细粒度命令（`gen`、`workflow`、`deal`、`postph`、`ir`、`raman` 及各类
`*-bec`）继续作为兼容层和专家接口保留。后端公共入口只有
`zstar backend list`。

## 计算软件路径配置

在项目内初始化配置并一次性设置程序路径：

```bash
zstar config init
zstar config set executables.abacus /opt/abacus/bin/abacus
zstar config set executables.pyatb /opt/pyatb/bin/pyatb
zstar config set executables.vasp /opt/vasp/bin/vasp_std
zstar config set executables.cp2k /opt/cp2k/bin/cp2k.psmp
zstar config check
```

可配置键为 `abacus`、`pyatb`、`vasp`、`cp2k`、`qe_pw`、`qe_ph`、
`qe_dynmat` 和 `phonopy`。优先级从低到高依次为：内置默认值、用户配置、项目
配置、环境变量；单次命令行覆盖的优先级最高。项目配置位于
`.zstar/config.toml`；Linux 用户配置默认位于 `~/.config/zstar/config.toml`，
Windows 位于 `%APPDATA%/zstar/config.toml`。`ZSTAR_CONFIG` 可指定其他用户
配置文件。

环境变量使用 `ZSTAR_ABACUS_EXECUTABLE`、`ZSTAR_QE_PW_EXECUTABLE` 等名称。
配置文件保存计算软件可执行文件及 ABACUS 的全局资源目录；ZStar 会为 shell/Torque 添加
`mpirun -np N`，为 Slurm 添加 `srun --ntasks=N`。模块加载、conda 激活等环境
初始化写在选中的 header 中。

## 集群资源与运行环境

队列、资源、时限、账号及 module/source 命令放在一个 header 中。按
**Specified** `--header FILE`、**Current** 工作流根目录的 `header.sh`、
**Global** `~/.zstar/header.sh` 的顺序选择；不合并，不向上搜索。
没有 header 时生成可编辑的默认模板。软件路径及 MPI/OMP 留在配置中：

```bash
zstar config set execution.mpi 1
zstar config set execution.omp 40
zstar bec job --system slurm --header /path/to/header.sh
```

`zstar phonon job`、`zstar spectra job` 和 `zstar piezo job` 使用相同选择规则。header 内容嵌入脚本，
哈希和选中层级保存在 `.zstar/job_header.json`。MPI/OMP 须与申请的资源相符。
旧资源参数及 `--env-script` 继续兼容。完整示例与断点续算说明见
[header 教程](job_headers.zh-CN.md)。

## ABACUS 赝势与数值轨道

`zstar bec pre` 会在创建位移任务之前自动解析 ABACUS 的 `.upf` 和 `.orb`
文件。对于某个案例需要覆盖默认目录时，可以直接指定：

```bash
zstar bec pre --stru STRU \
  --pp /path/to/PSEUDO \
  --orb /path/to/ORBITAL
```

常用目录可以写入用户全局配置：

```bash
zstar config set abacus.pseudo_dir /data/PSEUDO --user
zstar config set abacus.orbital_dir /data/ORBITAL --user
```

ZStar 首先按照 `STRU` 中给出的精确文件名查找；精确文件名不存在时，只有在
某元素的前缀匹配结果唯一时才会自动采用，例如 `Si_*.upf` 或 `Si_*.orb`。
如果结果不唯一，命令会列出全部候选文件，并提示用户填写精确文件名或指定更
窄的目录，绝不会静默选择第一个文件。

原始 `STRU` 不会被修改。解析后的副本保存在 `.zstar/STRU.resolved`，实际选用
的文件及其 SHA256 校验值保存在 `.zstar/assets.json`，并会被复制到每个生成的
ABACUS 任务目录中。

## 代表性生命周期

以下示例均在已经放好计算器输入文件的工作目录中执行。ABACUS + PYATB 三维 BEC：

```bash
zstar bec pre --stru STRU
zstar bec run
zstar bec stat --root .
zstar bec post --root .
```

这里演示本地执行。Slurm 用户将 `run` 换成 `zstar bec job --system slurm`，
检查生成的 `run_zstar_born.slurm`，再执行 `sbatch run_zstar_born.slurm`。
计算完成后才执行 `post`；仅运行 `job` 不会执行计算。

运行时会实时输出程序日志，并标明当前位移、ABACUS/PYATB 阶段和检查结论。
`zstar bec stat --json` 可收集最后步骤和日志路径。Γ 点模式报告和介电结果缺失的
定位方法见[工作流日志与故障定位](workflow_diagnostics.zh-CN.md)。

新任务默认使用 `1e-3 Å` 识别空间群。共享 Γ 响应、独立 Phonopy 声子、
Wyckoff 和 Born 重建使用相同的长度单位。独立 Phonopy 的 ABACUS 接口读入 Bohr，
ZStar 会把容差换算为约 `0.001889726 Bohr`。旧任务后处理优先沿用准备时保存的容差。
Phonopy 4 将位移生成和取力拆到 `phonopy-init`，ZStar 会按版本选择命令。
请确保 `phonopy`、4.x 的 `phonopy-init` 和 ZStar 来自同一环境。
独立声子显式保留输入晶胞作为 Γ 点本征矢的参考晶胞，NAC 仍须通过 `--nac` 启用。

`bec pre` 和 `bec job` 在提交前分别列出位移数、参考态数和总构型数。
例如 `Expected displacements: 4 | reference structures: 1 | total structures: 5`
表示共享流程需要 5 个结构的计算。独立 `phonon pre` 和 `phonon job` 单独统计位移。
`spectra job` 会标明共享的 BEC 位移集，复用这些构型时不额外生成一套声子位移。
计划数包含已经完成的构型。续算时按完成状态跳过已有结果。
如需用新判据重新准备旧算例，请另用干净目录并保留原始结果。

`zstar bec pre` 默认使用 ABACUS + PYATB 和 Phonopy 对称性适配的
Unified BEC/Gamma 声子位移，自动选择所需正负位移。计算器和 `--pyatb` 开关仍可
省略；切换后端时才指定 `--calculator cp2k`、`vasp` 或 `qe`。
`--ensemble cartesian` 保留旧的原子/笛卡尔方向布局。完整说明见
[Unified BEC/声子教程](research/shared_response/USAGE.zh-CN.md)。

可以用 Å 为单位显式指定有限位移幅度：

```bash
zstar bec pre --stru STRU --displacement 0.005
```

若省略该参数，Unified 工作流保持历史默认值 `0.02 bohr`
（`0.0105835 Angstrom`）。给定数值会传递给 Phonopy，写入
`shared_response.json` 与 `.zstar/bec.json`，并与每个 `STRU` 中实际写出的
位移向量交叉核验。该参数可用于有限差分收敛性测试；正式计算应在当前体系和
数值设置已验证的线性响应区间内选取位移幅度。

BEC 专用的收敛性扫描可用 `zstar bec run --no-electronic-dielectric` 跳过参考
结构的电子介电计算。此时 `zstar bec post` 仍输出 BEC 与力常数，但有意不写
`BORN`；标准流程和所有 NAC 计算仍保留电子介电步骤。

Unified Gamma 流程的 `zstar bec post` 已同时生成声子结果。有限波矢/扩胞声子
请在另一个独立目录中准备；加入 `--spectrum` 可启用完整的 Phonopy 能带与
DOS 流程：

```bash
zstar phonon pre --spectrum --root . --stru STRU --input INPUT
zstar phonon run --root .
zstar phonon stat --root .
zstar phonon post --root . --stru STRU --physical-dim 3
cp path/to/BORN .
zstar phonon spectrum --root . --nac
```

`--input` 默认为 `INPUT`，也接受用户提供的 ABACUS CPU 或 GPU 输入文件。
ZStar 只会在每个位移目录中将其作为 `INPUT` 使用，不会修改其中的计算器相关
参数；输入文件必须包含 `cal_force 1`。三维 bulk 通常采用
`OMP_NUM_THREADS=1` 并尽量增加 MPI ranks，低维体系和分子则可采用较少 MPI
ranks 与更多 OpenMP 线程。实际资源由作业头文件和执行配置控制。

不指定 `--supercell` 时，ZStar 会将每个周期性晶格矢量扩展到严格大于
10 Angstrom；使用 `--supercell "2 2 2"` 可显式指定扩胞倍数。高对称路径由
Seekpath 生成，并使用 spglib 的标准化对称性数据。三维体材料在存在 `BORN`
时默认生成未加 NAC、加 NAC 和蓝红叠加对比的三张 PDF 图，同时写出 PNG
预览和 JSON 元数据；使用 `--no-nac` 只生成未修正图。NAC 仅对具有匹配
`BORN` 文件的三维体材料启用。

IR 与 Raman：

```bash
zstar bec pre --stru STRU
zstar spectra pre
zstar spectra run
zstar spectra stat
zstar spectra post
```

调度执行可使用 `zstar spectra job --system slurm` 或
`zstar phonon job --system slurm`，检查生成的脚本后自行提交。
上述路线默认使用 Unified 计算。独立模式位移对照需显式指定
`zstar spectra pre --method mode --stru STRU --qpoints qpoints.yaml`。

三维 proper 压电响应：

```bash
zstar piezo pre --source run --root piezo --pp run --orb run
zstar piezo run --root piezo
zstar piezo stat --root piezo
zstar piezo post --root piezo
```

ABACUS + PYATB 路线对中心有限应变下的极化、应力和内部坐标响应进行拟合。
VASP 使用 `zstar piezo pre --calculator vasp --input-dir input --root piezo`；
该命令族自动选择 VASP 原生压电与弹性响应，并推导 `d`。旧的
`zstar bec ... --piezo [--elastic]` 仍作为兼容接口保留。

静态与频率相关介电响应：

```bash
zstar dielectric static
zstar dielectric freq
```

低维结果默认采用文档中约定的源电场归一化。只有输入已经包含屏蔽效应的宏观
超胞响应时，才使用 `--slab-boundary macroscopic` 与 `--thickness`，对总张量
进行面内直接、面外逆响应转换。该选项不能给 PYATB 结果补上缺失的局域场物理。
详见[响应定义与单位](response_conventions.md)及
[十体系效率基准](../examples/Benchmarks/README.zh-CN.md)。

## 静电势能力闭环

`zstar pot` 提供验证案例所展示的完整分析能力：

```bash
zstar pot --cube ElecStaticPot.cube --axes z \
  --plane xy --plane-average --tile 5 5 \
  --direction a+b --mirror-test \
  --vacuum-sides --vacuum-window 0.75 --outdir potential
```

该命令输出一维平均势、带中心虚线单胞框的扩胞平面势图、垂直于指定方向的平面
平均曲线、单周期最佳镜面中心与非对称度，以及上下表面的真空势差。镜面指标评价
的是选定周期方向内部相对于完美镜面对称轮廓的破缺，而不是比较 `a+b` 与 `a-b`。

## 兼容命令对照

| 规范命令 | 仍可使用的旧写法 |
| --- | --- |
| `zstar bec pre` | `zstar gen` |
| `zstar bec run/job/stat` | `zstar workflow run/status/script` |
| `zstar bec post` | `zstar deal` |
| `zstar phonon pre/post/irrep` | `zstar ph/postph/irrep` |
| `zstar spectra pre/job/run/stat/post` | `prepare/script/run/status/collect`；底层 `ir`、`raman` 继续可用 |
| `zstar dielectric static/freq` | `zstar calc/freq` |
| `zstar stru convert/wyckoff` | `zstar vasp/wyckoff` |
| `zstar skill install/path/preflight` | `zstar agent-skill ...` |
