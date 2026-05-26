# MAINTENANCE.md — Paper B 实验追踪

## 当前状态：设计定稿，准备 Phase 1A

- **设计文档**: `EXPERIMENT_DESIGN_PAPER_B.md` — 竞争假设框架 + 逐级判别树
- **Phase 1A 脚本**: `src_enterprise/phase1_probe.py` — 已就绪
- **数据**: 5 个文件已下载 `D:/download_browser/`
- **下一步**: `python src_enterprise/phase1_probe.py --max-rows 1000000`
- **决策门**: Phase 1A 确认字段语义后再跑 Phase 1B full-scan

### 历史

| 时间 | 步骤 | 关键结果 |
|------|------|---------|
| 2026-05-27 | 设计收敛 | 竞争假设框架, 二部图定义, P0 范围确认 |
