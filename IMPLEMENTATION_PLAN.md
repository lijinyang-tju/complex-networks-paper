# 复杂网络课程论文 — 实施计划

## 论文标题

> 网络攻击流量图的复杂网络结构特性：多尺度静态分析与时序动力学

## 目标期刊

SCI 二区：Information Sciences / Expert Systems with Applications / Computers & Security

---

## Phase 1：环境搭建与数据管线（第 1-2 周）

### 1.1 项目初始化
- [ ] 创建项目目录 `complex-networks-paper/`
- [ ] `pip install networkx graph-tool powerlaw python-louvain scikit-learn matplotlib seaborn pandas numpy`
- [ ] 建立目录结构：`data/` `src/` `notebooks/` `results/figures/` `paper/`

### 1.2 数据集获取
- [ ] CIC-IDS2017：已下载（`nids_mixed_cnn_xgb/data/`），直接复用
- [ ] UNSW-NB15：已下载，直接复用
- [ ] CIC-IDS2018：评估是否必要（如果 CIC-IDS2017 + UNSW 已经够，可以砍掉以节省时间）

### 1.3 流量图构建（`src/graph_builder.py`）
- [ ] IP-IP 有向图：源 IP → 目的 IP，边权重 = 流数量，边特征 = [包数, 字节数, 持续时间]
- [ ] Flow 边特征图（line graph 转换）
- [ ] IP-Port 二部图
- [ ] 按标签拆分：正常/Benign 子图、DDoS 子图、PortScan 子图、Botnet 子图、Infiltration 子图
- [ ] 图统计信息输出：节点数、边数、密度、平均度

**验证：** 每个子图能正常构建，节点数/边数合理

---

## Phase 2：宏观尺度分析（第 2-3 周）

### 2.1 度分布分析（`src/macro_degree.py`）
- [ ] 度分布直方图（log-log）
- [ ] 幂律拟合：使用 `powerlaw` 包，输出 α 和拟合优度 p-value
- [ ] 指数分布拟合对比
- [ ] 正常 vs 各攻击类型的度分布对比图
- [ ] 3 数据集交叉验证

### 2.2 小世界特性（`src/macro_smallworld.py`）
- [ ] 平均聚类系数 C
- [ ] 平均最短路径长度 L
- [ ] 等规模随机图的 C_rand 和 L_rand
- [ ] 小世界系数 σ = (C/C_rand) / (L/L_rand)
- [ ] 正常 vs 攻击对比

### 2.3 同配性与模块度（`src/macro_assortativity.py`）
- [ ] 度-度相关性（assortativity coefficient）
- [ ] 模块度（使用 Louvain 社区发现）
- [ ] 正常 vs 攻击对比

**验证：** 3 个数据集的结果应当定性一致

---

## Phase 3：中观+微观尺度分析（第 3-4 周）

### 3.1 社区发现（`src/meso_community.py`）
- [ ] Louvain 算法 → 社区划分
- [ ] 社区数量、平均社区大小、模块度
- [ ] 正常 vs 各攻击类型的社区结构差异
- [ ] 社区大小分布（是否服从幂律？）

### 3.2 3-node 模体分析（`src/meso_motif.py`）
- [ ] 13 种 3-node 有向模体的频次统计（Rand-ESU 采样，graph-tool）
- [ ] Z-score 归一化（vs 等规模配置模型随机图，100 次）
- [ ] 模体浓度剖面（Motif Concentration Profile）
- [ ] 正常 vs 各攻击类型的对比
- [ ] 哪些模体在特定攻击中显著过表达/低表达？

### 3.3 节点中心性分析（`src/micro_centrality.py`）
- [ ] 度中心性、介数中心性、接近中心性、特征向量中心性、PageRank
- [ ] 中心性排名 Top-20 节点分析
- [ ] 核心-边缘结构：k-core 分解
- [ ] 攻击中高中心性节点的行为特征

**验证：** 模体分析能跑通 50K 节点图（使用采样），不出 OOM

---

## Phase 4：动力学分析（第 4-5 周）

### 4.1 时间窗口图构建（`src/temporal_windows.py`）
- [ ] 按时间戳排序
- [ ] 30 秒滑动窗口，每个窗口构建一个图快照
- [ ] 输出：每个窗口的拓扑指标向量

### 4.2 演化轨迹分析（`src/temporal_evolution.py`）
- [ ] 巨片（giant component）大小随时间变化
- [ ] 平均聚类系数随时间的演化曲线
- [ ] 模块度随时间的演化曲线
- [ ] 度分布幂律指数 α 随时间的漂移
- [ ] 正常时期 vs 攻击时期的对比

### 4.3 攻击类型特异响应（`src/temporal_attack_signature.py`）
- [ ] 同个攻击事件内各指标的先后变化顺序
- [ ] DDoS 的典型演化模式 vs PortScan 的典型演化模式
- [ ] 是否存在"预警信号"（某个指标在攻击流量爆发前已开始偏移）

**验证：** 能画出清晰的演化曲线，不同攻击有不同的轨迹

---

## Phase 5：实用性验证（第 5 周，轻量）

### 5.1 结构特征分类器（`src/utility_classification.py`）
- [ ] 选 10-15 个图结构特征 + XGBoost，跑闭集多分类 F1
- [ ] 与统计特征 baseline（包长、持续时间等）对比
- [ ] 论文中占 < 1 页，仅用于回应 "so what"

**目的是轻量验证"拓扑特征有判别力"——不做成主要贡献，不做消融实验。完整工程检测器留给后续论文。**

---

## 后续论文规划

```
本文（论文 2）          →  后续（论文 3）
复杂网络科学刻画          拓扑驱动开放集 NIDS
"攻击流量图有拓扑指纹"    "用这些指纹做开放集检测"
纯科学，无检测器          完整工程论文
```

---

## Phase 6：论文写作（第 6-8 周）

### 6.1 中文初稿
- [ ] 引言
- [ ] 相关工作
- [ ] 方法
- [ ] 宏观分析
- [ ] 中观+微观分析
- [ ] 动力学分析
- [ ] 实用性验证
- [ ] 讨论
- [ ] 结论

### 6.2 英文翻译与润色
- [ ] 中文定稿后翻译
- [ ] 学术润色

### 6.3 图表与排版
- [ ] 所有图统一风格（配色、字号、dpi）
- [ ] LaTeX 排版

---

## 总工作量

| Phase | 内容 | 天数 |
|---|---|---|
| 1 | 环境 + 数据管线 | 5-7 |
| 2 | 宏观尺度 | 5-7 |
| 3 | 中观+微观 | 5-7 |
| 4 | 动力学 | 5-7 |
| 5 | 实用性验证 | 2-3 |
| 6 | 论文写作 | 8-10 |
| **合计** | | **30-41 天** |

---

## 风险清单

| 风险 | 概率 | 缓解 |
|---|---|---|
| 模体计数在 50K 节点图上过慢 | 中 | Rand-ESU 采样近似，降低样本数 |
| CIC-IDS2017 攻击类样本太少（如 Infiltration 只几十条） | 高 | 去掉样本数过少的类，不强行分析 |
| 时序数据的时间戳不可靠 | 低 | 检查 CIC-IDS2017 文档确认时间精度 |
| 3 数据集结果不一致 | 中 | 不一致本身也是发现——写到讨论里 |
| 结构特征分类 F1 太低 | 低 | 低 F1 不代表没价值，说明"结构特征不够"也是结论 |

---

## 文件结构

```
complex-networks-paper/
├── data/                  # 数据集软链接或副本
├── src/
│   ├── graph_builder.py
│   ├── macro_degree.py
│   ├── macro_smallworld.py
│   ├── macro_assortativity.py
│   ├── meso_community.py
│   ├── meso_motif.py
│   ├── micro_centrality.py
│   ├── temporal_windows.py
│   ├── temporal_evolution.py
│   ├── temporal_attack_signature.py
│   ├── utility_classification.py
│   └── utils.py
├── notebooks/             # 探索性分析
├── results/
│   ├── figures/
│   └── tables/
└── paper/
    ├── main.tex
    ├── references.bib
    └── figures/
```
