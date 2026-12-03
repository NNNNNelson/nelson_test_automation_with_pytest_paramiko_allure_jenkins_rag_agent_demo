# 自动化测试工程概览与测试分层

> 来源：测试工程 README / 配置整理。被测对象为本机 WSL OpenSSH 服务器，测试客户端为 Windows，通过 Paramiko 完成 SSH 命令执行与 SFTP 文件传输。

## 技术栈
- 测试框架：pytest 8+，配合 pytest-html、pytest-rerunfailures、pytest-json-report
- 远程客户端：Paramiko 5.x（SSHClient / SFTPClient）
- 报告：Allure 仪表盘 + pytest-html 单文件报告
- 包管理：uv；CI：Jenkins Declarative Pipeline
- 配置管理：python-dotenv，SSH 凭据不硬编码

## 测试分层（pytest markers）
| Marker | 覆盖范围 | 用例数 | 执行时机 |
|--------|----------|--------|----------|
| smoke | 冒烟测试，仅验证 SSH 远程命令主链路可用性 | 2 | 提测、部署后必跑，快速判断主链路是否可用 |
| integration | 集成测试，覆盖 SSH 命令 + SFTP 文件上传/下载与 MD5 校验 | 4 | 按需求场景执行，nightly 全量 |
| perf | 性能基准测试，批量文件传输吞吐、平均/P95 耗时与成功率 | 2 | 版本大节点执行 |

## Fixture 设计
- `ssh_client`（session 级）：Paramiko SSHClient 单例连接，供功能测试复用。
- `sftp_client`（session 级）：基于 ssh_client 打开的 SFTPClient 单例。
- 注意：这两个 session 单例不可用于多线程并发场景。
- 性能测试自建独立 SSH 连接 fixture（`perf_ssh_connection`），不复用功能测试单例，超时参数放宽到 30s，保证连接隔离。

## 工具函数
- `local_file_md5(file_path)`：分块计算本地文件 MD5，避免大文件一次性读入内存。
- `remote_file_md5(ssh, remote_path)`：通过远程执行 `md5sum` 命令获取远程文件 MD5。
- 路径常量集中在 constants.py，提供 Windows 路径与 WSL 路径（/mnt/drive/...）互转。

## 凭据与环境
- SSH_HOST 默认 127.0.0.1；SSH_USER / SSH_PWD 从环境变量读取，Jenkins 中通过 withCredentials 注入，退出块立即清除。
- .env 不提交版本库，仓库只保留 .env.example 占位符。
