# 专题一：消费者支付意愿与新品冷启动需求估计

> PricePilot 深度研究专题  
> 版本：V1.0｜研究基准日：2026-12-04  
> 适用阶段：新品上市前、上市初期、历史销量不足  
> 核心问题：没有本商品历史销量时，如何利用消费者、市场和相似产品信息建立有依据的初始需求判断与价格区间？

---

## 一、研究结论摘要

新品冷启动定价不能依赖单一问卷、单一竞品均价或大语言模型的主观判断。更可靠的做法是把不同证据组合起来：

1. **成本与经营约束**：确定价格底线、贡献利润要求和企业可承受的试销风险。
2. **可比商品和替代品**：建立市场参照价格分布，并评估产品属性相似程度。
3. **消费者支付意愿（WTP）**：通过价格敏感度测试、Gabor-Granger、Choice-Based Conjoint（CBC）等方法了解消费者对价格和产品属性的反应。
4. **先验需求估计**：借鉴相似产品、同品类和同商户历史新品的参数分布，建立带不确定性的初始需求先验。
5. **真实试销**：通过实际购买、成交价格和销量逐步替代假设，使用贝叶斯更新或其他统计方法修正需求判断。

**核心结论：WTP调查提供先验信息，不等于真实需求曲线；竞品标价提供市场参照，不等于竞品销量；LLM模拟消费者可以帮助提出假设，不可替代真实消费者或激励相容数据。**

PricePilot的初始输出应是价格区间、多个候选价格、需求情景、依据和试销计划，而不是未经验证的“精确最优价格”。

---

## 二、支付意愿的经济学含义

消费者对产品的支付意愿（Willingness to Pay, WTP），通常定义为消费者愿意为特定产品和购买条件支付的最高价格，即消费者在购买与不购买之间无差异时对应的保留价格（reservation price）。

对消费者 i，可记为 r_i。若产品价格为 P，简化的购买规则为：

- 当 r_i ≥ P，消费者愿意购买；
- 当 r_i < P，消费者不购买。

如果目标市场有 N 个潜在消费者，且保留价格分布的累积分布函数为 F(r)，在其他条件不变、消费者选择独立等简化假设下：

Q(P) = N × Pr(r_i ≥ P) = N × [1 − F(P)]

这提供了新品冷启动的一个重要直觉：**如果能够估计目标客户的保留价格分布，就可以初步推导不同价格下的购买概率和需求量。**

但现实中购买决策还受品牌、产品属性、替代品、收入预算、渠道、促销、购买频率、时间和库存等影响。因此WTP应当被视为条件分布，而不是一个对所有人相同的固定价格。

建议产品使用：

WTP_i = f(商品属性、消费者需求、替代品、购买场景、渠道、价格参照、预算约束)

不应将消费者的敏感个人信息作为不公平个性化定价依据。

---

## 三、五类WTP与新品需求测量方法

### 3.1 Van Westendorp Price Sensitivity Meter（PSM）

#### 方法原理

Van Westendorp价格敏感度计通常向受访者提出四个价格判断问题：

1. 价格低到什么程度，会让你怀疑产品质量或觉得便宜得不可信？
2. 什么价格会让你觉得这是一笔划算的购买？
3. 价格高到什么程度，你会觉得贵，但仍可能购买？
4. 价格高到什么程度，你会认为太贵而不会购买？

根据四组回答形成累积分布曲线，识别消费者认为价格过低、可接受、偏高和不可接受的区间。

常见交点包括：
- Point of Marginal Cheapness；
- Point of Marginal Expensiveness；
- Indifference Price Point；
- Optimal Price Point。

#### 它能回答什么？

- 目标消费者认为价格大致处于什么区间；
- 价格过低是否可能引发质量疑虑；
- 价格过高是否进入明显的拒绝区间；
- 不同消费者群体的价格接受区间是否不同。

#### 它不能直接回答什么？

PSM的“Optimal Price Point”不是企业利润最大化价格。它是基于价格判断曲线交点定义的指标，不等于实际购买概率，也不等于真实市场需求曲线。

PSM不能单独回答：
- 价格19元和29元哪个贡献利润更高；
- 具体价格变化会造成多少销量变化；
- 竞争对手促销时消费者会如何转移；
- 消费者是否真的会付款。

#### 实证与局限

Kloss与Kunter（2016）比较Van Westendorp与其他WTP测量方式，指出其假设性和对最低价格阻力的关注可能产生偏差；研究同时发现其测量具有一定预测质量。应将其作为探索价格接受区间的工具，而非最终优化器。

参考：[Kloss & Kunter (2016), The Van Westendorp Price-Sensitivity Meter as a Direct Measure of Willingness-to-Pay](https://doi.org/10.18374/EJM-16-2.4)。

### 3.2 Gabor-Granger价格测试

#### 方法原理

向目标消费者呈现一系列候选价格，询问在每个价格下是否会购买或购买可能性有多大。

例如：

| 候选价格 | 是否愿意购买/购买概率 |
|---:|---|
| 15元 | 是/否或概率 |
| 19元 | 是/否或概率 |
| 24元 | 是/否或概率 |
| 29元 | 是/否或概率 |
| 34元 | 是/否或概率 |

汇总不同价格点的购买意愿比例，可以得到一个假设性的价格—购买意愿曲线。

如果以潜在客户规模 N 乘以购买意愿概率，可得到初步的情景需求；再计算：

预计销售额(P) = P × 预计销量(P)

预计贡献利润(P) = [P − 单位变动成本] × 预计销量(P)

#### 优势

- 操作简单；
- 价格点清晰；
- 可以比较多个候选价格；
- 容易转换成需求情景；
- 适合新品初期快速测试价格范围。

#### 局限

- 受访者表达的购买意愿不等于真实购买；
- 价格呈现顺序会产生锚定和顺序效应；
- 受访者可能知道自己无需真的付款；
- 仅问“会不会买”无法完整体现品牌、属性和替代品的联合选择。

#### 产品建议

- 随机化价格呈现顺序或采用随机起始点；
- 允许“不购买”选项；
- 记录受访者对产品描述的理解；
- 不能将调查购买率直接标记为真实转化率；
- 将Gabor-Granger结果作为初始情景或先验，而不是事实销量。

相关方法研究：[A model for the effects of psychological pricing in Gabor–Granger price studies (1998)](https://doi.org/10.1016/S0167-4870(98)00006-3)。

### 3.3 Choice-Based Conjoint（CBC，选择型联合分析）

#### 方法原理

消费者在多个商品方案中进行选择。每个方案由若干属性和价格构成。

例如，面包新品可以设计以下属性：

- 品牌：普通品牌/本地特色品牌；
- 原料：普通原料/进口原料；
- 规格：小份/标准份/大份；
- 包装：普通包装/礼盒包装；
- 价格：19/24/29元。

消费者在每个任务中选择最可能购买的方案，也应提供“不购买”选项。

统计模型从选择结果中估计不同属性水平的效用，再模拟不同商品组合和价格下的选择概率。

#### 能回答什么？

- 哪些产品属性真正影响消费者选择；
- 消费者愿意为某种属性支付多少额外价格；
- 产品规格、品牌、功能和价格如何共同影响购买；
- 新品与竞争商品同时出现时可能获得多少选择份额；
- 哪些产品组合值得开发。

#### 适用场景

CBC尤其适合差异化新品。假设新品不仅仅是一个普通面包，而是有特殊原料、工艺、包装和品牌定位，CBC可以帮助团队理解消费者是否愿意为这些差异支付溢价。

#### 实证依据

Schramm（2025）对34篇研究、134个效应量和12,980名受访者开展元分析，发现激励相容（incentive-aligned）Conjoint相较纯假设性Conjoint，预测选择的命中率提高约12%。这一结果说明：让调查任务尽可能接近真实购买、并在可行时设置真实经济激励，有助于提高预测有效性。

参考：[Schramm (2025), Incentive alignment in conjoint analysis: a meta-analysis on predictive validity](https://doi.org/10.1007/s11002-025-09764-8)。

#### 局限

- 设计属性和选择任务需要专业研究设计；
- 受访者疲劳会降低数据质量；
- 假设性选择仍可能偏离真实购买；
- 估计的效用和选择份额依赖模型设定；
- 对小样本、低频商品和高度个性化商品，结果可能不稳定。

### 3.4 Becker-DeGroot-Marschak（BDM）激励相容WTP机制

#### 方法原理

BDM是一种通过真实经济后果激励受访者诚实报告最高支付意愿的机制。

典型流程：
1. 受访者报告自己愿意支付的最高价格 b；
2. 系统随机抽取一个成交价格 p；
3. 若 p ≤ b，受访者按随机抽取的价格 p 购买；
4. 若 p > b，则不成交。

在机制规则被正确理解、参与者按自身收益理性决策等条件下，诚实报告最高支付意愿具有激励相容性。

#### 优势

- 不只是询问“你愿意买吗”；
- 有真实支付后果；
- 更接近真实保留价格；
- 可作为校准其他问卷方法的基准。

#### 局限

- 需要真实商品、样品、支付或可兑现交易；
- 需要向参与者解释机制；
- 执行成本较高；
- 受访者可能不理解随机成交规则；
- 不适合未经设计就直接用于所有小店客户。

参考：[Wertenbroch & Skiera (2002), Measuring Consumers' Willingness to Pay at the Point of Purchase](https://doi.org/10.1509/jmkr.39.2.228.19086)。

### 3.5 真实价格实验与试销

最接近实际市场需求的证据来自真实购买行为。

可以在合理的价格边界内，对不同门店、可比时段或合规的实验单元设置不同价格，记录：
- 实际成交价格；
- 实际购买数量；
- 购买转化；
- 贡献利润；
- 退货和退款；
- 库存和缺货；
- 客户投诉或价格公平反馈。

真实试销不是简单地“今天卖19元、明天卖29元”。必须尽可能控制日期、时段、天气、促销、库存和客流差异，否则观察到的销量差异未必来自价格。

小微企业的第一版可以采用小规模、低风险、人工确认的试销计划，不必直接自动执行动态价格实验。

---

## 四、不同方法的综合比较与推荐

| 方法 | 核心输出 | 是否真实购买 | 是否估计属性权衡 | 适合PricePilot |
|---|---|---:|---:|---|
| Van Westendorp | 可接受价格区间 | 否 | 否 | P1，快速探索 |
| Gabor-Granger | 假设性价格—购买意愿曲线 | 否 | 通常不充分 | P1，价格点测试 |
| CBC | 属性效用、选择概率、WTP | 通常否，可激励化 | 是 | P2或外部研究服务 |
| BDM | 激励相容的个体WTP | 有真实支付机制 | 否 | 真实用户研究/校准 |
| 真实价格实验 | 实际销量和价格响应 | 是 | 可结合产品设计 | P1/P2，核心验证 |

### 关于假设性偏差的关键实证证据

Schmidt与Bijmolt（2020）对77项研究、47篇论文、115个效应量进行元分析，样本包含24,347个假设性WTP观察和20,656个真实WTP观察。研究发现，假设性WTP平均高估真实WTP约21%；高价值商品、专业商品和被试内设计中的偏差更大。研究还发现，间接测量方法并不必然比直接测量更准确。

这意味着不能简单认为Conjoint一定比直接询问价格更真实。应根据商品、研究设计和验证结果选择方法。

参考：[Schmidt & Bijmolt (2020), Journal of the Academy of Marketing Science](https://doi.org/10.1007/s11747-019-00666-6)。

### 2026年一个与AI产品直接相关的重要发现

Oetzel与Maiberger（2026）在四项消费者产品研究中，将LLM生成的合成消费者WTP与通过BDM机制获得的真实WTP比较。

研究发现：
- Dubai Chocolate的LLM合成WTP高估约86%；
- Bio Energy Ball高估约37%；
- Glass Bottle的平均WTP差异较小，但分布和定价结果仍显著不同；
- Earplugs的合成WTP低估约27%。

这说明LLM合成消费者可能产生“听起来合理”的回答，但不一定支持正确的定价决策。合成消费者可用于探索产品卖点、生成研究假设和设计问卷，不应直接作为PricePilot的真实消费者样本或WTP数据库。

参考：[Oetzel & Maiberger (2026), How price sensitive is AI?](https://doi.org/10.1057/s41270-026-00542-7)。

---

## 五、新品冷启动的先验需求估计

### 5.1 类比预测（Analogical Forecasting）

当新品没有自身历史数据时，可以借鉴相似商品的历史销售或需求参数。

相似性不应只根据商品名称判断，应综合：
- 类别；
- 产品属性；
- 规格；
- 价格带；
- 品牌定位；
- 目标消费者；
- 渠道；
- 地区；
- 上市阶段；
- 季节和使用场景。

可以定义商品相似度：

Similarity(i,j) = w1×属性相似 + w2×规格相似 + w3×渠道相似 + w4×目标客户相似 + w5×价格带相似

各权重应通过历史数据或专家校准，不得由LLM随意编造。

类比预测的局限：
- 可能没有真正可比商品；
- 产品差异化可能改变支付意愿；
- 不同市场和渠道不能直接迁移；
- 相似商品的历史价格和销量也可能受到促销、缺货和内生性影响。

### 5.2 分层贝叶斯先验

Lenk与Rao（1990）提出利用不同新品的历史数据建立层级贝叶斯先验，在新产品上市前就能进行早期预测，并随着新产品销售数据积累逐步调整。

对PricePilot，可以建立：

- 品类层参数分布；
- 商品子类别参数分布；
- 门店/渠道层参数分布；
- 单个新品参数的先验分布。

概念表达：

θ_category ~ P(θ | category)

θ_new ~ P(θ | category, product features, channel)

观察新品上市后的实际销售数据 D：

P(θ_new | D) ∝ P(D | θ_new) × P(θ_new)

这意味着相似商品只提供初始信息，不能把它的弹性直接复制为新品的真实弹性。

参考：[Lenk & Rao (1990), New Models from Old: Forecasting Product Adoption by Hierarchical Bayes Procedures](https://doi.org/10.1287/mksc.9.1.42)。

### 5.3 基于保留价格和贝叶斯更新的新品需求预测

Lee、Lee与Lee（2012）研究利用消费者保留价格数据预测新品上市前需求，并在销售数据出现后使用贝叶斯规则更新预测。研究使用韩国宽带互联网服务市场23个季度的数据，将方法与Bass扩散模型、Logistic增长模型和类比贝叶斯模型比较，报告该方法在其研究情境下表现更好。

这项研究与PricePilot的核心思路高度一致：

1. 上市前通过消费者保留价格数据形成需求初始判断；
2. 上市后使用真实销售数据；
3. 用贝叶斯更新修正原有需求预测。

参考：[Lee, Lee & Lee (2012), Forecasting demand for a newly introduced product using reservation price data and Bayesian updating](https://doi.org/10.1016/j.techfore.2012.04.003)。

---

## 六、PricePilot的新品定价计算框架

### 6.1 先确定价格可行域

价格下限和上限必须由真实业务约束确定。

价格下限可考虑：
- 单位变动成本；
- 最低单位贡献利润；
- 用户指定的毛利率；
- 渠道佣金和支付费用；
- 合同或平台约束；
- 促销、清仓等特殊经营策略。

价格上限可参考：
- 可比商品价格；
- 目标客户支付意愿；
- 品牌定位；
- 用户指定的最高可接受价格；
- 经营者的市场策略。

成本底线不一定等于所有情形下的绝对最低价。若用户主动选择清仓、促销或短期获客，必须单独标记策略和损益影响，不能静默突破经营约束。

### 6.2 构建需求情景

当没有真实成交数据时，建立保守、中性、乐观三种情景。

每种情景必须说明：
- 需求假设来源；
- 可比商品样本；
- WTP测量方法；
- 购买意愿到真实转化率的校准方式；
- 预期客流或曝光；
- 价格区间；
- 误差和风险。

例如，若采用：

Q(P) = 潜在客户数 × 购买概率(P)

则潜在客户数必须来自明确数据或用户假设，购买概率也必须说明是问卷意愿、类比推断还是真实实验。

### 6.3 多价格方案比较

对候选价格 P1, P2, ..., Pk：

预计销量 Q_s(P)

销售额 R_s(P) = P × Q_s(P)

贡献利润 CM_s(P) = [P − v] × Q_s(P)

经营利润 π_s(P) = [P − v] × Q_s(P) − F

其中s表示不同需求情景。

如果存在库存和损耗：

预计售出数量 = min(需求, 可售库存)

预期损耗应单独核算，不要把生产量、库存量和实际销量混为一谈。

### 6.4 初始价格建议

建议PricePilot输出：
- 推荐价格区间；
- 首选试销价格；
- 备选价格；
- 预计销量情景；
- 贡献利润；
- 主要不确定性；
- 关键证据来源；
- 试销验证计划。

不能仅根据一个问卷交点或竞品均价输出“最优价格”。

---

## 七、AI实现：从理论方法转化为Agent工具

建议建立以下工具：

| 工具名 | 功能 | 输出 |
|---|---|---|
| parse_product_attributes | 从文字/图片识别商品属性 | 结构化商品字段 |
| search_comparable_products | 检索可比商品 | 相似商品及匹配分数 |
| calculate_market_price_distribution | 计算市场价格分布 | 分位数、价格带 |
| design_wtp_survey | 根据商品设计WTP问题 | PSM/G-G问卷 |
| analyze_van_westendorp | 计算PSM曲线交点 | 可接受价格区间 |
| analyze_gabor_granger | 估计假设性购买意愿曲线 | 价格—购买意愿 |
| estimate_conjoint_choice | 估计属性效用和选择概率 | 选择份额与WTP |
| build_cold_start_prior | 结合相似产品建立先验 | 先验分布与来源 |
| simulate_cold_start_scenarios | 多价格、多情景测算 | 销量、收入、贡献利润 |
| update_demand_posterior | 用真实销售更新先验 | 后验参数与不确定性 |

### 大模型负责
- 理解用户自然语言；
- 识别商品和目标客户；
- 生成研究问题；
- 设计问卷初稿；
- 解释统计结果；
- 提出需要补充的数据。

### 确定性程序和统计模型负责
- PSM曲线计算；
- G-G购买意愿统计；
- Conjoint估计；
- WTP分布和需求估计；
- 贝叶斯更新；
- 利润情景计算。

LLM不得自行捏造样本、消费者答案或统计显著性。

---

## 八、PricePilot开发优先级

### P0：48小时MVP
- 商品自然语言录入；
- 商品属性识别；
- 成本和目标录入；
- 竞品价格分布；
- 多价格方案；
- 三种需求情景；
- 贡献利润和盈亏平衡计算；
- AI解释和试销建议。

### P1：消费者研究能力
- Van Westendorp问卷；
- Gabor-Granger价格测试；
- 真实试销数据录入；
- 新品需求先验更新；
- 问卷结果和真实成交对照。

### P2：高级新品研究
- Choice-Based Conjoint；
- 激励相容WTP研究；
- 分层贝叶斯模型；
- 跨商品/跨商户先验迁移（需授权和数据治理）；
- 价格实验设计与贝叶斯更新。

---

## 九、专题一的核心产品决策

1. 新品没有历史销量时，不能输出真实价格弹性。
2. PSM只提供价格接受区间，不直接给出利润最优价格。
3. Gabor-Granger提供假设性价格—购买意愿曲线，不等于真实转化。
4. CBC适合差异化产品属性和价格组合分析，但需关注假设性偏差。
5. BDM和真实试销更接近实际支付行为，但实施成本更高。
6. LLM合成消费者只能用于研究假设生成，不能当成真实消费者。
7. 新品冷启动应将成本、市场参照、消费者支付意愿和类比先验结合起来。
8. 上市后必须用实际交易数据更新初始判断。
9. 每个需求数字必须标明来源、样本、假设和不确定性。
10. 最终目标是形成可验证的初始价格区间和试销方案，而不是制造精确预测的假象。

---

## 十、专题一参考文献

1. Schmidt, J., & Bijmolt, T. H. A. (2020). Accurately measuring willingness to pay for consumer goods: a meta-analysis of the hypothetical bias. Journal of the Academy of Marketing Science, 48, 499–518. [DOI](https://doi.org/10.1007/s11747-019-00666-6)
2. Wertenbroch, K., & Skiera, B. (2002). Measuring Consumers' Willingness to Pay at the Point of Purchase. Journal of Marketing Research, 39(2), 228–241. [DOI](https://doi.org/10.1509/jmkr.39.2.228.19086)
3. Schramm, J. B. (2025). Incentive alignment in conjoint analysis: a meta-analysis on predictive validity. Marketing Letters, 36, 533–546. [DOI](https://doi.org/10.1007/s11002-025-09764-8)
4. Kloss, D., & Kunter, M. (2016). The Van Westendorp Price-Sensitivity Meter as a Direct Measure of Willingness-to-Pay. European Journal of Management, 16(2), 45–54. [DOI](https://doi.org/10.18374/EJM-16-2.4)
5. Green, P. E., & Srinivasan, V. (1978). Conjoint Analysis in Consumer Research: Issues and Outlook. Journal of Consumer Research, 5(2), 103–123. [DOI](https://doi.org/10.1086/208721)
6. Lenk, P. J., & Rao, A. G. (1990). New Models from Old: Forecasting Product Adoption by Hierarchical Bayes Procedures. Marketing Science, 9(1), 42–53. [DOI](https://doi.org/10.1287/mksc.9.1.42)
7. Lee, J., Lee, C.-Y., & Lee, K. S. (2012). Forecasting demand for a newly introduced product using reservation price data and Bayesian updating. Technological Forecasting and Social Change, 79(7), 1280–1291. [DOI](https://doi.org/10.1016/j.techfore.2012.04.003)
8. Oetzel, S., & Maiberger, T. (2026). How price sensitive is AI? Benchmarking LLM-generated willingness to pay in pricing analytics. Journal of Marketing Analytics. [DOI](https://doi.org/10.1057/s41270-026-00542-7)
9. Wertenbroch & Skiera (2002) BDM mechanism paper full text: [PDF](https://faculty.wharton.upenn.edu/wp-content/uploads/2012/05/Wertenbroch-and-Skiera-2002.pdf)

> 本专题是新品定价研究和产品设计依据。具体WTP测量方式应根据商品、受访者、预算和验证条件选择。所有调查数据均需保留问卷版本、样本特征、采集日期和测量方式。
