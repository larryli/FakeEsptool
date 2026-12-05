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
