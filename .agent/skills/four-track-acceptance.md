# 四轨验收 SOP（UI 截图 / 真实调用 / 真实 E2E / 独立复审）

> 来源：v9.20.0（Rev17）四轨验收实战（2026-11-14）。全局 skill `four-track-acceptance`
> 是通用版；本文件是**本项目落地版**（脚本路径、既有轨道、踩过的坑）。

## 什么时候用

发布前（publish_release 之前）、大批次收口后、用户点名「四类验收」时。

## 四轨与本项目脚本

| 轨 | 做法 | 证据落点 |
|----|------|---------|
| UI 截图 | `scripts/ui_screenshot_audit.py <out_dir>`（34 张：4 主题×5 尺寸+8 对话框）+ **Rev17 面逐按钮真点**（QTest 真点击断言可观察结果，不是只截图） | `reports/ui-<ver>-audit/` |
| 真实调用 | `scripts/realcalls_rev17.py`（MCP stdio 三跳+preview_id）+ CLI 退出码矩阵（0/1/2/3） | `evidence/realcalls-*.json` |
| 真实 E2E | `scripts/e2e_smoke.py` + 快集九轮 + `dist` exe 隔离真克隆 + 真下载（字节数+文件签名双验证） | `evidence/rev17-fast.json` |
| 独立复审 | `claude -p --tools "" --effort low < prompt文件`（四域拆分，**stdin 文件重定向不用管道**） | `evidence/code-review-*.md` |

## 踩过的坑（每条都真实发生）

1. **复审 diff 快照可能旧于工作区** → 5 项假阳性；复审前先 `git status` 确认快照点。
2. **except OSError 放前面会吞掉子类分支**（URLError/HTTPError/TimeoutError/
   RemoteDisconnected 都是 OSError 子类）→ 网络重试变死代码。守卫：
   AST 顺序断言（test_rev17_release_fetch.TestReviewFixes）。
3. **302 跨 host 重定向复制 Authorization** → `_SafeRedirect` 剥离（G69-21 同款）。
4. **字符符号字形缺失**（▸ U+25B8 雅黑无字形）→ D22 禁令涵盖所有字符符号，
   不止 ✓✕⚠⊘；icon 替代方案要验证 sizeHint 高度变化（DownArrow +3px 裁切案例）。
5. **证据文件必须是合法 JSON**：把打印文本当证据落盘 = 假证据（realcalls-cli-matrix
   曾混入 heredoc 打印）。
6. **windows 控制台 GBK**：subprocess 显式 `encoding="utf-8"`；PYTHONIOENCODING=utf-8。
7. **真下载产物不进库**：`release-downloads/` 已 gitignore（模式化 `reports/ui-*` 同理）。
8. **`.part` 会被误判成“已下载”**：断流时产品返回 rc=1 但留下 `.part`，验收脚本只看
   `rglob` 文件列表就会假绿。只认非 `.part` 文件，并校验完整字节数/签名。
9. **Release 资产在代理下会截断**：本机 10808 对 `objects.githubusercontent.com`
   多次停在 5–13MB。独立复验用 `curl -C -` 循环续传到目标字节数再比 sha256；
   或先读 Release API `asset.digest` 做服务端比对。E2E 可对 GitHub 域设 `NO_PROXY` 直连。
10. **复审进程活着 ≠ 复审完成**：后台超时会留下 0 字节输出；完成判据是文件非空且含
   明确 Verdict，`claude -p` 用 stdin 文件重定向 + 足够超时。

11. **CI 上「静默退出、无 traceback、faulthandler 也没输出」优先按原生 abort / qFatal 处理**（2026-12-16 实测）：
    Qt 在 Windows 无控制台（CI 重定向管道）时把 qWarning/qFatal 写进 OutputDebugString，qFatal abort 后日志空无一字
    → `ci_run_fast.py` 设 `QT_FORCE_STDERR_LOGGING=1` 强制 stderr（本地 `qFatal` 复现：不加变量看不到消息，加了能看到）。
    另：PyQt6 6.11 在无自定义 `sys.excepthook` 时遇到槽内未捕获异常会静默终止进程（本地 exit 127 / windows runner 报 exit 1）——
    装一层打印 `sys.excepthook` 后 PyQt 会走它并继续。先让日志可见，再谈根因；不删测试、不跳测试。
12. **Windows runner 是 cp1252 控制台**：任何会在 CI 打印中文的脚本（不止 `cli.py`）入口都要
    `sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")`，否则校验通过后打印 `[OK] …中文…` 时
    `UnicodeEncodeError` 把绿灯变红灯（v9.27.2 tag 的 packaging 实测：所有检查都过了，死在一行 print）。
13. **Immutable Releases 下，已发布 tag 的 CI 红不可回溯**：tag 指向的旧 commit 没有修复，`gh run rerun` 也救不了；
    packaging job 的修复验证改在 main 上 `gh workflow_dispatch`（或下一次 main push），并把 tag run 的失败原因写进
    `docs/验证记录-*.md` 与 `known-issues.md`。别为了绿去挪 tag / 改资产。
14. **反证对照测试（negative control）的断言要容忍竞态的每一种表现**：固定 tmp 名互撞除了丢更新，还可能留下半截 JSON；
    `json.loads` 的 `JSONDecodeError` 本身也是「已观察到数据损坏」，要按丢失处理，否则 macOS CI 会把有效反证报成用例错误。

## 汇总

四轨全 PASS → `evidence/acceptance-<rev>.json`（含 findings_fixed 与
false_positives_rebutted 两个清单——**驳回也要留证据**，防止下轮复审重复报）。
