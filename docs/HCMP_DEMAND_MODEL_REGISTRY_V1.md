# PricePilot 需求模型统一接口与模型注册表 V1

## 目标
不把不同模型混成一个“万能算法”。统一证据输入、输出字段和决策接口，但保留每个模型各自的适用条件。

## 模型注册表

| 模型 | 适用场景 | 必要输入 | 输出 | 证据限制 |
|---|---|---|---|---|
| 成本底线/单位经济性 | 所有商品 | 成本、费率、最低贡献要求 | 可行价格区间 | 不估计需求 |
| 恒定价格弹性 | 冷启动情景或弹性已有依据 | 参考价、参考销量、弹性 | 不同价格销量情景 | 弹性必须标注来源 |
| Logistic WTP | 有支付意愿分布参数 | 市场规模、中位WTP、离散程度 | 不同价格接受需求 | 参数可能来自调查/先验 |
| OLS Log-Log | 有足够价格与销量观察 | 实际成交价、销量、曝光、促销、库存 | 观察性弹性及近似区间 | 不是因果弹性 |
| DML | 有较大样本和可信混杂控制 | 价格处理、销量结果、前置混杂因素 | ATE/CATE弹性及推断 | 识别依赖无未观测混杂等假设 |
| HCMP segmented MNL | 有消费者选择任务及属性变化 | 选择集、价格、属性、选择结果、分群 | 分群偏好、选择概率、局部自身/交叉弹性 | MNL结构假设；模拟/调查参数继承其证据限制 |
| GAM/非线性需求曲线 | 有足够历史价格—销量覆盖 | 价格、销量及需求控制变量 | 非线性需求曲线 | 不能自动解决内生性 |
| Poisson库存截断 | 需求计数与有限库存 | 期望需求、库存 | 预计销量、缺货风险 | 不估计价格弹性 |
| Pareto联合优化 | 多商品、多目标 | 各模型预测、成本、库存、候选价格 | 非支配方案集 | 质量受上游需求模型约束 |

## HCMP MNL自身与交叉价格弹性

对于分群s，效用：
`V_{sj}=\alpha_s-\lambda_s p_j+\beta_s' x_j`
选择概率包含外部选项：
`P_{sj}=\exp(V_{sj})/(1+\sum_k\exp(V_{sk}))`

局部自身弹性：
`e_{jj,s}=-\lambda_s p_j(1-P_{sj})`

局部交叉弹性（j≠k）：
`e_{jk,s}=\lambda_s p_k P_{sk}`

多群体聚合需求：
`Q_j=\sum_s M_s P_{sj}`

聚合弹性：
`e_{jk}=p_k/Q_j \cdot \sum_s M_s \partial P_{sj}/\partial p_k`

新增证据路由：
- `backend/demand_router.py::assess_demand_evidence`
- API `POST /api/demand/assess`
- 根据本店销量、可比商品销量、竞品挂牌价、调查、店主判断和MNL拟合结果，识别哪些模型可以使用、哪些只能做价格带参考、哪些数据不足。
- 不同来源分别输出，不自动平均。

新增代码：
- `backend/hcmp/model.py::price_elasticity_matrix`
- `backend/hcmp/service.py::calculate_price_elasticities`
- `backend/hcmp/service.py::elasticities_from_mnl_fit`
- API `POST /api/hcmp/elasticities`
- API `POST /api/hcmp/elasticities-from-fit`

这让MNL拟合参数可以转换为当前价格点的自身和交叉弹性，再送入价格情景与组合优化。该弹性是模型隐含的局部导数，不是独立的因果估计。若价格系数来自模拟选择任务，则弹性也属于模拟证据。

## 统一证据对象原则

每个需求参数至少携带：
- `value`
- `source_type`: own_sales / comparable_sales / randomized_experiment / stated_preference / merchant_judgment / simulated
- `sample_size`
- `time_window`
- `evidence_label`
- `uncertainty`
- `identification_warning`

不允许将：
- 挂牌价格直接转成弹性；
- 商品属性直接转成弹性；
- 店主主观判断显示成统计估计；
- 问卷购买意愿显示成真实成交；
- LLM自评confidence显示成统计置信区间。

## 冷启动决策路由

1. 有本店实际价格、销量、曝光、库存等：先做数据质量与价格变异检查，再估计观察性弹性。
2. 有可比商品真实销量与价格：做可比样本筛选/层级先验，不把不同渠道简单混合。
3. 只有竞品挂牌价格：只生成市场价格带和可比商品候选，不输出经验弹性。
4. 只有商品属性：用于匹配相似商品、构造MNL属性，不直接推算弹性。
5. 只有店主经验：作为显式先验和情景范围。
6. 店主愿意调查：开展随机三价格购买意愿小实验，结果标记为陈述偏好。
7. 证据不足：输出保守/中性/乐观情景，明确“当前无法可靠估计”，不伪造精确销量。

## 模型比较实验
在同一训练/验证划分下比较：
- Baseline A：成本加成（只做价格基准，不预测需求）
- Baseline B：竞品价格参照（只做价格基准）
- Baseline C：恒定弹性
- Baseline D：OLS Log-Log / 后续DML
- Candidate E：HCMP segmented MNL

需求预测指标：MAE、WAPE、预测区间覆盖率。
选择模型指标：Log loss、Brier score、分群校准。
经营指标：贡献利润、销量、售罄率/库存周转代理。
因果效果：只有随机试验或可信准实验识别设计才报告因果价格效果。

## 近期边界
当前版本已新增基础证据路由和MNL局部自身/交叉弹性接口；尚未完成DML训练流水线、完整模型校准、自动化留出评估和真实交易数据接入。不能宣称上述全部能力已上线。


## 同一留出集模型对照
新增 `backend/model_evaluation.py::evaluate_demand_models` 与 `POST /api/models/evaluate`。
支持同一留出集下对多个模型的销量预测计算MAE、WAPE、平均偏差；若模型提供上下界，同时计算区间覆盖率和平均区间宽度。必须使用相同商品/时间留出集和相同销量口径。预测误差指标不能替代因果识别，也不能直接代表利润提升。


## 李书赫 v0.18 原生试卖需求学习数据接入（新增）
李书赫的 `web/demand.js` 已实现按门店、试卖时段、SKU分组的可比试卖期筛选：排除缺货、供货状态未知、重复/重叠时段、退款口径待核和演示记录，并输出各价格水平的时段数与平均销量。主仓库现在保留 `demand_learning` 字段，并通过 `backend/merchant_demand_learning.py` 估计每个可比组的描述性 log-log 价格弹性。

重要边界：
- 每个价格至少两个完整可比时段、至少两个价格水平，才估计点弹性。
- 不同门店、SKU、试卖时段不自动混合。
- 聚合导出不足以可靠估计标准误/置信区间；不声称因果效应。
- 该实证试卖弹性先用于单商品需求曲线/情景计算；不能直接等同 MNL 分群价格系数，也不能直接校准交叉弹性。多商品交叉替代仍需消费者选择集数据。


### 李书赫 v0.18 实际导出字段定位校正
其 `web/garment.js::exportData` 的 `demand_learning` 并非顶层字段，而是位于 `TrialPlan.adopted_history[].demand_learning`。主仓库导入器现按最近一条包含学习结果的已采用试卖记录提取，并保留完整试卖学习历史；同时读取 `Product.fee_rate_pct`。财务多SKU导入优先采用商品级确认总变动成本和商品级费率。导入后仍要求店主核对。
