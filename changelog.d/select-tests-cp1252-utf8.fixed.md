# 测试选取脚本在 cp1252 控制台打印中文不再 UnicodeEncodeError
scripts/select_tests.py 入口把 stdout/stderr reconfigure 成 UTF-8：Windows runner 的 advisory 步骤（continue-on-error）此前抛异常并丢失 run_unknown 行
@verify tests.test_g84_quality_gates.TestSelectTests.test_cp1252_console_does_not_break_cn_output（PYTHONIOENCODING=cp1252 子进程 exit 0）+ 负控：同环境直接打印中文复现 UnicodeEncodeError
