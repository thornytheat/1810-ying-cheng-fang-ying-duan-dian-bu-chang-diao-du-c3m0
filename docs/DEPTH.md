# 深度登记 · AI/ML

## 功能模块

| 模块 ID | 职责 | 算法与约束 | 核心实现 | 独立测试 |
| --- | --- | --- | --- | --- |
| M1 | show_interruption · 单据规范校验、同版冲突隔离和来源对账 | 放映故障处理单 | `src/screeninterval/show_interruption/service.py` | `tests/test_show_interruption.py` |
| M2 | booth_history · 按收件与标签成熟时点分别回放三套时间窗 | 放映故障处理单 | `src/screeninterval/booth_history/service.py` | `tests/test_booth_history.py` |
| M3 | playback_features · 按工艺派生指标、锁定训练窗口尺度和异常边界 | 放映故障处理单 | `src/screeninterval/playback_features/service.py` | `tests/test_playback_features.py` |
| M4 | recovery_curve · 训练主模型、逐单推断并留存可追溯参数 | 放映故障处理单 | `src/screeninterval/recovery_curve/service.py` | `tests/test_recovery_curve.py` |
| M5 | cinema_replay · 使用独立校准与留出窗，报告区间覆盖和历史基线 | 放映故障处理单 | `src/screeninterval/cinema_replay/service.py` | `tests/test_cinema_replay.py` |
| M6 | multiplex_shift · 按历史分桶和工位构成报告分布变化 | 放映故障处理单 | `src/screeninterval/multiplex_shift/service.py` | `tests/test_multiplex_shift.py` |
| M7 | encore_plan · 按多条状态约束和可用容量形成处置单 | 放映故障处理单 | `src/screeninterval/encore_plan/service.py` | `tests/test_encore_plan.py` |
| M8 | projection_reports · 原子签发、并发拦截和 CSV 守恒导出 | 放映故障处理单 | `src/screeninterval/projection_reports/service.py` | `tests/test_projection_reports.py` |

## 陷阱登记

| TRAP | 输入情况 | 设计 | 实现 | 测试锚点 |
| --- | --- | --- | --- | --- |
| TRAP-14 | 同修订版本冲突 | 显式边界验证与可定位回执 | `src/screeninterval/show_interruption/service.py` | `tests/test_show_interruption.py::test_revision_collision_quarantines_both` |
| TRAP-19 | 异常证据优先于容量条件 | 显式边界验证与可定位回执 | `src/screeninterval/encore_plan/service.py` | `tests/test_encore_plan.py::test_rule_order_is_explicit_when_failures_overlap` |
| TRAP-23 | 迟到记录只有收件后才可见 | 显式边界验证与可定位回执 | `src/screeninterval/booth_history/service.py` | `tests/test_booth_history.py::test_event_and_receipt_must_both_be_visible` |
| TRAP-24 | 分配总量与剩余容量守恒 | 显式边界验证与可定位回执 | `src/screeninterval/encore_plan/service.py` | `tests/test_encore_plan.py::test_default_reservation_reconciles` |
| TRAP-32 | 恒定观测列稳健缩放 | 显式边界验证与可定位回执 | `src/screeninterval/playback_features/service.py` | `tests/test_playback_features.py::test_zero_spread_is_well_defined` |
| TRAP-42 | 未来修订隔离 | 显式边界验证与可定位回执 | `src/screeninterval/booth_history/service.py` | `tests/test_booth_history.py::test_future_correction_cannot_reach_training` |
| TRAP-43 | 空正例平均精确率 | 显式边界验证与可定位回执 | `src/screeninterval/cinema_replay/service.py` | `tests/test_cinema_replay.py::test_class_prior_never_explodes` |
| TRAP-44 | 分布外警戒转人工 | 显式边界验证与可定位回执 | `src/screeninterval/playback_features/service.py` | `tests/test_playback_features.py::test_ood_can_veto_a_high_point_forecast` |
| TRAP-53 | 逐笔与批量推断一致 | 显式边界验证与可定位回执 | `src/screeninterval/recovery_curve/service.py` | `tests/test_recovery_curve.py::test_batch_and_singleton_agree` |
| TRAP-54 | 上游变化更新预览指纹 | 显式边界验证与可定位回执 | `src/screeninterval/projection_reports/service.py` | `tests/test_projection_reports.py::test_changed_input_rejects_old_preview` |
| TRAP-55 | 分区样本少时区间不稳又不得照搬全场 | 本区八成位半宽，样本不足回落全场并待复核 | `src/screeninterval/cinema_replay/calibration.py` | `tests/test_cinema_replay.py::test_area_interval_narrower_than_global_when_area_tight` |
| TRAP-56 | 本区惯有长停映需纳入区间 | 截尾下界抬升本区半宽 | `src/screeninterval/cinema_replay/calibration.py` | `tests/test_cinema_replay.py::test_area_interval_widens_for_habitual_long_stoppage` |
| TRAP-57 | 未恢复单的留出复核 | 超过区间上限计漏掉，其余记未知 | `src/screeninterval/cinema_replay/service.py` | `tests/test_cinema_replay.py::test_holdout_censored_beyond_upper_is_missed` |

## 对账与不变量规则

- 备用厅可用分钟 = 已预留量 + 剩余量。
- 预览绑定输入数据、建模结果和容量参数。签发凭当前版本比较并返回可回放快照。
- 原始交付数量等于接收笔数和隔离笔数之和。
- 分区区间覆盖 = 覆盖 ÷（覆盖 + 漏掉）；未恢复且未越上限的单不计入分母。
- 校准只用校准截止前入账的修订，截止后修订不得参与。
