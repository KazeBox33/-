# 实验复现说明

本文档给同组成员用于从零复现实验结果。

## 1. 准备环境

```bash
python3 --version
```

建议使用 Python 3.10 或更高版本。本实验不依赖第三方包。

## 2. 生成测试文件

```bash
python3 scripts/create_testdata.py
```

应输出：

```text
created data/test.txt (70 bytes)
created data/large_60mb.bin (62914560 bytes)
```

## 3. 手动验证流程

第一个终端启动服务器：

```bash
python3 src/server.py --host 127.0.0.1 --port 9000 --root data --chunk-size 65536
```

第二个终端下载小文件：

```bash
python3 src/client.py 127.0.0.1 test.txt --port 9000 --output-dir downloads/small
```

第二个终端下载大文件：

```bash
python3 src/client.py 127.0.0.1 large_60mb.bin --port 9000 --output-dir downloads/large_64k --recv-size 65536
```

第二个终端验证错误处理：

```bash
python3 src/client.py 127.0.0.1 missing.txt --port 9000 --output-dir downloads/missing
```

## 4. 自动化复现实验

```bash
python3 scripts/run_experiments.py
```

自动化脚本会生成：

```text
docs/results/experiment_summary.json
logs/client_*.log
logs/server_*.log
downloads/
```

重点查看 `docs/results/experiment_summary.json`：

- `returncode` 为 0 表示传输成功。
- `hash_match` 为 true 表示 SHA-256 校验一致。
- `elapsed_seconds` 是客户端测得的传输耗时。
- `missing_64k` 用例的 `returncode` 应为 2，表示文件不存在错误被正确处理。

## 5. 分块大小对比方法

自动化脚本包含以下大文件测试：

| 用例 | 分块大小 |
|---|---:|
| large_4k | 4KB |
| large_16k | 16KB |
| large_64k | 64KB |
| large_256k | 256KB |
| large_1m | 1MB |

在本机回环地址上，通常分块越大系统调用次数越少，耗时会整体下降，但 64KB 以后差距可能较小。

## 6. TLS/SSL 复现

生成证书：

```bash
bash scripts/generate_tls_cert.sh
```

启动服务器：

```bash
python3 src/server.py --host 127.0.0.1 --port 9001 --root data --ssl --certfile certs/server.crt --keyfile certs/server.key
```

启动客户端：

```bash
python3 src/client.py 127.0.0.1 test.txt --port 9001 --output-dir downloads/ssl --ssl --insecure
```

预期结果：客户端输出 `saved_as`、`total_bytes=70`、`sha256` 和 `elapsed`。

## 7. 报告填写提醒

`docs/report/experiment_report_template.docx` 是已整理好的报告模板，其中封面班级、姓名、学号仍需要替换为真实信息。

建议按真实分工填写：

- 客户端开发与调试。
- 服务器端开发与调试。
- 大文件测试与分块大小对比。
- TLS/SSL 可选功能测试。
- 实验报告与截图整理。
