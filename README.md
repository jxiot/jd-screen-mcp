# jd-screen-mcp · 京东中控屏 MCP 服务接入指南

京东中控屏（智能家居网关）在局域网内提供一个 MCP（Model Context Protocol）服务，Agent 连上后即可查询房间/设备状态并控制全屋设备。本文面向要接入这个服务的 Agent / MCP 客户端。

- 入口地址：`http://{中控屏IP}:8080/mcp`
- 承载方式：Streamable HTTP（JSON-RPC 2.0 over HTTP POST），无会话
- 协议版本：`2025-03-26`（也接受协商 `2024-11-05`）
- 服务发现：mDNS `_mcp._tcp.`

## 服务发现

中控屏通过 mDNS 宣告 `_mcp._tcp` 服务，客户端发现后用 TXT 记录拼接入口地址：

| TXT 字段        | 值                | 用途                                      |
| --------------- | ----------------- | ----------------------------------------- |
| `path`          | `/mcp`            | 入口路径，拼成 `http://{ip}:{port}{path}` |
| `transport`     | `streamable-http` | 承载方式                                  |
| `pv`            | `2025-03-26`      | MCP 协议版本                              |
| `did` / `model` | 设备标识 / 机型   | 区分多台中控屏                            |

验证示例：

```bash
# macOS
dns-sd -B _mcp._tcp
dns-sd -L <实例名> _mcp._tcp

# Linux
avahi-browse -r _mcp._tcp
```

也可以不经发现直接连 `http://{ip}:8080/mcp`。

## 传输约定

- 只接受 `POST`（`Content-Type: application/json`），body 为单个 JSON-RPC 2.0 请求；`GET`/`DELETE` 返回 405（不支持 SSE 下行推送）
- **无会话**：不返回 `Mcp-Session-Id`，每个请求独立应答，无需维持连接
- 通知类消息（无 `id`，如 `notifications/initialized`）返回 HTTP 202，无 body
- 所有应答都是 HTTP 200 + JSON-RPC 信封

## JSON-RPC 方法

| 方法                        | 说明                                                                                                                              |
| --------------------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| `initialize`                | 握手。返回 `protocolVersion`、`capabilities`、`serverInfo`、`instructions`（使用规则已注入，LLM 客户端无需在 system prompt 重复） |
| `notifications/initialized` | 握手确认（通知）                                                                                                                  |
| `tools/list`                | 列出工具                                                                                                                          |
| `tools/call`                | 调用工具                                                                                                                          |
| `ping`                      | 心跳                                                                                                                              |

调试面：`tools/list` / `tools/call` 的 params 里加 `"_meta": {"profile": "admin"}` 可额外看到 `device_cap` 工具。

## 工具

默认 4 个工具。工具的返回全部是 `content[0].text` 里的**中文 JSON 文本**，属性名、操作名、枚举值均为中文（如 开关: 开/关）。

### `list_rooms` — 列出房间

入参：无。

```json
[{ "房间ID": 1, "房间名": "客厅", "设备数": 5 }]
```

### `list_devices` — 列出设备

| 参数     | 类型    | 说明                     |
| -------- | ------- | ------------------------ |
| `房间`   | string  | 按房间过滤（名称或 ID）  |
| `类型`   | string  | 按类型过滤（如「灯」）   |
| `在线`   | boolean | 只看在线/离线            |
| `含操作` | boolean | 附加每类设备支持的操作名 |

```json
[{ "设备ID": "did-xxx", "名称": "客厅吸顶灯", "房间": "客厅", "类型": "灯", "在线": true }]
```

### `room_snapshot` — 读房间状态

| 参数     | 类型    | 必填 | 说明             |
| -------- | ------- | ---- | ---------------- |
| `房间`   | string  | 是   | 房间名或 ID      |
| `设备`   | string  | 否   | 只看某一台       |
| `含网关` | boolean | 否   | 是否包含网关设备 |

```json
{
  "房间名": "客厅",
  "设备": [
    { "设备ID": "did-xxx", "名称": "客厅吸顶灯", "类型": "灯", "在线": true,
      "状态": { "开关": "开", "亮度": 80, "色温": 4000 } }
  ]
}
```

### `control` — 控制设备

**控制设备的唯一入口**，一次完成 `{设备, 操作, 参数}`：

| 参数   | 类型    | 必填   | 说明                              |
| ------ | ------- | ------ | --------------------------------- |
| `设备` | string  | 是     | 设备 ID / 名称 / 类型（如「灯」） |
| `操作` | string  | 是     | 中文操作名，如「开灯」「调亮」    |
| `参数` | object  | 视操作 | 操作参数，如 `{"幅度": 10}`       |
| `房间` | string  | 否     | 收窄寻址范围                      |
| `全部` | boolean | 否     | 多台命中时全部执行                |

要点：

- **设备寻址**：设备 ID 精确 → 名称 → 类型 → 模糊。多台命中且未传 `全部:true` 时不会执行，而是返回候选列表，此时改用设备 ID 或「房间+名称」重试。
- **相对调节**：调高/调低类操作直接给参数（如「调亮」+`{"幅度":10}`），服务端基于当前值计算并夹到合法范围，**不需要先读状态**。
- **确认成功**：只有返回 `"成功": true` 才算成功；成功返回里带每台设备的「变更」。

```json
{ "成功": true, "结果": [{ "设备ID": "did-xxx", "名称": "客厅吸顶灯", "操作": "调亮", "变更": { "亮度": { "原值": 80, "新值": 90 } } }] }
```

### `device_cap` — 查设备能力（仅 admin profile）

默认不需要调用；仅在用户明确询问设备能力或 control 反复失败时使用。设备参数必须唯一（多台命中会报错，改用设备 ID）。

默认返回一句话摘要，如：

```
灯｜可写：开关(开/关)、亮度(1-100%)、色温(2700-6500K)｜操作：开灯/关灯/调亮
```

传 `"full": true` 可拿到 siid/piid 级原始能力（调试用）。

## 错误处理

两类失败：

1. **协议错误**：JSON-RPC `error` 对象（-32700 解析失败 / -32600 请求非法 / -32601 方法不存在 / -32602 参数非法）。
2. **业务失败**：HTTP 200 + `isError: true`，`content[0].text` 为中文 JSON，带错误码和**可纠错字段**：

```json
{ "成功": false, "错误码": "OPERATION_NOT_FOUND", "原因": "操作「调色」不存在", "可用操作": ["开灯", "关灯", "调亮", "调暗"] }
```

| 错误码                | 含义                       | Agent 应对                      |
| --------------------- | -------------------------- | ------------------------------- |
| `INVALID_ARGUMENT`    | 缺必填参数 / 参数结构非法  | 按 `允许字段`、`缺少` 补齐重试  |
| `UNSUPPORTED`         | 该设备不支持此操作         | 不要重试，告知用户              |
| `OPERATION_NOT_FOUND` | 操作名不存在               | 从 `可用操作` 里选              |
| `MISSING_SLOT`        | 缺操作参数                 | 按 `缺少`、`允许参数` 补齐      |
| `UNKNOWN_SLOT`        | 传了不接受的参数           | 按 `允许参数` 修正              |
| `INVALID_VALUE`       | 值不在枚举/范围            | 按 `允许` 修正后重试            |
| `STATE_UNAVAILABLE`   | 读不到当前值（相对调节时） | 稍后重试或改用绝对操作          |
| `DEVICE_AMBIGUOUS`    | 设备不唯一                 | 从 `候选` 里选设备 ID 或加 房间 |
| `ROOM_NOT_FOUND`      | 房间不存在                 | 从 `现有房间` 里选              |
| `PARTIAL_FAILED`      | 多设备部分失败             | 看 `失败` 数组逐台处理          |

错误信息已按「可直接纠正」设计：优先取错误响应里的提示字段修正参数重试，而不是盲目重发同一请求。

## 推荐调用流程

1. `initialize` → `notifications/initialized`
2. `list_rooms` 拿到房间 → `room_snapshot`（或 `list_devices`）确认设备与当前状态
3. `control` 下发操作，按 `"成功": true` 确认；失败时按错误码提示纠正
4. 需要时可再 `room_snapshot` 验证状态已生效

## 完整示例

```bash
IP=192.168.1.100

# 握手
curl -s http://$IP:8080/mcp -H 'Content-Type: application/json' -d '{
  "jsonrpc": "2.0", "id": 1, "method": "initialize",
  "params": { "protocolVersion": "2025-03-26", "capabilities": {},
              "clientInfo": { "name": "demo", "version": "1.0" } }
}'

# 握手确认（通知，返回 202）
curl -s -o /dev/null http://$IP:8080/mcp -H 'Content-Type: application/json' -d '{
  "jsonrpc": "2.0", "method": "notifications/initialized"
}'

# 读客厅状态
curl -s http://$IP:8080/mcp -H 'Content-Type: application/json' -d '{
  "jsonrpc": "2.0", "id": 2, "method": "tools/call",
  "params": { "name": "room_snapshot", "arguments": { "房间": "客厅" } }
}'

# 开客厅的灯
curl -s http://$IP:8080/mcp -H 'Content-Type: application/json' -d '{
  "jsonrpc": "2.0", "id": 3, "method": "tools/call",
  "params": { "name": "control",
              "arguments": { "房间": "客厅", "设备": "吸顶灯", "操作": "开灯" } }
}'

# 调亮 10（相对调节，不需要先读状态）
curl -s http://$IP:8080/mcp -H 'Content-Type: application/json' -d '{
  "jsonrpc": "2.0", "id": 4, "method": "tools/call",
  "params": { "name": "control",
              "arguments": { "房间": "客厅", "设备": "吸顶灯", "操作": "调亮", "参数": { "幅度": 10 } } }
}'
```

## 与标准 MCP 客户端的兼容性

- 只提供 `tools` 能力，无 `resources` / `prompts`
- 无 SSE 下行（`GET /mcp` 返回 405），以无状态请求-应答方式接入
- 无会话 ID，客户端 SDK 的 session 相关选项可忽略
