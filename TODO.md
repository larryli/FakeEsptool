# FakeEsptool - 待办改进项

本文档记录已识别但尚未实现的功能增强和改进项。

---

## 已完成 - Stub 上传基础设施与 OHAI 条件判定（2026-11-20）

FakeEsptool 面向的是**特定的几款主控端（esptool 烧录器）及其特定版本 stub**，不是任意 stub；因此目标是精确覆盖已知版本，而非“跟随上游无限演进”。本阶段完成最基础的上传侧保真，并以“乱发 stub 收不到 OHAI”为可验收场景。

**已实现：**
- `src/fesptool/stub_image.c/.h`：RAM 镜像 + 上传会话状态 + 指纹
  - 按地址记录 MEM_BEGIN 段（最多 8 段，单段上限 512KB），MEM_DATA 按 `seq` 递增写入、校验长度/溢出
  - 指纹：FNV-1a 累积（当前仅记录/日志，尚未用于白名单判定）
  - IRAM 范围表来自 `PROTOCOL.md` M.1（ESP32/ESP32-S2/S3/C2/C3/C6/ESP8266）
- `src/fesptool/esptool.c`：MEM_* 接线与 OHAI 条件判定
  - `MEM_DATA` 修正 `seq` 读取偏移（`[data_len][seq][pad][pad][payload]` 中的 +4）
  - `MEM_END` 读取 8 字节 `[option][entry]`
  - **OHAI 仅在 entry 落在“已完整上传且位于 IRAM”的段内时发出**；乱发/entry 非法/上传不完整 → 静默（客户端超时），贴近真机“跳转到无效代码”的行为
- 接入 `CMakeLists.txt` 与 `tests/CMakeLists.txt`
- `tests/test_esptool.c`：新增 5 个测试（合法上传发 OHAI、乱发不发、entry 非 IRAM 不发、上传不完整不发、seq 校验）

**验收：** MSVC + CMake 全量构建通过；8/8 测试通过（test_esptool 91 项断言全过）。

---

## 下一步 - Stub 协议保真（待事实确认后启动）

**前置：确认事实。** 需要先确认目标主控端实际上传的 stub 版本矩阵：
- 仓库内 esptool 5.3.0 使用 v2 C stub（`stub_flasher/2/*.json`）；legacy stub 是否仍需支持（esptool v4.x）？
- esptool-js / web-esptool 上传的 stub 是否与 CLI 5.3.0 一致？
- 各芯片 stub 的协议行为差异（post_process 时序、READ_FLASH ACK 流控、条件擦除、错误延迟上报）是否在目标版本中真实存在？

**在 A 层（core 手写模拟）继续的选项：**
1. 指纹白名单：从 `esptool/esptool/targets/stub_flasher/2/*.json` 提取 text 段指纹建表，OHAI 判定增加白名单条件
2. 补齐版本相关协议行为：SYNC 回 val=0（stub 驻留识别）、RUN_USER_CODE 不回响应、FLASH_DATA 先回 OK 后写、READ_FLASH ACK 流控、错误延迟上报等
3. 注意：A 层做全套等于用 C 重写 `command_handler.c`，维护成本随版本数增长

**B 层（跑真实 stub 代码，备选，非当前方向）：**
- `host_stub.md` 方案（MIT 的现代 stub 编译为 DLL + 服务表），仅当目标版本开始频繁变化时才启动
- 前提风险：`recv_poll` 在 `max_unacked=1` 下忙等 ACK 与单线程公寓模型冲突，需先做 M0/M1 可行性验证
- 砍掉 legacy GPL stub 引擎（P3），走 core 回退，规避 GPL 合规负担

**临时方案文件：** `check_stub.md` / `host_stub.md` 已评估并完成阶段性目标，已删除。

---

## 调研 - 程序内置 AI 自动化控制接口（方案评估）

**目标**：在 `FakeEsptool.exe` 内部直接提供 AI 可调用的控制接口——新建/打开/保存设备、连接/断开串口、设置芯片与加密/下载状态、导入导出、读取状态与日志、退出；不依赖外部 sidecar、不依赖屏幕坐标，也不改变 esptool SLIP 协议保真。

**口径说明**：这里的“内置”是指**控制能力内置**，由程序自己监听并响应 AI 请求；不是把大模型或 AI 运行时嵌进 EXE，也不是把 AI 逻辑写进 `src/fesptool` 协议引擎。

**规范文档先行**：对外接口契约以 `docs/AI_CONTROL_API.md` 为准；实现须逐项对齐该文档的端点、字段、事件、错误码与 MCP 映射，变更接口前先改文档。

**现状**：已有四类入口，但都不是内置双向接口：

- `src/main.c` 的命令行 `.esp` 路径、`WM_COPYDATA` 单实例转发、`WM_DROPFILES`：只能传文件路径，且弹确认框，无返回值。
- `src/main.c` 的 `WM_COMMAND` / `IDM_*` 与 `tools/gui/*.py`：靠窗口标题、控件 ID、盲等与焦点，模态框和 DPI 会打断流程，且需要外部脚本驱动。
- `src/fesptool` 的串口 SLIP 协议：可驱动模拟芯片行为，但不能查询/修改 GUI 设备状态。
- `.esp` 文件与日志 RichEdit：可离线预置和事后断言，但没有实时结构化状态与错误码。

**候选方案：**

| 方案 | 做法 | 优点 | 代价与风险 | 结论 |
|------|------|------|------------|------|
| A. `WM_APP` 命令总线 | 在 `MainWndProc` 增加控制消息，命令投递到 UI 线程执行 | 改动最小、无新依赖、契合单线程 UI 模型 | 仍是 Win32 进程消息，AI 宿主还需本地适配；不适合作为对外主接口 | **保留为内部执行层** |
| B. 内置回环 HTTP + SSE | EXE 内用 Winsock 监听 `127.0.0.1`，提供 REST 命令与日志事件流 | 程序自带、语言无关、AI 直接调用，易生成 OpenAPI 描述 | 需处理线程模型、JSON、鉴权、端口冲突与双工具链 | **首选对外接口** |
| C. 内置 Named Pipe + JSON-RPC | EXE 内建命名管道服务，双向帧通信 | Windows 原生、无 TCP 端口、可配置 ACL | AI 客户端需管道支持，通用性不如 HTTP | 备选传输，暂缓 |
| D. 内置 MCP over HTTP/SSE | 在 B 之上实现 MCP 的 `tools/list` / `tools/call` 与通知 | AI 可自动发现工具，无需为每个客户端写适配 | 本质是 B 的协议层，不是独立通道 | **与 B 合并实现** |
| E. 嵌入式脚本引擎 | 程序内嵌 Lua/Python，让 AI 生成脚本直接操作状态 | 表达力最强 | 体积、依赖、安全边界、双工具链与调试成本过高；可绕过命令白名单 | 不采纳 |
| F. 扩展 SLIP 私有命令 | 在 esptool 协议里加私有命令控制 GUI | 复用现有串口链路 | 破坏协议保真，混淆“设备行为”与“上位机控制” | 不采纳 |

**推荐架构：B + D 对外，A 对内。**

```text
AI Agent
  │  HTTP / SSE / MCP
  ▼
FakeEsptool.exe
  ├─ 控制服务线程：Winsock 回环监听、JSON 解析、token 校验
  ├─ 命令分派：PostMessage(WM_APP_CONTROL, ...) → UI 线程
  ├─ 执行层：src/app_commands.c 复用现有菜单命令实现
  ├─ 状态层：g_chip / g_flash / g_deviceFile / 日志环形缓冲
  └─ 事件层：SSE 推送 log / state / serial / error
```

**分层职责：**

1. **传输层**：服务线程只做网络 I/O，`127.0.0.1` 绑定，随机端口写回配置文件或启动日志；单连接/少连接上限，不暴露局域网。
2. **协议层**：请求 `{id, action, params}`，响应 `{id, ok, result|error}`，事件 `{seq, type, data}`；在 REST 之外映射一套 MCP `tools/list` / `tools/call`，工具定义直接由命令表生成。
3. **执行层**：所有命令经 `PostMessage(WM_APP_CONTROL)` 进入 UI 线程，禁止服务线程直接读写 `g_chip` / `g_flash` / `g_deviceFile`；耗时命令先回 `PENDING`，完成后用事件通知。
4. **状态层**：`get_state` 返回结构化快照（芯片、端口、连接状态、修改标记、加密/下载模式、日志序号），`read_log` 按序号增量返回。

**首批命令：**`get_state`、`new`、`open`、`save`、`connect`、`disconnect`、`set_chip`、`set_xtal_freq`、`set_flash_size`、`set_encryption`、`set_download_mode`、`import_flash`、`export_flash`、`import_efuse`、`export_efuse`、`dump`、`read_log`、`exit`。

**内置实现要点：**

- **JSON**：引入轻量 C JSON 库（如 cJSON，MIT）或自写受限解析器；源码需保持 ASCII，同时加入 `CMakeLists.txt` 与 Pelles C 工程。
- **Winsock**：服务线程内 `WSAStartup` / `bind` / `listen`；程序退出时先通知服务线程关闭 socket 再退出，避免残留端口占用。
- **线程模型**：网络线程只 `PostMessage`，不 `SendMessage` 到 UI 线程；避免模态对话框把请求永久挂住，所有调用带 `request_id` 与超时。
- **自动化模式**：命令执行路径中把错误/确认 MessageBox 改为错误码与 TRACE，确认动作由参数显式给出，例如 `force=1`。
- **鉴权**：启动时生成随机 token 写入 EXE 同目录配置（含生成端口），仅本机可用；AI 从配置读取 token，不写死在源码或命令行。
- **失败降级**：端口绑定失败时程序正常工作，仅禁用控制接口并在日志中提示，不影响原有 GUI/串口功能。

**验证：**

- 单测：JSON 协议解析、命令表与参数校验加入 `tests/`（CTest）。
- 集成：用 `curl` / Python 直接调用回环接口，断言状态查询、导入导出、日志事件。
- 端到端：沿用 com0com（主站 COM9 ↔ 本程序 COM10）验证 `connect` → esptool 烧录 → `export_flash` → `exit` 全链路。
- 双工具链：MSVC + CMake 与 Pelles C 均需构建通过，`tests/stubs/hal.c` 保持兼容，`src/fesptool` 协议引擎不动。

**结论**：程序内置方案首选 **B（回环 HTTP + SSE）+ D（MCP 兼容层）**，内部用 **A（WM_APP 命令总线）** 连到 UI 线程；C 仅作备选传输，E/F 不采纳。不再以外部 sidecar 作为主路径。

---

## 远期规划 - 新芯片支持

支持 esptool 官方新增的 ESP 芯片（部分特性待完善）。

| 芯片 | 特性 | eFuse基址 | SPI基址 | 晶振 | IMAGE_CHIP_ID | 继承 |
|------|------|-----------|---------|------|---------------|------|
| ESP32-H21 | BT5+802.15.4, RISC-V单核96MHz | 0x600B4000 | 0x60003000 | 32MHz | 25 | ESP32H2ROM |
| ESP32-H4 | BT5+802.15.4, RISC-V双核96MHz | 0x600B1800 | 0x60099000 | 32MHz | 28 | ESP32C3ROM |
| ESP32-E22 | WiFi 6E+BT5.4, 双核500MHz | 0xC4008000 | 0xC3003000 | 动态检测 | 31 | ESP32ROM |

**实现内容：**
- chip.h: 添加芯片枚举
- chip.c: 实现各芯片初始化函数
- chip.c: 补充 eFuse 布局、MAC 地址偏移、SPI 寄存器偏移
- chip.c: 实现 fesp_chip_get_boot_message 启动日志
- main.c: Device Properties 对话框添加新芯片选项
- REQUIREMENTS.md、DEVELOPMENT.md: 同步更新芯片支持列表

**注意事项：**
- ESP32-E22 的 eFuse 字段尚未完全分配（DIS_DOWNLOAD_MANUAL_ENCRYPT、SPI_BOOT_CRYPT_CNT 未定义）
- ESP32-E22 的 UART_DATE_REG 地址不同于其他芯片（0xC310208C）
- ESP32-E22 的 GPIO_STRAP_REG 在 0xC310D000
- ESP32-H21 无 stub loader
- ESP32-E22 无 stub loader
- ESP32-H4 支持 EUI64 MAC 格式

---
