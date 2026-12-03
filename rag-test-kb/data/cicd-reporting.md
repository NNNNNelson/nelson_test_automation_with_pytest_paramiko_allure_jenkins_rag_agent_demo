# CI/CD 流水线与报告体系

> 来源：Jenkinsfile 与 CICD 流程文档整理。

## Jenkins Pipeline 阶段
1. **Verify Environment**：打印 WORKSPACE、python/uv/allure 版本，快速诊断 PATH 问题。
2. **Install Dependencies**：`uv sync --all-extras`，基于 lock 文件保证可重现构建；uv 比 pip 快数十倍，CI 构建时间敏感。
3. **Run Tests**：先清空 reports 与 allure-results（保留 history）；withCredentials 注入 SSH_USER/SSH_PWD 后执行 pytest。
4. **Publish HTML Report**：HTML Publisher 插件把 pytest-html 嵌入 Jenkins 页面。
5. **Generate Allure Report**：Allure 插件汇总 allure-results 生成仪表盘。
6. **post always**：无论构建成功失败都归档 reports/** 与 allure-results/**，保证趋势图有数据。

## 参数化构建
| 参数 | 类型 | 可选值 | 作用 |
|------|------|--------|------|
| TEST_SUITE | choice | all / smoke / integration / perf | 决定 pytest 是否加 `-m <marker>` 过滤 |
| FAIL_FAST | boolean | true / false | true 加 `--maxfail=1`，false 用 `--maxfail=9999` |
| SSH_HOST_OVERRIDE | string | IP 地址 | 非空覆盖 SSH_HOST，空回退 127.0.0.1 |

## 报告类型
| 报告 | 生成方式 | 位置 | 特点 |
|------|----------|------|------|
| pytest-html | `--html=reports/report.html --self-contained-html` | reports/report.html | 单文件快速预览，嵌入 Jenkins |
| Allure | `--alluredir=allure-results` + `allure generate` | allure-report/index.html | 结构化仪表盘、feature/story 分组、历史趋势对比 |
| 测试日志 | log_file 配置 | reports/test_run.log | 完整 INFO 级别日志，调试首选 |
| JSON 报告 | `--json-report --json-report-file=...` | reports/json/ | 结构化结果，供 AI Agent 解析失败用例与 traceback |

## Allure 分类与历史趋势处理
- categories.json 把 broken 归为产品缺陷、failed 归为测试缺陷、flaky 标记为不稳定用例。
- `--maxfail=1` 时 pytest 会停止后续测试，Allure 只为已执行用例生成 result.json；历史趋势会把未执行用例回退显示上一次状态造成假阳性。conftest 钩子扫描 session.items，为没有本次 result.json 的已收集测试补全 status=skipped 的记录，保证趋势图准确。

## 凭据安全
- SSH_HOST 是静态非敏感值，写在 environment block。
- SSH_USER/SSH_PWD 走 Jenkins Credentials + withCredentials：进入块解密注入环境变量，退出块立即清除，Console Output 自动打码。
- .env 含明文密码，不提交版本库。

## 重试机制
- pytest-rerunfailures 在同一 Stage 内做用例级重试（reruns=2，delay=1s），应对集成环境网络抖动。
- Jenkins post failure 重跑是整条流水线重执行；两者层级不同，企业中通常配合使用。
