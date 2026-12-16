# 发布检查清单

## 适用场景
发版冻结：版本 bump → changelog 聚合 → 构建 → Release/tag → 发布后独立复验。

## 前置
`.agent/memory/tested-scope.md` 全部通过；工作区干净。

## 步骤
```bash
# 1) 质量闸
./.venv/Scripts/python.exe -m ruff check gcm
./.venv/Scripts/python.exe -m mypy gcm

# 2) 快集全量（含覆盖率门禁口径）
rm -f .coverage
QT_QPA_PLATFORM=offscreen ./.venv/Scripts/python.exe -m coverage run --source=gcm scripts/ci_run_fast.py
./.venv/Scripts/python.exe -m coverage report --include="gcm/*"

# 3) 版本单源（必须全绿）
QT_QPA_PLATFORM=offscreen ./.venv/Scripts/python.exe -m unittest   tests.test_g66_patch.TestContractVersionSingleSource   tests.test_g66_patch.TestPackagingVersionSync tests.test_g67_docs_freshness

# 4) 构建 + 健康检查
./.venv/Scripts/python.exe -m PyInstaller --noconfirm Git-clone-Max.spec
./.venv/Scripts/python.exe scripts/build_portable_zip.py
./.venv/Scripts/python.exe scripts/health_check.py --json dist/health_check.json
# 期望：version 与 __version__ 一致 · started_ok true · artifacts_exist true

# 5) 发布
./.venv/Scripts/python.exe scripts/publish_release.py --tag vX.Y.Z
```

## 验收
- Release 双产物存在且**服务端 sha256 与本地一致**（脚本会自动校验）。
- tag 指向的提交 `__version__` == tag（`git show <tag>:gcm/__init__.py`）。
- CI 三平台全绿。

## 证据要求
- 产物字节数 + sha256、API digest 比对、独立下载复验（`curl --noproxy '*' -L` → 本地 sha256 → `health_check.py`）、
  CI run id 与结论、`publish_release.py` 日志路径，全部落 `evidence/` 并写入 `docs/验证记录-<日期>.md`。
- 发布后 CI 的 `packaging` job（tag/手动触发）结论一并记录；tag run 失败不得改写成成功。

## 回滚
Immutable Releases（2026-11-30 起）下 tag 与资产发布后不可改：发错包只能 bump 补丁版重发；
tag 不重打；代码回滚用 `git revert <sha>`（不 reset、不 force push）。

## 常见坑
- 旧 exe / 旧 zip 混在一起发布 → `build_portable_zip.py --check`。
- 版本号只改 `__version__` 不改 spec/iss/pyproject → 守卫会红。
- 发布说明里混入模板维护者注 → 用 HTML 注释包裹。

## GitHub 仓库交付（commit / push / release）

1. **先确认 P0/P1 清零**：核心复审未闭环时只允许 commit/push 文档或局部 UI，**不得 tag/release**。
2. `git fetch origin` → `git status` → 确认无分叉、无未预期文件；计划文档落 `docs/plans/`，不要放根级 `计划书/`（`test_g79_repo_hygiene` 白名单会红）。
3. `git add -A` 前先看 `git status --short`：不得包含 `data/`、`dist/`、`reports/ui-*`、密钥、临时日志。
4. commit 信息写清范围 + 验证摘要；不 force push、不 amend 用户历史。
5. 只有版本 bump + `changelog build` + PyInstaller + `health_check` 全绿后，才 `tag` / `git push --tags` / `publish_release.py`。
6. 推送后记录 commit SHA、tag、CI 结论；失败先报告，不重试掩盖。

## 四层沉淀（每个交付收尾必做）

- 记忆：`icm.exe store -t context-<项目> ...`
- 知识图谱：`icm.exe memoir add-concept/refine/link ...`
- 技能：仓库 `.agent/skills/` + 用户 `.cc-switch/skills/`
- 文档：仓库 `docs/` + `docs/验收矩阵/验证记录`；需要时同步 `Desktop/编码规则/`。
