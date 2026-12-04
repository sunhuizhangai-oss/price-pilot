# PricePilot 数学模型与计算引擎规格书

> 版本：V1.0  
> 日期：2026-12-04  
> 目标：把三项定价专题研究转化为可复核、可测试、可被Agent调用的数学模型。  
> 实施范围：48小时MVP及后续演进路线。

## 0. 设计原则

1. LLM不直接计算最终价格；确定性代码执行公式和优化。
2. 新品没有历史数据时，不伪造本商品价格弹性。
3. 需求基准量、价格弹性、WTP参数必须有来源标签：用户输入、相似商品、调查、真实实验或模拟假设。
4. 竞品公开标价不等于竞品销量；不能据此直接估计交叉价格弹性。
5. 默认优化贡献利润，不默认优化销售额。
6. 库存不足导致的销量截断必须显式标记。
7. 任何推荐价格都是在给定候选价格、假设和约束下的最优候选，不宣称全市场全局最优。
8. 所有实际售价变更都必须经过商户确认。

## 1. 数学模块总览

| 模块 | 名称 | 输入 | 输出 | MVP状态 |
|---|---|---|---|---|
| M1 | Unit Economics | 售价、成本、费用、固定成本 | 毛利、贡献利润、盈亏平衡、价格底线 | P0 |
| M2 | Cold-start Demand | 参考价格/销量/弹性，或WTP分布 | 不同候选价格的需求情景 | P0 |
| M3 | Price Optimizer | 候选价格、情景、经营目标、约束 | 推荐候选价格及比较表 | P0 |
| M4 | Bayesian Demand Learning | 实际价格、销量、库存、暴露期 | 需求基准量与弹性的后验分布 | P1简化版 |
| M5 | Dynamic Pricing | 当前状态、模型结果、安全边界 | 涨价/降价/维持建议 | P0规则版；P2在线学习 |

---

## 2. M1：单位经济性引擎（Unit Economics）

### 2.1 输入定义

- P：实际成交单价。
- C_g：单位商品成本/COGS。
- C_o：其他单位变动成本，如包装、单件配送、变动人工等。
- r：按成交额计算的平台佣金、支付手续费等比例费率，范围为[0,1)。
- F：本决策周期分配给该商品/经营单元的固定成本。
- W：每件未售库存的额外损失成本。对可留存库存可设为0；对当日生产且报废的易腐商品，可设置未售产品实际损失。

注意：固定成本不能直接当作单位变动成本。固定成本分摊是周期经营分析口径，不改变边际贡献计算。

### 2.2 核心公式

单位毛利：

\[
GP_u=P-C_g
\]

毛利率：

\[
GM=\frac{P-C_g}{P}
\]

单位贡献利润：

\[
CM_u=P(1-r)-C_g-C_o
\]

贡献利润率：

\[
CMR=\frac{CM_u}{P}
\]

本周期贡献利润（若售出q件、未售u件）：

\[
\Pi=CM_u\cdot q-W\cdot u-F
\]

本周期销售额：

\[
Revenue=P\cdot q
\]

### 2.3 价格底线

如果要求最低单位贡献利润为m：

\[
P_{min,CM}=\frac{C_g+C_o+m}{1-r}
\]

如果要求最低毛利率为g：

\[
P_{min,GM}=\frac{C_g}{1-g}
\]

最终下限：

\[
P_{min}=\max(P_{user,min},P_{min,CM},P_{min,GM},P_{change,min})
\]

其中单次调价下限：

\[
P_{change,min}=P_{current}(1-\delta)
\]

若设置最大调价幅度δ，上限同时为P_current(1+δ)。

### 2.4 盈亏平衡

若CM_u > 0：

\[
Q_{BE}=\frac{F}{CM_u}
\]

给定目标销量Q时的盈亏平衡价格：

\[
P_{BE}(Q)=\frac{C_g+C_o+F/Q}{1-r}
\]

若CM_u ≤ 0，系统不得返回一个虚假的有限盈亏平衡销量，应返回“当前售价下单位贡献利润非正，无法通过增加销量覆盖固定成本”。

---

## 3. M2：新品冷启动需求引擎（Cold-start Demand）

新品缺少自身历史成交数据时，不能直接估计本商品的经验价格弹性。MVP采用两类可解释需求模型，并允许三种情景。

### 3.1 模型A：恒定价格弹性需求曲线

给定参考价格P0、该价格下的参考期需求量Q0和假设/先验弹性ε：

\[
Q(P)=Q_0\left(\frac{P}{P_0}\right)^\epsilon
\]

MVP版本要求ε≤0，表示普通向下倾斜需求的简化假设。

解释：
- P0：参考价格。
- Q0：在同一门店、渠道和时间口径下的参考需求量。
- ε：需求价格弹性。
- Q(P)：候选价格P下的需求均值。

关键限制：Q0和ε必须有来源。Q0可来自用户假设、相似商品、门店客流×转化假设或历史新品；ε可来自类比先验、调查校准或实际价格实验。没有依据时应扩大情景范围，不得将假设伪装成估计结果。

### 3.2 模型B：基于支付意愿分布的需求曲线

假设目标期可触达的潜在购买者数量为M，消费者对数支付意愿服从Logistic分布，m为WTP中位数，s为对数尺度：

\[
Q(P)=\frac{M}{1+\exp\left(\frac{\ln P-\ln m}{s}\right)}
\]

解释：
- M：本周期真实可触达的潜在购买者，不是城市人口或平台总用户。
- m：WTP中位数。
- s：对数WTP分布尺度，越大代表支付意愿分散程度越高。

该模型可将消费者支付意愿分布转成候选价格下的购买人数/需求均值。

参数来源可以是消费者WTP微观数据、合适的选择实验或明确标注的研究假设。不能只凭Van Westendorp四个价格交点就自动声称已识别完整WTP分布。

局部价格弹性：

\[
\epsilon(P)=\frac{d\ln Q}{d\ln P}
=-\frac{1}{s}\left(1-\frac{Q(P)}{M}\right)
\]

### 3.3 三种情景

建议至少提供：
- Conservative：保守需求；
- Base：中性需求；
- Optimistic：乐观需求。

每个情景必须明确：
- Q0/M来源；
- ε或WTP参数来源；
- 商品与渠道；
- 参考周期；
- 假设说明；
- 是否为模拟数据。

不要把保守/中性/乐观情景的概率默认设为1/3。只有团队或数据明确给出概率且概率和为1时，才可以计算概率加权期望利润。

### 3.4 WTP数据使用规则

- Van Westendorp：探索价格接受区间，不直接给利润最优价。
- Gabor-Granger：形成假设性价格—购买意愿曲线，不能直接等同真实转化。
- Conjoint：研究属性与价格的联合选择，适合差异化新品。
- BDM/真实试销：更接近真实支付行为，但需要真实执行条件。
- LLM合成消费者：仅用于提出研究假设、生成问卷草案和探索属性，不作为真实样本或真实WTP数据。

---

## 4. 库存与需求截断（Censored Demand）

### 4.1 业务问题

实际观察销量为：

\[
S=\min(D,I)
\]

其中D为潜在需求，I为可售库存。

若商品全部售罄，观察到的销量S不等于真实需求D。系统必须保留：
- 可售库存；
- 实际销量；
- 是否发生缺货；
- 缺货发生时间（若有）；
- 观察时段长度/曝光量。

### 4.2 MVP随机需求近似

MVP可使用Poisson计数模型作为透明的初始假设：

\[
D\sim Poisson(\lambda),\quad \lambda=Q(P)
\]

有限库存I下的期望销量：

\[
E[S]=\sum_{k=0}^{I-1}kPr(D=k)+IPr(D\geq I)
\]

期望未售量：

\[
E[U]=I-E[S]
\]

缺货概率：

\[
Pr(D\geq I)
\]

若库存不受限，则E[S]=λ。

Poisson假设要求条件均值与方差相等。现实零售需求可能过度离散、存在星期效应和聚集购买；后续应考虑Negative Binomial、零膨胀或上下文需求分布。Poisson是MVP的可解释基线，不是普遍真实规律。

### 4.3 库存成本处理

- 对可留存商品，未售库存不一定是当期损失，可将W设为0或加入持有成本。
- 对面包、鲜食等当日易腐商品，W可代表未售商品的不可回收成本/报废损失。
- 不得把未售损失与已在售出单位贡献中扣除的成本重复计算。

---

## 5. M3：价格优化引擎（Price Optimization）

### 5.1 候选价格集合

\[
\mathcal{P}=\{P_1,P_2,\ldots,P_K\}
\]

候选价格必须满足：
- 用户设定的最低和最高价格；
- 最低单位贡献利润；
- 最低毛利率；
- 当前售价附近的最大调价幅度；
- 平台、合同和法律约束；
- 商户确认的价格边界。

### 5.2 候选价格计算

每个候选价格先调用需求模型，得到需求均值和库存截断后的期望销量，再计算：

\[
Revenue(P)=P\cdot E[S(P)]
\]

\[
\Pi(P)=CM_u(P)\cdot E[S(P)]-W\cdot E[U(P)]-F
\]

### 5.3 优化目标

MVP默认目标：

\[
P^*=\arg\max_{P\in\mathcal{P}}\Pi(P)
\]

可选策略：

1. base_case：在中性情景下最大化目标指标，适合信息不足时提供基准建议。
2. expected_value：只有在情景概率有依据且概率和为1时，最大化概率加权期望目标。
3. maximin：最大化最差情景下的目标值，适合风险厌恶或保守经营者。

可选经营目标：
- contribution_profit：贡献利润最大化（默认）；
- revenue：销售额最大化；
- units_sold：销量最大化，但仍须通过价格底线和贡献利润约束。

不要将收入最大化和利润最大化混淆。

### 5.4 价格推荐的措辞

引擎返回：

“在给定需求情景、价格候选集合和经营约束下，推荐价格为P。”

不能返回：

“AI已证明市场最优价格就是P。”

候选价格没有覆盖连续价格空间时，推荐只是离散候选中的最优解。

---

## 6. M4：贝叶斯需求学习（Bayesian Demand Learning）

### 6.1 模型

当实际价格和销量数据逐渐积累后，使用恒定弹性需求均值与Poisson计数模型：

\[
D_t\sim Poisson(\lambda_t)
\]

\[
\lambda_t=q_0\cdot e_t\left(\frac{P_t}{P_0}\right)^\epsilon
\]

其中：
- q0：参考价格P0下单位标准曝光期的基准需求；
- et：观察曝光量/时间长度；
- ε：价格弹性。

MVP使用离散参数网格：
- q0 ∈ Q_grid；
- ε ∈ E_grid；
- 对每个参数组合设定先验权重。

### 6.2 未缺货观察的似然

若观察到实际需求y且没有缺货：

\[
L(q_0,\epsilon)=\frac{\lambda^y e^{-\lambda}}{y!}
\]

### 6.3 缺货观察的右截断似然

若库存I全部售完，只知道需求至少达到I：

\[
L(q_0,\epsilon)=Pr(D\geq I)
\]

不能错误地把售罄销量I当成完整需求量。

### 6.4 后验更新

\[
Pr(q_0,\epsilon\mid Data)\propto L(Data\mid q_0,\epsilon)Pr(q_0,\epsilon)
\]

输出：
- q0后验均值及区间；
- ε后验均值及区间；
- 参数网格后验概率；
- 观察数；
- 缺货截断观察数；
- 需求预测区间；
- 数据来源与模型假设。

### 6.5 因果识别警告

贝叶斯更新只是更新给定模型下的参数信念，并不会自动解决价格内生性。

如果价格由老板根据预期需求主动调整，后验反映的是观察数据中的价格—销量关联，不自动具有因果解释。

只有在价格分配有可靠随机化设计、执行合规且没有同期混杂干预时，才可进一步解释为实验价格响应。系统应记录实验ID、随机化单位、分配价格、实际成交价、执行偏离和其他促销因素。

---

## 7. M5：动态调价与安全约束

MVP先使用规则和约束优化，不部署自主强化学习。

当前代码已提供 dynamic_price_action：将优化器提出的价格与当前价格比较，输出raise/lower/hold，并重新检查成本底线、最高价格和单次调价幅度。该函数只生成建议，不执行真实改价。

触发信息：
- 近期销量；
- 当前库存；
- 缺货和损耗；
- 单位成本变化；
- 竞品公开价格；
- 日期和时段；
- 价格历史；
- 模型不确定性。

推荐动作：
- Raise：涨价；
- Lower：降价；
- Hold：维持；
- CollectMoreData：数据不足，先采集数据。

安全规则：
1. 价格始终位于可行价格集合。
2. 限制单次调价幅度。
3. 限制调价频率。
4. 低置信度时不建议激进调价。
5. 不使用敏感个人信息进行不公平个性化定价。
6. 不协调竞争商户价格。
7. 所有真实售价变更必须由经营者确认。

后续P2可考虑Contextual Bandit和Bayesian Optimization；只有在有可信状态转移、库存约束和足够反馈数据时，才研究强化学习。

---

## 8. 示例：19元还是29元

以下完全是模拟演示假设，不是市场事实，也不是PricePilot实测结果。

成本：
- COGS = 6元；
- 其他单位变动成本 = 1元；
- 交易费率 = 5%；
- 固定成本 = 80元/日；
- 未售损失暂设为0。

参考价格24元。三个需求情景：

| 情景 | 参考日需求Q0 | 弹性ε |
|---|---:|---:|
| 保守 | 35 | -1.6 |
| 中性 | 45 | -1.2 |
| 乐观 | 55 | -0.8 |

候选价格：16、19、22、24、27、29元。

按恒定弹性需求和贡献利润计算：
- 中性情景的候选最优价格为29元；
- 最差情景最大化（maximin）的候选最优价格为19元。

这不是模型矛盾，而是风险偏好不同：
- 中性情景策略更重视基准需求下的利润；
- maximin策略更重视最差情景的经营结果。

系统应把两种策略及各自假设展示给经营者，而不是隐藏选择规则。

---

## 9. 数据字段和来源要求

每个需求参数至少应带有：
- value
- source_type：user_input / imported_sales / public_market / survey / comparable_product / model_estimate / simulation
- source_ref
- observed_at
- period
- confidence_or_quality
- notes

重要字段：
- product_id、channel、store_id；
- price、realized_price；
- units_sold、inventory_units、stockout；
- exposure、date、time_bucket；
- unit_cogs、other_variable_cost、fee_rate；
- competitor_price及采集时间；
- promotion_flag；
- refund_units、discount；
- source_type和source_ref。

---

## 10. 模型适用边界

1. 恒定弹性需求曲线是冷启动情景工具，不是所有商品的真实需求函数。
2. WTP Logistic分布需要真实或明确假设的参数，不能仅凭PSM交点自动识别。
3. Poisson计数模型需检查过度离散；不适用时升级Negative Binomial等模型。
4. 缺货数据属于截断需求，不能当作完整需求。
5. 价格弹性需要价格变化和识别条件。
6. 观察数据的贝叶斯更新不等于因果识别。
7. 候选价格优化只对候选集合有效。
8. 固定成本必须说明分摊周期和商品口径。
9. 未售库存的损失处理必须避免重复计成本。
10. 模拟情景和真实预测必须清楚区分。

---

## 11. 前沿研究依据

- Anand, Agrawal & Bodas (2025), Bayesian optimization for dynamic pricing and learning. 采用Gaussian Process和Bayesian Optimization学习未知需求函数，分别研究无限库存与有限库存情境。[论文](https://doi.org/10.1016/j.peva.2025.102519)；[研究代码](https://github.com/Anush2004/bo-dynamic-pricing)。代码仓库许可需单独核实。
- Han et al. (2026), Learning to Price and Stock Under Contextual and Censored Demand, IJCAI 2026。[论文](https://ijcai.org/proceedings/2026/483)。
- Han et al. (2026), Nonparametric Contextual Pricing and Inventory Learning under Censored Demand, arXiv预印本。[论文](https://arxiv.org/abs/2608.30944)。
- Zhao, Jiang & Yu (2026), Contextual Dynamic Pricing: Algorithms, Optimality, and Local Differential Privacy Constraints, Journal of the American Statistical Association。[DOI](https://doi.org/10.1080/01621459.2026.2615188)。
- Weaver, Kumar & Jain (2025), Nonparametric Pricing Bandits Leveraging Informational Externalities to Learn the Demand Curve, Marketing Science。[DOI](https://doi.org/10.1287/mksc.2022.0247)。
- Chernozhukov et al. (2018), Double/debiased machine learning for treatment and structural parameters。[DOI](https://doi.org/10.1111/ectj.12097)。

---

## 12. 验收标准

- 单位经济性公式通过独立手算案例。
- 毛利率与贡献利润率口径不混淆。
- 价格底线、最高价格和调价幅度约束有效。
- 价格网格覆盖边界并避免浮点累积误差。
- 三种需求情景能输出可复核的利润比较。
- 未提供情景概率时，禁止自动计算概率加权期望值。
- 库存截断时，期望销量不超过库存。
- 缺货观察在贝叶斯更新中使用右截断似然。
- 后验概率归一化为1。
- 观察数据默认标记为关联性证据，而非因果弹性。
- 无法满足约束时返回明确错误，不静默推荐违规价格。
- 每个输出带模型名称、参数、来源标签和假设说明。
