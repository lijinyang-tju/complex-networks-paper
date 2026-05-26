# Paper B: 真实企业认证二部图结构分析与红队横向移动拓扑特征 — 实验设计

## 论文方向

> 构建真实企业认证事件的用户-计算机二部图，系统分析其复杂网络结构特征，包括二部度分布、节点异质性、二部聚类、投影社区、核心-边缘结构与时间演化；在此基础上，考察红队横向移动事件中的用户、源计算机和目标计算机在二部网络及其投影网络中的拓扑位置，重点分析其是否表现出跨社区访问、历史新边、桥接节点或局部 ego-network 扩张等结构特征。

### 核心研究问题

1. **真实企业认证二部图呈现怎样的复杂网络结构？**
   具体包括用户侧与计算机侧的度分布、节点异质性、二部连通结构、核心-边缘结构，以及用户投影和计算机投影中的社区组织。

2. **用户投影和计算机投影是否形成稳定的结构群组？**
   这些群组是否可以通过共享认证目标、共享用户集合、节点中心性和社区规模分布进行解释？

3. **红队横向移动事件在认证二部图中表现出怎样的拓扑位置？**
   红队用户和目标计算机是否更倾向于连接不同社区、访问历史上较少出现的节点对，或在局部 ego-network 中表现出桥接和扩张特征？

### 预期贡献

1. 从复杂网络视角构建并分析真实企业认证事件的用户-计算机二部网络，系统刻画其二部结构、投影结构与核心-边缘特征。

2. 揭示企业认证网络中的结构组织模式，并分析红队横向移动事件在社区结构、历史新边和局部 ego-network 中的拓扑位置。

3. 与 CICIDS2018 外部攻击图的星型退化现象形成对照，说明复杂网络方法更适合分析内网认证、横向移动和多主体交互场景，而不是所有类型的攻击流量图。

---

## 数据

| 文件 | 角色 |
|------|------|
| `auth.txt.gz` | **主线**：用户-计算机认证二部图 + 计算机-计算机认证图 |
| `redteam.txt.gz` | 红队标注：标记红队用户、源计算机、目标计算机 |
| `flows.txt.gz` | 补充对照层：计算机-计算机网络流图 |
| `dns.txt.gz` | 补充对照层：source_computer → resolved_host DNS 解析图 |

全部 CXXXXX 命名，路径 `D:/download_browser/`。

---

## 图定义

### 主图 A：用户-目标计算机二部图

```
节点 U: src_user@domain（用户）
节点 C: dst_computer（目标计算机）
边: src_user → dst_computer（成功认证）
边权: 58 天内成功认证次数
```

核心分析对象。回答"一个用户认证了哪些目标机器"，最贴合红队横向移动场景（redteam 事件为用户访问目标机器）。

### 辅图 B：用户-源计算机二部图

```
节点 U: src_user@domain
节点 C: src_computer（源计算机）
边: src_user → src_computer（用户从该机发起认证）
```

辅助分析"用户通常从哪些机器发起认证"，P0 作为敏感性对照，不投入等同分析量。

### 辅助图 C：计算机-计算机认证图

```
节点: computer
边: src_computer → dst_computer（成功认证）
边权: 认证次数
```

刻画横向移动路径和红队 source → destination 的主机层拓扑位置。redteam 事件天然包含 `src_computer → dst_computer`，若只做二部图会丢失这条边。

### 投影图

| 投影 | 边定义 | 边权 |
|------|--------|------|
| 用户-用户 | 两个用户共享至少一个目标计算机 | 共享目标计算机数 |
| 计算机-计算机 | 两台计算机被至少同一用户认证 | 共享用户数 |

**投影分析使用加权投影，并引入 weight 阈值或 backbone 过滤**（如 weight ≥ 2），避免一个所有用户都访问的公共服务器导致用户投影成为巨大团（clique expansion），放大假性聚类和社区。

### 补充图层

| 图层 | 节点 | 边 |
|------|------|-----|
| 流层 | computer | source_computer → destination_computer（网络流） |
| DNS 层 | computer × resolved_host | source_computer → resolved_host / resolved_computer |

---

## 实验设计

### 总体框架：竞争结构假设 + 逐级判别树

不是同时检验所有复杂网络结构，而是逐级排除：

```
Step 1: 度异质性 → 是否已解释大部分结构？
         ↓
Step 2: 模块化残差 → 是否提供超出度分布的额外组织？
         ↓
Step 3: 根据数据形态二选一
         - 排序矩阵呈三角层级 → nestedness
         - 核心节点支配明显 → core-periphery
         ↓
Step 4: 红队在已判定的主导结构下的偏离分析
```

**核心原则**:
- 不预设结论（不押注 nestedness / 模块化 / 核心-边缘）
- 所有结构检验必须先聚合为 **binary user-computer 二部图**，不在 10.5 亿原始事件上操作
- null model 只用 **degree-preserving edge-swap**（保持用户度和计算机度序列）
- 红队不绑定特定结构，绑定"偏离已判定的主导结构"

---

### Phase 1: 数据探查与图定义验证（分两步）

#### Phase 1A: 快速语义探查

**目标**: 不做全量扫描，先回答"图定义是否成立"。

**范围**: 默认前 100 万行，可通过 `--max-rows` 调整。

**检查项**:

**1. 基础解析**
- 列数统计、解析失败率、处理速度（rows/s）
- 估算完整扫描 10.5 亿行的时间

**2. result 字段语义**
- result 字段所有取值及分布
- 确定 success 过滤规则（不能假设 `结果列 == "Success"`）
- 输出候选过滤规则下的事件数：all rows / result=Success / result=Success + orientation=LogOn

**3. `src_user` vs `dst_user` 一致性**
- `src_user == dst_user` 的行数和比例
- `src_user != dst_user` 的行数和比例
- top 20 mismatch (src_user, dst_user) pairs
- **目的**: 判断主图用 `src_user → dst_computer` 是否合理。如果 mismatch 比例高，提示后续需要比较 `src_user→dst_computer` 和 `dst_user→dst_computer` 两种二部图

**4. auth 时间排序检查**
- `non_monotonic_count`（当前行 time < 前一行 time 的次数）及比例
- 前 10 个乱序样例
- **目的**: 如果文件完全有序，seen-before 用流式逻辑；如果乱序，seen-before 必须用 min_time 逻辑

**5. orientation / auth_type / logon_type 语义**
- orientation 分布、logon_type 分布、auth_type 分布
- result × orientation 交叉表
- **目的**: 确定 P0 主图是否需要额外过滤（如只要 LogOn 不要 LogOff）

**6. 规模估计**
- 用户数、计算机数、唯一边数的样本增长率
- 估算全量 unique edge 规模
- redteam 用户/计算机在样本中的覆盖率

**Phase 1A 最终输出判断**:
```
1. src_user → dst_computer 是否是合理主图定义？是否需要对比 dst_user → dst_computer？
2. auth 文件是否时间有序？
3. P0 主图推荐过滤规则（result=Success？还是 Success + LogOn？）
4. 全量扫描预估时间和内存
```

#### Phase 1B: 全量统计（Phase 1A 确认后再跑）

**只在 Phase 1A 字段确认无误后执行，用 `--full-scan`。**

**最小统计**:
- unique src_user 数、unique dst_computer 数
- result 全量分布
- redteam users 全量覆盖率
- redteam pairs seen-before（**只维护 redteam 749 对的 first_seen，不维护全量所有边**）

**不做的事**:
- 不维护全量 edge set（内存风险）
- 不构建 igraph 对象（留给 Phase 2）
- 不记录非 redteam 边的 first_seen

---

### Phase 2: 结构机制判别（P0 核心）

#### Step 1: 度异质性画像

**问题**: 企业认证二部图是否主要由少数高活跃用户和高通用计算机支配？

**指标**:
- 用户度分布 + 计算机度分布 + CCDF
- 度 Gini 系数
- top-1% / top-5% 节点边覆盖率
- 用户活跃度集中度 + 计算机通用性集中度

**核心可视化**: 按用户度和计算机度排序后的二部邻接矩阵热图

**判断**: 如果 top 1% 计算机覆盖极高比例认证边 + 度分布极端长尾 + 排序矩阵呈三角结构 → **第一主导机制：度异质性**（本身即是复杂网络发现）。无论如何，继续 Step 2。

#### Step 2: 模块化残差检验

**问题**: 社区结构是否只是度分布导致，还是存在真正的访问群组？

**方法**:
1. 对计算机投影图做 Louvain 社区检测
2. 计算模块度 Q
3. 生成 degree-preserving edge-swap null 图，估计 Q 背景分布
4. 比较 Q_real vs Q_null

**Null model 预算（P0）**:
- `null_iterations = 20`
- `edge_swaps_per_null = 5 × n_edges`（如果太慢降到 2×）
- P0 目标是判断方向，论文最终版再提高迭代次数

**判断**:
- Q_real >> Q_null → **度异质性 + 访问群组结构**
- Q_real ≈ Q_null → 社区主要由度分布驱动，不作为强结构证据

#### Step 3: 高阶结构二选一

根据 Step 1 的排序矩阵形态选择：

**路径 A（三角层级明显）→ Nestedness**:
- 计算 NODF
- NODF vs degree-preserving null
- 显著 → 超出度异质性的层级访问结构
- 不显著 → 嵌套性由度分布解释

**路径 B（核心节点支配明显）→ Core-Periphery**:
- 计算 bipartite core-periphery score
- 核心大小、核心内边集中度
- vs degree-preserving null

**不同时把两者作为主线。**

#### 结构判别总结表

| 结构机制 | 指标 | 相对 degree-preserving null | 结论 |
|---------|------|---------------------------|------|
| 度异质性 | Gini / top-k coverage | — | 基础机制 |
| 模块化 | Q | 显著/不显著 | 有无访问群组 |
| 嵌套性 or 核心-边缘 | NODF / CP score | 显著/不显著 | 高阶结构类型 |

**输出**:
- `results/enterprise_p0/degree_heterogeneity.csv`
- `results/enterprise_p0/modularity_residual.csv`
- `results/enterprise_p0/structure_selection.csv`
- `results/enterprise_p0/structure_summary_table.csv`
- 排序邻接矩阵热图

---

### Phase 3: 红队在主导结构下的偏离分析

**核心原则**: 红队只相对于 Phase 2 判定的主导结构来解释，不预设红队一定跨社区或打破嵌套。

**基础分析**（无论 Phase 2 结果如何都做）:

| 分析 | 方法 |
|------|------|
| seen-before | 红队 (user, dst_computer) 在事件前是否出现过？ |
| degree-matched comparison | 对每条红队边，找度相近的普通边做对照 |
| edge historical frequency | 红队边的历史出现频率 vs 度匹配对照 |

**结构相关分析**（根据 Phase 2 结果选择）:

| Phase 2 判定 | 红队分析 |
|-------------|---------|
| 模块化显著 | cross-community edge ratio vs degree-matched null |
| 嵌套性显著 | nestedness residual / violation score |
| 核心-边缘显著 | core→periphery transition pattern |
| 仅度异质性 | 红队边是否偏离度匹配预期连接概率 |

**输出**:
- `results/enterprise_p0/redteam_topology.csv`
- `results/enterprise_p0/redteam_vs_degree_matched.csv`

---

### Phase 4: 时间演化与跨层对照（P1，不在本次做）

- 58 天逐日二部图结构稳定性
- 流层（flows）+ DNS 层补充对照
- 见完整设计文档 P1 扩展计划

---

## P0 决策门

| Phase 2 结果 | 决策 |
|-------------|------|
| 至少一种高阶结构（模块化 / nestedness / core-periphery）显著超过 null model | 继续 Phase 3，论文成立 |
| 仅度异质性显著，所有高阶结构均由度分布解释 | 调整主线为"企业认证二部网络由度异质性主导"，仍有发表价值 |
| 度异质性弱，也无高阶结构 | 转向纯描述性报告，检查数据质量 |

---

## 实现文件

```
complex-networks-paper/
  src_enterprise/
    phase1_probe.py            # Phase 1A + 1B：语义探查 + 全量统计
    phase2_structure.py        # 结构机制判别（P0 核心）
    phase3_redteam.py          # 红队在主导结构下的偏离分析
    run_p0.py                  # P0 编排
  results/
    enterprise_p0/
```

---

## 临时数据路径

- 预处理 parquet: `E:/lanl_enterprise/parquet/`
- 临时分桶文件: `E:/lanl_enterprise/temp/`（分桶完成后删除）

---

*P0 范围 = Phase 1A → Phase 1B → Phase 2 → Phase 3，3 个脚本 + 1 个 orchestrator。*
