# FakeEsptool AI 控制接口规范

本文档定义 `FakeEsptool.exe` 内置的本地控制接口，供 AI agent 或自动化脚本调用。接口采用回环 HTTP + Server-Sent Events（SSE），并提供 MCP JSON-RPC 兼容层。

本规范是接口契约：实现必须满足本文档的端点、字段、状态码与事件语义。新增能力须先更新本文档，再更新实现。

---

## 1. 版本与兼容性

- 当前 API 版本：`1.0`
- 版本通过 `GET /v1/info` 的 `apiVersion` 返回。
- 客户端可发送可选请求头 `X-FakeEsptool-Api-Version: 1.0`；服务端不支持时返回 `UNSUPPORTED_VERSION`。
- 主版本变更表示不兼容；次版本变更只增加可选字段、端点或命令。
- 产品版本通过 `GET /v1/info` 的 `productVersion` 返回，不参与接口协商。

---

## 2. 启用与发现

### 2.1 配置文件

接口配置写入 EXE 同目录的 `FakeEsptool.ini`，位于 `[AI]` 段：

| 键 | 类型 | 默认值 | 说明 |
|----|------|--------|------|
| `Enabled` | 0/1 | `0` | 是否启用控制接口 |
| `Port` | 整数 | `0` | TCP 端口；`0` 表示启动时选择可用端口并写回 |
| `Token` | 字符串 | 空 | 启动时若为空则生成随机 token 并写回 |
| `ApiVersion` | 字符串 | `1.0` | 当前启用的接口版本 |

应用启动时：

1. `Enabled=0` 时不监听任何端口，不暴露本规范定义的端点。
2. `Port=0` 时绑定回环地址上的可用端口，并将实际端口写回 `Port`。
3. `Token` 为空时生成随机 token 并写回；已有 token 不覆盖。
4. 端口或 token 写入失败时，接口禁用并在 GUI 日志记录原因；原有 GUI 与串口功能不受影响。

### 2.2 地址与鉴权

- 只监听 `127.0.0.1`，不得监听 `0.0.0.0` 或局域网地址。
- 除 `GET /v1/info` 外，所有请求必须带请求头：

```http
X-FakeEsptool-Token: <Token>
```

- token 错误或缺失返回 HTTP 401，响应体为错误信封（见 4.4）。
- 不设置 CORS 响应头，不支持跨域浏览器调用。

---

## 3. 通用约定

### 3.1 编码与长度

- 请求与响应均使用 UTF-8 JSON。
- 请求头使用 `Content-Type: application/json; charset=utf-8`。
- 单个请求体上限为 64 KiB。
- 所有文件路径在响应中均为绝对路径；请求中的相对路径以程序当前工作目录解析。
- 哈希字段为小写十六进制字符串。

### 3.2 数字表示

- `uint32` 字段用 JSON 数字表示，范围 `0..4294967295`。
- 字节长度字段用 JSON 数字表示，单位字节。
- 枚举字段使用本文档规定的小写字符串，不使用数字别名。

### 3.3 操作确认与 `force`

所有可能触发确认对话框的命令都接受可选布尔参数 `force`，默认 `false`。

- `force=false`：若操作会遇到确认提示，服务端不弹窗，返回对应错误码（如 `DEVICE_MODIFIED`、`PORT_BUSY`）。
- `force=true`：服务端按“确认继续”执行，跳过提示；破坏性操作仍须满足参数校验。
- 任何情况下不得因等待用户点击模态框而阻塞请求。

### 3.4 请求 ID 与幂等

- `POST /v1/commands` 的请求体必须包含字符串字段 `id`，由客户端生成。
- 服务端保留最近 256 个 `id` 的结果。重复 `id` 返回已有结果，不重复执行命令。
- 有副作用的命令每次逻辑操作应使用新的 `id`；重试同一操作可复用原 `id`。

---

## 4. HTTP 接口

### 4.1 `GET /v1/info`

无需 token。返回服务能力与版本信息。

```json
{
  "apiVersion": "1.0",
  "productVersion": "2026.7.14.0",
  "capabilities": ["commands", "events", "mcp"],
  "maxRequestBytes": 65536
}
```

### 4.2 `POST /v1/commands`

提交一个控制命令。

请求体：

```json
{
  "id": "req-0001",
  "action": "connect",
  "params": {
    "port": "COM10",
    "force": true
  }
}
```

成功且同步完成时返回 HTTP 200：

```json
{
  "id": "req-0001",
  "status": "ok",
  "result": {
    "port": "COM10"
  }
}
```

命令已受理但尚未完成时返回 HTTP 202：

```json
{
  "id": "req-0002",
  "status": "pending",
  "result": null
}
```

最终结果通过 `GET /v1/events` 的 `command` 事件推送，也可通过 `GET /v1/commands/{id}` 查询。

### 4.3 `GET /v1/commands/{id}`

查询指定命令的最新状态，返回与 `POST /v1/commands` 相同的响应信封。未知 `id` 返回 `NOT_FOUND` 错误信封。

### 4.4 `GET /v1/events`

SSE 事件流，需要 token。

查询参数：

| 参数 | 说明 |
|------|------|
| `after` | 返回序号大于该值的历史事件，然后转为实时推送；缺省时使用 `Last-Event-ID` 请求头 |
| `limit` | 历史事件最大条数，默认 100，最大 1024 |

事件帧格式：

```text
id: 42
event: log
data: {"seq":42,"type":"log","ts":"2026-12-05T10:00:00Z","data":{"level":"info","tag":"SERIAL","text":"SYNC ok"}}

```

服务端每 15 秒发送一次 `: keep-alive` 注释帧。服务端保留最近 1024 条事件；若客户端请求的 `after` 小于最早保留序号，先发送 `event: gap`，字段为 `available_from`。

### 4.5 `GET /v1/openapi.json`

返回本规范对应版本的 OpenAPI 3.0 文档。该端点是实现的可选能力；未提供时不得在 `capabilities` 中声明 `openapi`。

---

## 5. 命令参考

所有命令通过 `POST /v1/commands` 提交，`action` 取值如下。未列出的参数必须拒绝，不得静默忽略。

### 5.1 `get_state`

读取状态快照。无参数。

`result` 为状态对象：

| 字段 | 类型 | 说明 |
|------|------|------|
| `apiVersion` | string | 接口版本 |
| `productVersion` | string | 产品版本 |
| `connected` | bool | 串口是否连接 |
| `port` | string/null | 当前连接的端口名 |
| `chip` | string | 芯片名，见 6.1 |
| `flashSize` | uint32 | Flash 大小（字节） |
| `flashSizeLabel` | string | Flash 大小标签，如 `4MB` |
| `xtalMHz` | int | 晶振频率，见 6.2 |
| `mac` | string | MAC 地址，格式 `AA:BB:CC:DD:EE:01` |
| `deviceFile` | string/null | 当前 `.esp` 文件绝对路径 |
| `modified` | bool | 设备数据是否有未保存修改 |
| `encryption` | string | `none` / `dev` / `release` |
| `downloadMode` | string | `normal` / `secure` / `disabled` |
| `eventSeq` | uint64 | 当前事件序号 |
| `logSeq` | uint64 | 当前日志序号 |
| `serial.rxBytes` | uint64 | 累计接收字节数 |
| `serial.txBytes` | uint64 | 累计发送字节数 |

### 5.2 `new`

创建默认设备。

| 参数 | 类型 |
|------|------|
| `chip` | string，可选，默认 `ESP32` |
| `force` | bool，可选 |

`result` 为状态对象。当前设备 `modified=true` 且 `force=false` 时返回 `DEVICE_MODIFIED`。

### 5.3 `open`

打开 `.esp` 设备文件。

| 参数 | 类型 |
|------|------|
| `path` | string，必需 |
| `force` | bool，可选 |

`result` 为状态对象。文件不存在返回 `NOT_FOUND`，扩展名非 `.esp` 返回 `INVALID_PARAM`。

### 5.4 `save`

保存设备文件。

| 参数 | 类型 |
|------|------|
| `path` | string，可选 |
| `force` | bool，可选 |

不传 `path` 时保存到 `deviceFile`；若 `deviceFile` 为空则返回 `INVALID_PARAM`。目标文件存在且 `force=false` 时返回 `ALREADY_EXISTS`。`result` 为 `{ "path": string, "bytes": uint32 }`。

### 5.5 `connect`

连接串口。

| 参数 | 类型 |
|------|------|
| `port` | string，必需，如 `COM10` |
| `force` | bool，可选 |

已连接到其它端口且 `force=false` 时返回 `PORT_BUSY`；`force=true` 时先断开再连接。`result` 为 `{ "port": string }`。

### 5.6 `disconnect`

断开串口。

| 参数 | 类型 |
|------|------|
| `force` | bool，可选 |

未连接时返回空 `result`，不视为错误。

### 5.7 `set_chip`

切换芯片并重建设备状态。

| 参数 | 类型 |
|------|------|
| `chip` | string，必需，见 6.1 |
| `force` | bool，可选 |

`result` 为状态对象。切换会重置 eFuse、Flash 与密钥状态；`modified=true` 且 `force=false` 时返回 `DEVICE_MODIFIED`。

### 5.8 `set_xtal_freq`

设置晶振频率。

| 参数 | 类型 |
|------|------|
| `mhz` | int，必需，见 6.2 |

`result` 为状态对象。

### 5.9 `set_flash_size`

设置 Flash 容量并重新分配 Flash 数据。

| 参数 | 类型 |
|------|------|
| `size` | string，必需，见 6.3 |
| `force` | bool，可选 |

`result` 为状态对象。缩小容量会截断数据；`force=false` 时若会造成数据丢失则返回 `INVALID_STATE`。

### 5.10 `set_encryption`

设置加密状态。

| 参数 | 类型 |
|------|------|
| `mode` | string，必需：`none` / `dev` / `release` |

`result` 为状态对象。对应 GUI 菜单的三种状态，写入 eFuse 模拟数据。

### 5.11 `set_download_mode`

设置下载模式。

| 参数 | 类型 |
|------|------|
| `mode` | string，必需：`normal` / `secure` / `disabled` |

`result` 为状态对象。

### 5.12 `import_flash`

导入二进制到 Flash。

| 参数 | 类型 |
|------|------|
| `path` | string，必需 |
| `offset` | uint32，可选，默认 0 |
| `force` | bool，可选 |

文件超出 Flash 边界时返回 `FLASH_SIZE_MISMATCH`；`force=true` 时允许超出容量并截断。`result` 为 `{ "bytes": uint32 }`。

### 5.13 `export_flash`

导出 Flash 数据。

| 参数 | 类型 |
|------|------|
| `path` | string，必需 |
| `offset` | uint32，可选，默认 0 |
| `length` | uint32，可选，默认到 Flash 末尾 |
| `force` | bool，可选 |

越界时返回 `FLASH_SIZE_MISMATCH`；`force=true` 时截断到边界。目标文件存在且 `force=false` 时返回 `ALREADY_EXISTS`。`result` 为 `{ "path": string, "bytes": uint32, "sha256": string }`。

### 5.14 `import_efuse`

从二进制文件导入 eFuse 块。

| 参数 | 类型 |
|------|------|
| `path` | string，必需 |
| `force` | bool，可选 |

`result` 为 `{ "blocks": int, "bytes": uint32 }`。目标芯片的 eFuse 布局不匹配时返回 `UNSUPPORTED_CHIP`。

### 5.15 `export_efuse`

导出 eFuse 块到二进制文件。

| 参数 | 类型 |
|------|------|
| `path` | string，必需 |
| `force` | bool，可选 |

`result` 为 `{ "path": string, "bytes": uint32, "sha256": string }`。

### 5.16 `dump`

导出设备信息到文本文件。

| 参数 | 类型 |
|------|------|
| `path` | string，必需 |
| `force` | bool，可选 |

`result` 为 `{ "path": string, "bytes": uint32 }`。

### 5.17 `read_log`

轮询读取日志，作为 SSE 不可用时的替代方案。

| 参数 | 类型 |
|------|------|
| `after_seq` | uint64，可选，默认 0 |
| `limit` | int，可选，默认 100，最大 1000 |

`result` 为 `{ "items": LogItem[], "next_seq": uint64 }`。`LogItem` 字段与 7.2 的 `log` 事件 `data` 一致。

### 5.18 `exit`

关闭应用。

| 参数 | 类型 |
|------|------|
| `force` | bool，可选 |

有未保存修改且 `force=false` 时返回 `DEVICE_MODIFIED`。成功受理时返回 HTTP 202，随后推送 `shutdown` 事件。

---

## 6. 枚举取值

### 6.1 `chip`

`"ESP8266"`、`"ESP32"`、`"ESP32-S2"`、`"ESP32-S3"`、`"ESP32-C2"`、`"ESP32-C3"`、`"ESP32-C5"`、`"ESP32-C6"`、`"ESP32-C61"`、`"ESP32-H2"`、`"ESP32-P4"`、`"ESP32-S31"`。

其它取值返回 `UNSUPPORTED_CHIP`。

### 6.2 `xtalMHz`

允许值：`40`、`26`、`48`、`32`，单位 MHz。其它值返回 `INVALID_PARAM`。

### 6.3 Flash 大小标签

ESP8266 允许：`256KB`、`512KB`、`1MB`、`2MB`、`4MB`、`8MB`、`16MB`。

其它芯片允许：`1MB`、`2MB`、`4MB`、`8MB`、`16MB`、`32MB`、`64MB`、`128MB`。

不匹配当前芯片时返回 `INVALID_PARAM`。

---

## 7. 事件参考

### 7.1 事件信封

所有 SSE 事件的 `data` 均包含：

| 字段 | 类型 | 说明 |
|------|------|------|
| `seq` | uint64 | 单调递增事件序号 |
| `type` | string | 事件类型 |
| `ts` | string | UTC ISO-8601 时间 |
| `data` | object | 事件载荷 |

SSE 帧的 `id` 字段等于 `seq`。

### 7.2 事件类型

| `type` | 触发时机 | `data` 字段 |
|--------|----------|-------------|
| `ready` | 客户端成功建立事件流 | `{"apiVersion": string}` |
| `state` | 设备状态变化 | 状态对象，字段同 5.1 |
| `log` | 新增日志 | `{"level": string, "tag": string, "text": string, "logSeq": uint64}` |
| `serial` | 串口连接、断开或计数变化 | `{"connected": bool, "port": string/null, "rxBytes": uint64, "txBytes": uint64}` |
| `command` | 异步命令完成 | `{"id": string, "status": "ok"/"error", "result": object/null, "error": object/null}` |
| `error` | 非命令错误 | `{"code": string, "message": string}` |
| `shutdown` | 应用即将退出 | `{"reason": string}` |
| `gap` | 历史事件缺口 | `{"available_from": uint64}` |

### 7.3 顺序保证

- `seq` 全局单调递增，不因事件类型而重置。
- 同一 `id` 的命令只推送一次最终 `command` 事件。
- `shutdown` 是最后一个事件；客户端收到后可停止重连。

---

## 8. MCP 兼容层

### 8.1 端点

| 端点 | 方法 | 说明 |
|------|------|------|
| `/mcp` | POST | JSON-RPC 2.0 请求/响应 |
| `/mcp/events` | GET | SSE 通知，格式同 `/v1/events` |

`/mcp` 需要 token，请求头与 2.2 相同。

### 8.2 方法

| JSON-RPC 方法 | 行为 |
|---------------|------|
| `initialize` | 返回协议版本与能力，能力包含 `tools` |
| `tools/list` | 返回命令表对应的工具列表 |
| `tools/call` | 将 `{"name": action, "arguments": params}` 映射为 `POST /v1/commands` |

`tools/list` 中每个工具的 `name` 等于 5.x 的 `action`，`inputSchema` 由本文档的参数表生成。只读命令 `get_state`、`read_log` 带 `readOnlyHint=true`。

`tools/call` 的成功结果为：

```json
{
  "content": [
    { "type": "text", "text": "{\"status\":\"ok\",\"result\":{...}}" }
  ],
  "isError": false
}
```

失败时 `isError=true`，文本为错误信封的 JSON 字符串。

---

## 9. 错误码

命令级错误在 HTTP 200/202 响应的 `error` 字段返回；鉴权与传输级错误使用 HTTP 状态码。

| `code` | HTTP | 含义 |
|--------|------|------|
| `BAD_REQUEST` | 400 | JSON 格式或端点参数错误 |
| `UNAUTHORIZED` | 401 | token 缺失或错误 |
| `UNSUPPORTED_VERSION` | 400 | 请求头中的 API 版本不受支持 |
| `NOT_FOUND` | 200 | 文件或命令 ID 不存在 |
| `UNKNOWN_ACTION` | 200 | `action` 未定义 |
| `INVALID_PARAM` | 200 | 参数缺失、类型错误或取值非法 |
| `ALREADY_EXISTS` | 200 | 目标文件已存在且未设置 `force` |
| `DEVICE_MODIFIED` | 200 | 有未保存修改且未设置 `force` |
| `PORT_BUSY` | 200 | 串口已被占用或已连接到其它端口 |
| `PORT_NOT_FOUND` | 200 | 指定串口不存在 |
| `SERIAL_OPEN_FAILED` | 200 | 串口打开失败 |
| `FLASH_SIZE_MISMATCH` | 200 | 文件与 Flash 容量/边界不匹配 |
| `UNSUPPORTED_CHIP` | 200 | 芯片或 eFuse 布局不受支持 |
| `INVALID_STATE` | 200 | 当前状态不允许该操作 |
| `MODAL_BLOCKED` | 200 | 操作被模态框阻塞，应用未进入自动化模式 |
| `BUSY` | 200 | 同一时刻只能执行一个写操作 |
| `TIMEOUT` | 200 | 操作超过服务端超时 |
| `CANCELLED` | 200 | 操作被取消 |
| `DISABLED` | 200 | 控制接口已禁用 |
| `INTERNAL` | 200 | 未分类内部错误 |

错误对象格式：

```json
{
  "code": "PORT_BUSY",
  "message": "Serial port COM10 is already in use.",
  "retryable": true
}
```

---

## 10. 最小调用示例

查询状态：

```http
POST /v1/commands HTTP/1.1
Host: 127.0.0.1:8765
X-FakeEsptool-Token: <token>
Content-Type: application/json; charset=utf-8

{"id":"s1","action":"get_state","params":{}}
```

连接串口并等待完成：

```http
POST /v1/commands HTTP/1.1
Host: 127.0.0.1:8765
X-FakeEsptool-Token: <token>
Content-Type: application/json; charset=utf-8

{"id":"c1","action":"connect","params":{"port":"COM10","force":true}}
```

订阅事件：

```http
GET /v1/events?after=0 HTTP/1.1
Host: 127.0.0.1:8765
X-FakeEsptool-Token: <token>
Accept: text/event-stream
```

---

## 11. 非目标

以下能力不属于本规范：

- 远程或局域网访问控制。
- 在应用内运行 AI 模型或执行 AI 生成的脚本。
- 修改 esptool SLIP 协议行为或增加私有协议命令。
- 绕过文件权限、操作系统安全边界或用户显式授权。
- 通过窗口坐标、窗口标题或模拟鼠标键盘进行操作。
