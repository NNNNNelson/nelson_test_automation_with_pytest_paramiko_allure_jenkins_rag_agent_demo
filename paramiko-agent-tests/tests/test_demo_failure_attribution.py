import logging

import allure
import paramiko
import pytest

from constants import NONEXIST_PATH_WSL

logger = logging.getLogger(__name__)


@pytest.mark.demo_fail
@allure.feature("失败归因演示")
@allure.story("断言失败样例")
@allure.title("【演示用例】远程命令返回码断言失败（用于验证 Agent 失败归因）")
def test_demo_fail_remote_command_returncode(ssh_client: paramiko.SSHClient):
    """故意构造的稳定失败用例。

    场景：对不存在的远程路径执行 `ls`，命令实际返回非 0；用例却断言返回码为 0，
    从而稳定失败，供 AI Agent 演示失败归类、可能根因与修复方向。
    该用例仅挂 `demo_fail` marker，不参与 smoke / integration / perf 常规套件。
    """
    nonexist_path = NONEXIST_PATH_WSL
    cmd = f"ls {nonexist_path}"
    stdin, stdout, stderr = ssh_client.exec_command(cmd)
    ret_code = stdout.channel.recv_exit_status()

    logger.info("执行命令: %s", cmd)
    logger.info("返回码 returncode = %s", ret_code)
    logger.info("标准输出: %s", stdout.read().decode())
    logger.info("标准错误: %s", stderr.read().decode())

    assert ret_code == 0, (
        f"演示失败：预期远程命令成功返回 0，实际返回 {ret_code}；"
        f"路径 {nonexist_path} 不存在，ls 报错。"
    )
