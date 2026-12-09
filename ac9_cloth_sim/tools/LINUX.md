# Linux 版（本 fork 的 `linux-support` 分支）

上游只发布 Windows 版。插件本身是 Python 源码，求解器用的 NVIDIA Warp 在 PyPI 上有 Linux wheel。
本分支只做 Linux 需要的改动，上游的 `blender_manifest.toml` 和发布流程原样保留。

这不是上游官方版本，上游和 NVIDIA 均不为它背书。许可证与上游相同（GPL-3.0-or-later，见 `LICENSE`）。

## 改了什么

| 内容 | 文件 |
|---|---|
| 打包 Linux 版 ZIP（换成 Linux 的 warp wheel，校验 sha256；清单只在临时副本里改） | `tools/build_linux.py` |
| Blender 崩溃或被杀时，解算进程跟着退出（Windows 靠 Job Object，Linux 原先会留下占着显存的进程） | `solver/process_tree.py` |
| 端到端模拟检查（无头和带窗口两种） | `tests/linux_smoke.py` |
| 简体中文界面（约 2750 条，术语表见 `tools/zh_glossary.md`） | `i18n_zh.py`、`i18n.py`、`messages.py` |
| MCP 桥接、stdio 服务端、无窗口入口 | `mcp_bridge.py`、`mcp_schema.py`、`tools/ac9_mcp_server.py`、`tools/ac9_mcp_headless.py` |
| 进程归属测试；两处只在 Windows 上成立的测试改为跨平台 | `tests/` |

## 要求

- x86_64 Linux，Blender 5.2
- NVIDIA 显卡和较新的专有驱动（warp 1.17 需要 CUDA 驱动）
- 已验证：Arch Linux，Blender 5.2.2（系统 Python 3.14），RTX 5070 Ti，驱动 615.78

其他发行版、其他显卡、Blender 官网的 Linux 版（自带 Python 3.13）没有测过。

## 打包和安装

```bash
python3 ac9_cloth_sim/tools/build_linux.py      # 首次会从 PyPI 下载约 160 MB
blender --command extension install-file -r user_default --enable dist/ac9_cloth_sim-*-linux-x64.zip
```

升级：合并上游代码后重新执行这两条。装之前先关掉 Blender。

卸载：Edit > Preferences > Get Extensions 里卸载，或 `blender --command extension remove ac9_cloth_sim`。

## 使用

1. 先把工程存成一个新的 `.blend`（结果文件夹 `AC9_ClothSim_jobs` 会建在它旁边）。
2. 鼠标放在 3D 视图上按 `N`，打开 **AC9 Cloth Sim** 页签，展开 **Setup**，点 **Work Screen**。
3. **Body** 面板点 **Add Avatar**（或选你自己的身体），需要尺寸时点 **Measure Body**。
4. 画版片（**New Garment** 之后用 **Pattern** 面板），或用 **Setup** 里的导入：BOM.xml、DXF、带 UV 缝线的网格。
5. 加缝线，用 **3D Placement** 把版片放到身体周围。
6. 右下 Properties 编辑器的 **Tool** 页签里点 **Simulate**。布料开始动后可以按住 `Ctrl` 拖动布料；
   再点一次或按 `Esc` 停止，停下时的形状保留。

插件界面有英文、日文和简体中文。切换到中文：Edit > Preferences > Interface > Translation > Language 选 **简体中文 (Simplified Chinese)**，并打开 Interface、Tooltips、Reports 三项。完整教程见上游说明书：<https://openfashion-labs.github.io/ac9_cloth_sim/>
（“Newton Python” 偏好设置留空即可。）

## Linux 上要知道的事

- 第一次模拟要编译 GPU kernel，需要等一会儿；编译结果缓存在 `~/.cache/warp`。
- **Fast Simulation Start**（默认开）会让解算进程常驻等待，占用显存；显存紧张时在插件偏好设置里关掉。
- Arch 打包的 Blender 用系统 Python。**不要在激活了 Python venv / conda 的终端里启动 Blender**，
  否则 Blender 找不到系统的 `numpy`。从应用菜单启动没有这个问题。
- 多显卡时默认用第一张；要指定别的卡，用 `CUDA_VISIBLE_DEVICES=<序号> blender` 启动。

## 检查装好的版本能不能用

```bash
BLENDER_USER_RESOURCES=/某个临时目录 blender --command extension install-file -r user_default --enable dist/ac9_cloth_sim-*-linux-x64.zip
BLENDER_USER_RESOURCES=/某个临时目录 blender -b --python-exit-code 1 --python ac9_cloth_sim/tests/linux_smoke.py -- /某个输出目录
```

去掉 `-b` 会开窗口，自动点两轮 Simulate / Stop 后退出。

## MCP（让 AI 客户端操作插件）

插件内置一个只监听 `127.0.0.1` 的桥接，外加一个标准输入输出的 MCP 服务端，不需要额外的 Python 包。

1. 打开桥接：Preferences > Add-ons > AC9 Cloth Sim 里勾选 **MCP Bridge**（默认关闭）；
   或者启动 Blender 时设环境变量 `AC9_MCP=1`；无窗口运行：
   `blender -b --python ac9_cloth_sim/tools/ac9_mcp_headless.py`。
2. 在 MCP 客户端注册服务端，例如 Claude Code：
   `claude mcp add ac9 -- python3 <仓库>/ac9_cloth_sim/tools/ac9_mcp_server.py`
3. 工具：`ac9_status`（读状态）、`ac9_list_operators` / `ac9_describe_operator` / `ac9_call_operator`
   （插件全部按钮都是算子，按 id 调用；要靠鼠标的算子会被拒绝，删除和重置类要 `confirm=true`）、
   `ac9_add_piece` / `ac9_add_seam` / `ac9_place_piece`（取代鼠标绘制、缝线、放置）、`ac9_detect_guides`、
   `ac9_simulate` / `ac9_simulate_status` / `ac9_simulate_stop`、`ac9_save_garment_mesh`。

端口和随机令牌写在 Blender 配置文件夹的 `ac9_mcp.json`（只有当前用户可读，桥接停止时删除）。
`tests/test_mcp.py` 不需要 Blender。
