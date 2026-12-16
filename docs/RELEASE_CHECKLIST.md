# Release 发布清单

> G29-7 · 每个版本发布前按顺序走查，全部勾选才能宣称发布闭环。
> 证据登记写入 `docs/验证记录-<日期>.md`（命令 + 真实输出摘要）。
>
> ⚠️ **不要只看本清单的正向勾选**：发布前必须实际打开 GitHub Actions 看三平台结论。**不得**以本清单全勾为据宣称「CI 绿」——
> 发布前请实际打开 GitHub Actions 看三平台结论。

## 0. 前置

> **Immutable Releases 已开启（b1j，2026-11-30）**：发布后的 tag 与资产**不可修改**，
> 自动生成 release attestation。资产有错只能 **bump 补丁版重发，不能替换**——
> 发布前务必本地跑完 health_check 并核对 sha256，发错包的成本是一个新版本。

- [ ] `python -m unittest discover -s tests` → 全绿（记录 Ran N tests OK）
- [ ] `python -m coverage run --source=gcm scripts/ci_run_fast.py && python -m coverage report`
      → 快集 TOTAL ≥ 门禁（Windows 81 / POSIX 80，见 `.github/workflows/ci.yml` 的 `COVERAGE_FAIL_UNDER`）
- [ ] `git status` 无未登记改动；无硬编码密钥；`gcm/util/redact.py` 回归通过（token 三态打码）
- [ ] `python -m unittest tests.test_g66_patch` → 守卫全绿（版本单源 / 打包版本同步 / 子进程解码 /
      时间炸弹 / HTTP 回环 / 钩子注入 / 跨线程 Qt 控件；**用例数不写死在本文件**，避免文档漂移）
- [ ] `python -m unittest tests.test_g67_docs_freshness` → 文档版本与路径新鲜度守卫绿

## 1. 版本与打包

> **构建前必须先关闭正在运行的应用**（G66 实测坑）：
> `dist\Git-clone-Max.exe` 正在运行时，PyInstaller 覆盖会失败并报
> `PermissionError: [WinError 5] 拒绝访问: ...\dist\Git-clone-Max.exe`
> （同理：`scripts/health_check.py` 会拉起 exe 做存活验证，跑完后可能留下
> 托盘实例，下次构建就会被它挡住）。构建前先确认：
> ```bash
> tasklist /FI "IMAGENAME eq Git-clone-Max.exe"      # 应无输出
> ```
> 有残留则 `taskkill /PID <pid> /F`（应用空闲时安全；有进行中任务时它会落
> progress.json，可用 G52-2 续跑找回）。


- [ ] `gcm/__init__.py`：`__version__` bump（**changelog 不要再手改这个文件**）
- [ ] `python scripts/changelog.py check` → `[OK]`（碎片格式与版本一致性）
- [ ] `python scripts/changelog.py build --version <X.Y.Z>` → 把 `changelog.d/` 里的碎片
      聚合成一条写入 `gcm/_changelog_data.py`，并把碎片归档到 `changelog.d/_archive/<版本>/`
- [ ] `gcm/_changelog_data.py`：确认顶部新增条目的版本号与 `__version__` 一致
- [ ] `docs/验证记录-<日期>.md`：新增版本节登记（条目 | 实现要点 | 验证命令与输出摘要 | 覆盖率证据）
- [ ] `python -m PyInstaller Git-clone-Max.spec`（onefile 主产物）
- [ ] `python scripts/build_portable_zip.py`（生成/刷新便携版 zip；**必须在 PyInstaller 之后跑**）
- [ ] `python scripts/build_portable_zip.py --check` → `[OK]`（拦住「新 exe + 旧 zip」）
- [ ] 产物 sha256 记录（本地）
- [ ] `python scripts/health_check.py --json dist/health_check.json` → 7 项全 `[OK]`
      （产物存在 / exe+zip sha256 / 版本一致〔读 CArchive〕/ 离屏启动到建库〔看 `smoke_ms`；60s 只是等待上限〕）
- [ ] **G80-B3 起**：推送 `v*` tag（或手动 `workflow_dispatch`）后 CI 会跑 `packaging` job（windows-latest）做同样的事；
      本地这一步仍要跑一遍 —— CI 绿只证明"那台 runner 上能起来"，而你手上这个 exe 是刚构建的。
      两者不一致时以**本地**为准（杀软/代理/路径差异是本项目历史上最常见的假绿来源）。

## 1b. UI 截图审计（G75 视觉系统；C3 / Rev19 起纳入）

- [ ] `QT_QPA_PLATFORM=offscreen python scripts/ui_screenshot_audit.py reports/ui-<版本号>`
      → 40 张全出（4 主题 × 5 尺寸 = 20 + 页签/小屏/主题复查 9 + 对话框 11）；退出码 0
- [ ] 与上一版基线做像素比对：`python scripts/pixel_diff.py <旧目录> <新目录>` → `ok: True`
      （非视觉轮次允许逐张目检替代；视觉改动轮必须比对并在验证记录登记差异清单）
- [ ] 人工目检四主题下：无对比度不足 / 控件裁切 / tofu（✓✕⚠⊘ 字符）

## 1c. 真机人工验收（非阻塞）

> Rev21 P21-2：硬件依赖的人工项不阻塞发布，但**必须在每次发布时可见**，
> 不允许悬置到「没人记得为什么还开着」。以下各项保持 beads 开放，发布时逐项确认状态未变。

- [ ] 确认 beads `13k`（拔屏/贴靠/多显示器真机组）：已知未实测项不变，
      替代 E2E 证据在档（`evidence/rev20-hardware-acceptance.json`），本次发布不新增真机结论
- [ ] 确认 beads `cuz`（撤销链路真人点击 / NVDA 读屏器 / 触摸屏 44px）：同上，
      替代证据（`evidence/rev20-prune-undo-e2e.json`）未过期
- [ ] 确认 beads `5vj.3`（GUI 文件校验后台化剩余真机 soak）：自动化部分已交付
      （`test_g80_verify_file` 17 例 + ui-click 25 项 + 64MB 后台哈希停顿 14.3ms），
      真机 soak 与 `13k`/`cuz` 同批，不阻塞发布
- [ ] 确认 beads `y94`（许可证合规：MIT 声明 vs PyQt6 GPLv3/商业双授权）决策状态未变：
      影响每个 Release 的分发合规表述，未拍板前不得对外宣称许可证结论
- [ ] 若本轮改动**恰好在**上述区域（窗口布局 / 撤销链路 / 无障碍 / 文件校验线程化），豁免不成立：
      必须补一次对应真机验收并在验证记录登记，否则不得发布

**豁免口径**：各项均为「人工真机操作」或「用户决策」性质，自动化无法等价覆盖；本清单只要求
「状态可见 + 改动未触及则豁免」，不要求每次发布重测。

## 2. 冒烟

- [ ] 双击/命令行启动 exe（或 from source `python -m gcm`）→ 主窗口正常、托盘正常
- [ ] 下载中心：粘贴地址 → 开始 → 完成 → 状态正确回落
- [ ] 管理页：导入/更新/删除/备份 任一走查
- [ ] G71 新入口：设置页「🧾 事件流」可打开并显示批次/任务事件；「重试队列」可打开
- [ ] G71 本地 API：设置页开启「本地 API / 事件流」→ `curl -N http://127.0.0.1:8765/api/events` 有 `retry:`/连接帧；关闭设置后端口释放
- [ ] G71 诊断包：下载中心「诊断包」/ 诊断对话框导出 zip，解压含 `manifest.json`/`events.jsonl`，且不含明文 token
- [ ] 关闭 → `tasklist` 无残留 `Git-clone-Max.exe` / `python -m gcm`（G21-4）

## 3. 发布

- [ ] 提交并推送 `main` 后打 tag 并推送：`git tag vX.Y.Z && git push origin vX.Y.Z`
      （tag 必须指向已推送的发布 commit；CI 的 `packaging` job 由这次 tag push 触发）
- [ ] `python scripts/publish_release.py --dry-run` → 校验通过（产物存在、远端状态、sha256 一致）
- [ ] 本地产物 sha256 与 Release body 中公布的 sha256 一致
- [ ] `python scripts/publish_release.py --tag vX.Y.Z`（或默认 tag）→ 上传 + 服务端下载校验 OK
- [ ] Release 页面核对：附件名、tag、body、sha256 行

## 4. 复验

- [ ] 从 Release 独立下载 exe，sha256 与本地产物一致
- [ ] 下载产物真实启动冒烟 OK
- [ ] tag 已推送：`git ls-remote --tags origin | grep vX.Y.Z`

---

*首个 v7 版本发布时按本清单走查并登记。*
