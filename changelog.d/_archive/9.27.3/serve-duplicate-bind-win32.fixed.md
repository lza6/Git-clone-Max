# 本地 API：Windows 上第二个 --serve 不再抢占同端口，按契约以退出码 2 失败
GcmApiServer.allow_reuse_address = (sys.platform != "win32")：Windows 的 SO_REUSEADDR 允许后来者绑定同一端口，导致重复启动 --serve 时两个进程同时监听（agent-quickstart 承诺的「端口占用 → 退出码 2」不成立）
@verify tests.test_g66_patch.TestHttpApiBindHardening.test_second_server_same_port_rejected（负控：allow_reuse_address=True 时二次绑定成功复现 bug）+ tests.test_g56_api_extra/write/contract、test_g69_security_fixes OK + ruff/mypy
