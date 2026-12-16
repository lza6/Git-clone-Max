# CI 红灯修复：winget 清单脚本在 cp1252 控制台打印中文不再崩；固定 tmp 名反证对照容忍半截 JSON

- `scripts/gen_winget_manifest.py`：stdout/stderr 强制 UTF-8（errors=backslashreplace），Windows 英文 runner（cp1252）打印中文校验结果不再 `UnicodeEncodeError` 把已通过的检查变成 exit 1
- `tests/test_g69_regressions.py::TestAtomicJsonWrite.test_control_fixed_tmp_name_loses_updates`：固定 tmp 名互撞留下半截 JSON 时按「已观察到丢失」处理，不再因 `JSONDecodeError` 把有效反证变成用例报错（macOS CI 实测）
