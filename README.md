# 计算机网络实验二：基于 Socket 的 TCP 文件传输

本仓库是《计算机网络》实验二的代码与复现实验材料。项目实现了一个基于 TCP Socket 的文件传输系统，包含服务器端、客户端、分块传输测试、错误处理测试、SHA-256 完整性校验以及可选 TLS/SSL 安全连接。

## 功能概览

- 客户端通过命令行指定服务器 IP、端口和文件名。
- 服务器端监听 TCP 端口，接收文件请求后分块发送文件。
- 支持小文件和 50MB 以上大文件传输。
- 客户端保存文件时自动添加时间戳前缀，避免覆盖同名文件。
- 服务器输出客户端 IP、端口、本次传输字节数、累计传输字节数和传输进度。
- 客户端输出新文件名、传输总字节数、SHA-256 校验值、传输耗时或错误报告。
- 支持文件不存在、连接失败、超时、校验失败等错误处理。
- 支持可选 TLS/SSL 连接。
- 提供可复现脚本，用于生成测试文件并比较不同分块大小的传输耗时。

## 仓库结构

```text
.
├── README.md
├── requirements.txt
├── data/
│   └── test.txt
├── docs/
│   ├── reproduction.md
│   ├── report/
│   │   ├── experiment_report_template.docx
│   │   └── experiment_report_template.pdf
│   └── results/
│       └── experiment_summary.json
├── scripts/
│   ├── create_testdata.py
│   ├── generate_tls_cert.sh
│   └── run_experiments.py
└── src/
    ├── client.py
    ├── protocol.py
    └── server.py
```

## 环境要求

- Python 3.10 或更高版本。
- 不需要第三方 Python 包，代码仅使用标准库。
- TLS/SSL 可选实验需要系统安装 `openssl`。

检查 Python 版本：

```bash
python3 --version
```

## 快速开始

### 1. 克隆仓库

```bash
git clone git@github.com:KazeBox33/-.git
cd -
```

如果目录名 `-` 在你的 shell 中不好进入，可以用：

```bash
cd ./-
```

### 2. 生成测试数据

仓库中只提交了小文件 `data/test.txt`，60MB 大文件需要本地生成：

```bash
python3 scripts/create_testdata.py
```

生成后会得到：

```text
data/test.txt
data/large_60mb.bin
```

### 3. 启动服务器

打开第一个终端：

```bash
python3 src/server.py --host 127.0.0.1 --port 9000 --root data --chunk-size 65536
```

预期输出：

```text
[server] listening on 127.0.0.1:9000 root=.../data chunk_size=65536 ssl=False
```

### 4. 客户端请求小文件

打开第二个终端：

```bash
python3 src/client.py 127.0.0.1 test.txt --port 9000 --output-dir downloads/small
```

成功时会看到类似输出：

```text
[client] progress=100.00% received=70/70 bytes ...
[client] saved_as=20260607_142413_765802_test.txt
[client] total_bytes=70
[client] sha256=3910b929da4161f262d5483e2effc973978e8e1e2ba2fb1405ef4f627b98f8d2
[client] elapsed=0.0019s
```

### 5. 客户端请求 60MB 大文件

```bash
python3 src/client.py 127.0.0.1 large_60mb.bin --port 9000 --output-dir downloads/large_64k --recv-size 65536
```

成功标志：

- 客户端最终显示 `received=62914560/62914560`。
- 客户端输出 `total_bytes=62914560`。
- 客户端没有输出 `checksum mismatch`。
- 服务器端输出 `completed` 和累计字节数。

### 6. 验证错误处理

```bash
python3 src/client.py 127.0.0.1 missing.txt --port 9000 --output-dir downloads/missing
```

预期输出：

```text
[client] error: file not found: missing.txt
```

## 一键复现实验矩阵

如果不想手动重启服务器和记录结果，可以直接运行：

```bash
python3 scripts/create_testdata.py
python3 scripts/run_experiments.py
```

脚本会自动测试：

- 小文件传输。
- 不存在文件错误处理。
- 60MB 文件在 4KB、16KB、64KB、256KB、1MB 分块大小下的传输。

测试结果会保存到：

```text
docs/results/experiment_summary.json
logs/
downloads/
```

其中 `logs/` 和 `downloads/` 不提交到 GitHub，用于本地复现和截图。

## TLS/SSL 可选实验

生成自签名证书：

```bash
bash scripts/generate_tls_cert.sh
```

启动 TLS 服务器：

```bash
python3 src/server.py \
  --host 127.0.0.1 \
  --port 9001 \
  --root data \
  --chunk-size 65536 \
  --ssl \
  --certfile certs/server.crt \
  --keyfile certs/server.key
```

客户端连接：

```bash
python3 src/client.py 127.0.0.1 test.txt \
  --port 9001 \
  --output-dir downloads/ssl \
  --ssl \
  --insecure
```

说明：这里使用自签名证书，因此客户端实验时加了 `--insecure` 跳过证书链校验。正式环境不应跳过证书校验。

## 应用层协议说明

TCP 是字节流协议，不能保证一次 `recv` 对应一次完整消息。为避免粘包和拆包问题，本实验设计了一个简单应用层协议：

```text
4 字节 JSON 长度（网络字节序） + UTF-8 JSON 头部 + 文件字节流
```

客户端请求：

```json
{"filename": "test.txt"}
```

服务器成功响应：

```json
{
  "ok": true,
  "filename": "test.txt",
  "size": 70,
  "sha256": "...",
  "chunk_size": 65536
}
```

服务器失败响应：

```json
{"ok": false, "error": "file not found: missing.txt"}
```

## 主要源码说明

- `src/protocol.py`
  - `send_json()`：发送带 4 字节长度前缀的 JSON 头部。
  - `recv_json()`：读取长度前缀并解析 JSON。
  - `recvall()`：循环接收指定字节数，解决 TCP 字节流拆包问题。

- `src/server.py`
  - 绑定 IP 和端口，监听客户端连接。
  - 检查请求文件是否存在，并限制路径必须在服务器根目录内。
  - 分块读取文件并发送。
  - 输出进度、本次传输字节数、累计传输文件数和累计传输字节数。

- `src/client.py`
  - 连接服务器并发送文件名请求。
  - 接收文件元信息和文件数据。
  - 用时间戳重命名保存结果。
  - 计算并校验 SHA-256。
  - 输出传输总字节数、保存文件名、校验值和耗时。

## 分工建议

可按下面方式填写实验报告封面：

- 组员 1：客户端开发、协议联调、小文件与错误处理测试。
- 组员 2：服务器端开发、大文件分块测试、TLS 测试、实验报告整理。

## 常见问题

### 端口被占用

换一个端口即可，例如 `9002`：

```bash
python3 src/server.py --host 127.0.0.1 --port 9002 --root data
python3 src/client.py 127.0.0.1 test.txt --port 9002 --output-dir downloads/small
```

### 客户端提示 file not found

确认服务器启动时的 `--root` 指向包含目标文件的目录。例如目标文件在 `data/large_60mb.bin`，服务器就应该使用：

```bash
--root data
```

### 下载结果在哪里

客户端由 `--output-dir` 指定保存目录。文件名会自动加时间戳，例如：

```text
downloads/small/20260607_142413_765802_test.txt
```

### 为什么 60MB 文件不提交到 GitHub

大文件可以由脚本稳定生成，直接提交会让仓库变大。复现实验时运行：

```bash
python3 scripts/create_testdata.py
```

即可得到一致大小和一致内容的测试文件。
