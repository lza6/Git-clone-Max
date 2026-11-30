# 原生崩溃（访问违例/SIGSEGV）留栈：crash.log
faulthandler 安装于 GUI 入口（all_threads）；与 error.log 分文件——崩溃现场直写 fd 来不及打码，故不进诊断包；qFatal 的 0xC0000409 仍由 Qt handler 留遗言
@verify tests.test_exc_dump.TestFaulthandler（真实访问违例子进程正/负例）
