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

## 中优先级 - CLI 命令行参数扩展

通过 `WM_COPYDATA` 向已有单例发送指令，新实例发送后立即退出，实现脚本化自动化。

**机制：**

- 新实例解析命令行 → 校验参数 → 发送指令给已有实例 → 退出
- 已有实例接收指令 → 静默执行（不弹窗，不输出错误）
- 校验失败由新实例在命令行报错并退出
- `--exit` 强制最后执行

**参数列表：**

| 参数 | 动作 | 校验方 |
|------|------|--------|
| `--new [file.esp]` | 强制新实例：关闭已有实例（不保存、断开串口），有文件则打开，无文件则跳过"打开上次文件"提示 | 新实例 |
| `<file.esp>` | 打开设备文件（已有） | 新实例 |
| `--chip <chip>` | 设置芯片类型 | 新实例 |
| `--xtal-freq <freq>` | 设置晶振频率 | 新实例 |
| `--flash-size <size>` | 设置 flash 大小 | 新实例 |
| `--connect <port>` | 连接指定串口 | 新实例 |
| `--reconnect` | 连接上次使用的串口 | 新实例 |
| `--disconnect` | 断开串口 | 无 |
| `--save [file]` | 保存 .esp，不带文件名则保存到当前文件 | 新实例 |
| `--import-flash <path>` | 导入 flash | 新实例 |
| `--import-efuse <path>` | 导入 eFuse | 新实例 |
| `--export-flash <path>` | 导出 flash | 新实例 |
| `--export-efuse <path>` | 导出 eFuse | 新实例 |
| `--dump <path>` | 导出设备信息到 txt | 新实例 |
| `--encryption <none\|dev\|release>` | 设置加密状态 | 新实例 |
| `--download-mode <normal\|secure\|disabled>` | 设置下载模式 | 新实例 |
| `--save-log <path>` | 保存日志到文件 | 新实例 |
| `--exit` | 关闭已有实例（始终最后执行，无论位置） | 无 |
| `--force` | 见下方行为表 | 无 |

**参数规则：**
- `--new` 和 `--force` 必须是第一个参数，二者互斥
- `--exit` 始终最后执行，无论出现在命令行哪个位置
- 其余参数从左到右依次执行
- `--new` + `--save` 无文件名：新实例本地报错（`--new` 无关联文件，`--save` 无目标）

**`--force` 行为表（仅影响确认对话框）：**

| 场景 | --force | 无 --force |
|------|---------|-----------|
| 打开上次文件提示 | 自动打开 | 弹窗询问 |
| 断开串口确认 | 自动断开 | 弹窗询问 |
| 退出时保存确认 | 丢弃，输出警告到 stderr | 弹窗询问 |
| 覆盖文件确认 | 直接覆盖 | 弹窗询问 |

**CLI 执行模式（独立于 --force）：**

仅在 CLI 路径下生效——新实例通过 WM_COPYDATA 传递命令时，或首个实例启动时携带 CLI 参数时，已有实例设置 `g_cliExecuting` 标志，执行期间错误/警告 MessageBox 改为 TRACE 记录。新实例负责校验并向 stderr 输出错误。

已有实例的原生 GUI 操作（用户手动点击菜单、拖放文件、密钥管理等）不受此标志影响，MessageBox 正常显示。

**例外**：设备移除/断开通知（`IDS_MSG_CONN_LOST`、`IDS_MSG_DEV_REMOVED`）始终弹窗阻塞，不受 `g_cliExecuting` 影响。新实例通过 `SendMessage` 超时（等待 2 秒无响应）检测到已有实例被阻塞，向 stderr 输出错误并退出。

**使用示例：**

```bash
# 强制新实例，跳过上次文件
FakeEsptool.exe --new --connect COM10

# 强制新实例，打开指定文件
FakeEsptool.exe --new device.esp

# 自动化流程：打开设备 → 连接串口 → 等待 esptool 写入 → 导出 → 退出
FakeEsptool.exe device.esp
FakeEsptool.exe --connect COM10
# esptool 通过串口写入数据...
FakeEsptool.exe --force --export-flash flash.bin --export-efuse efuse.bin --exit

# 强制新实例 + 自定义参数
FakeEsptool.exe --new --chip ESP32-C3 --xtal-freq 40 --flash-size 4MB --connect COM10

# 覆盖保存
FakeEsptool.exe --force --save backup.esp --exit
```

**错误输出：**

- 新实例通过 `AttachConsole(ATTACH_PARENT_PROCESS)` 附加到父进程控制台
- 校验失败时 `fprintf(stderr, ...)` 输出错误信息

**实现内容：**

1. `main.c`: 解析命令行参数，区分文件路径和 `--` 开头的选项
2. `main.c`: 检测到 CLI 选项时调用 `AttachConsole` + 重定向 stderr
3. `main.c`: 单例模式下发送 `WM_COPYDATA` 携带命令类型和参数
4. `main.c`: 解析 `--force` 标志，传递给各处理函数
5. `main.c`: `--exit` 标志强制排在所有命令之后执行
6. `app_commands.c`: 各导出/导入/保存函数增加 force 参数，跳过对话框
7. `app_commands.c`: `--dump` 导出设备信息到 txt（复用 Dump Device As 逻辑）
8. `app_commands.c`: `--encryption` / `--download-mode` 切换 eFuse 位
9. `app_commands.c`: `--save-log` 保存日志到文件
10. `main.c`: CLI 校验函数（文件存在性、串口可用性等）
11. `docs/REQUIREMENTS.md`: 补充命令行参数说明
12. `docs/DEVELOPMENT.md`: 记录 CLI 方案缺陷——WM_COPYDATA 单向通信，已有实例执行失败无法回传错误；导出类操作通过发送后检查输出文件间接验证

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
