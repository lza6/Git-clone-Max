# 新增功能（含 UI）

## 适用场景
加一个用户可见的功能。

## 前置读取
`.agent/memory/decisions.md`（为什么这样做）· `change-index.md` · `docs/architecture.md` · `docs/code-gems.md`

## 步骤
1. **先确认它真的不存在**：`grep -rn "<关键名>" gcm/ tests/`。
   只在 tests 里出现 = 虚伪实现。
2. **定层级**：纯逻辑落 `gcm/app/`，持久化落 `gcm/db/`，UI 落 `gcm/ui/`（**新逻辑独立模块**）。
3. **接线两侧**（设置类功能）：
   - 写入侧：UI 控件 + `connect` 到处理函数；
   - 消费侧：真的有模块读它并改变行为。
4. **信号连接用绑定方法，不要 `lambda` 捕获 self**（会成 Qt 引用环 → 段错误）。
5. **模态弹窗必须过 `_can_show_modal()`**（不可见窗口 `exec()` 会永久阻塞）。
6. **i18n**：新文案走 `tr()`，键同时进 `zh.py` / `en.py`。
7. 测试：真实构造对象断言行为（不是只 grep 源码）；补永久守卫。

## 验收
```bash
python -m unittest <对应测试>
python -m unittest tests.test_g69_regressions      # 接线/生命周期守卫
python -m ruff check gcm && python -m mypy gcm
```
- 真实构造一次 UI，断言控件存在 + 操作后**状态真的变了**（不是只有字段赋值）。

## 证据要求
- 定向测试命令与输出摘要、UI 真点击/截图结果、持久化落盘位置的证据路径写入验证记录或 `evidence/<task_id>.json`。
- 改了行为同步 README / changelog 碎片 / `docs/验证记录-*`；未跑的真机项标「待验证」。

## 回滚
- 代码回滚：`git revert <sha>`；新增设置字段靠 `_DEFAULTS` 过滤未知键保证旧 `settings.json` 可读，持久化格式变更必须能读旧数据。
- 涉及不可逆用户数据（迁移/清理）的改动必须带备份点与还原命令，并在 `audit-history.md` 留痕。

## 常见坑
- 功能写了但没入口 / 入口存在但后端没消费 → 见 `decisions.md` D-04。
- 设置项只写不读或只读不写 → 有守卫 `test_settings_ui_has_entry_for_previously_unreachable_fields`。
- `hasattr(obj, "方法名")` 把拼错静默降级成「功能不存在」（`count_repos` 事件）。

## G71 参考实现（可观测性 / 持久化）
- 任何长流程/状态变化：发布 `EventBus` 事件（`app/event_bus.py`），不要只加 UI 信号。
- 任何 JSON 持久化：走 `util/atomic_io.write_text_atomic`（唯一 tmp + fsync + 退避）。
- 错误：用 `app/errors.classify_error` 判 `retryable`，不要在 UI 再写关键字表。
- 验收：功能定向测试 + `tests.test_g71_event_stream`（事件/SSE/原子写/诊断包/状态机）。

## G72 加固约定
- 日志一律走 `applog.info/warn/error`（Formatter 层已 redact）；不要直接写 app.log。
- JS/JSON 原子写用 `util/atomic_io.write_text_atomic`；zip/二进制用
  `tempfile.mkstemp` + `replace_with_retry`。
- SSE 客户端重连优先 `Last-Event-ID`；服务端并发上限 16、写超时 30s。
- 重试退避带 50%–100% jitter；单 tick 上限 50；测试精确时间注入 `jitter=lambda d: d`。

## G73 DLQ 约定
- 永久失败任务进入 `dropped` 审计；重新入队用 `RetryQueue.requeue_dropped(key)`，
  attempts 重置为 0，保留 folder/ref。
- UI 在 `ui/retry_panel` 的「显示已放弃」视图操作；不提供批量 redrive。

## 铁律补充（v9.12.0 实测）

1. **一个映射只留一处**：新增设置项时，`settings → 消费方` 的映射只允许存在于
   `ui/engine_factory.build_sync_engine`（引擎类）或对应的单一工厂里。
   `MainWindow.__init__` 曾经手写第二份参数表，慢慢漂移 —— 结果是「改设置重启后界面回填正确、
   引擎仍读默认值」。**发现第二份就删掉它**，不要"顺手两边都补一下"。
2. **新参数必须有生效断言**：`Xxx(arg=非默认值)` → `assert obj.attr == 非默认值`。
   没有这条，参数随时会被后人在同一函数里覆盖掉而无人发现。
3. **UI 入口三段 + 重启一段**：控件 → 保存回调 → 落盘 → **新建实例后消费方仍是新值**。
   只测前三段会漏掉启动期接线（这是本项目真机上抓到过的缺陷）。

