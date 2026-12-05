# GitHub 开源项目对标与复用决策｜2026-12-05

## 一、结论

本轮审查的五个项目覆盖了动态定价Agent、多工具工作流、价格弹性估计、历史需求曲线拟合、决策置信度与人工审批。PricePilot 已实现其中若干基础算法和交互模块，因此不应从零重写；但五个项目均未直接提供“无历史销量新品冷启动 + 小微商户低门槛采集 + 消费者异质性 + 商品组合Pareto优化”的完整可直接部署方案。

本文件只对指定仓库及本轮实际读取的代码负责，不宣称穷尽GitHub所有项目。

## 二、五个项目逐项审查

### 1. AWS Agentic Retail Dynamic Pricing Demo
仓库：https://github.com/aws-samples/sample-agentic-retail-dynamic-pricing-demo
许可：MIT No Attribution。

实际代码与README体现：
- Competitive Intelligence、Demand Forecasting、Market Intelligence并行；
- Strategy Synthesis汇总情报并生成定价场景；
- Implementation Monitoring追踪实施结果；
- MCP Gateway连接成本、ERP/POS、竞品和市场数据工具；
- 风险护栏、人工审批、审计记录；
- Bedrock AgentCore、DynamoDB、Cognito、API Gateway、CDK等AWS基础设施。

可借鉴：
- 数据收集、需求分析、策略合成、执行监控分层；
- Agent通过工具获取数据，模型只负责解释与编排；
- 价格底线、最大调价幅度、人工审批、审计记录；
- 调价后预测与实际KPI偏差复盘。

不应照搬：
- AWS全套云基础设施对于当前48小时MVP过重；
- 它面向已有目录和经营数据的零售动态调价流程，不解决新品冷启动参数估计；
- 多Agent数量不是产品价值本身。

PricePilot决策：借鉴工作流和护栏设计，不复制六Agent/AWS部署架构。

### 2. PromoDesk Pricing & Promotion Decision-Support Agent
仓库：https://github.com/Data-MLexplorer/Pricing-Promotion-Decision-Support-Agent
许可：仓库当前未发现LICENSE文件；代码复用前须向作者确认许可。

实际代码：
- LangGraph StateGraph + ToolNode，显式 agent→tools→agent 循环；
- 三个工具：get_price_elasticity、get_sales_trend、simulate_promotion；
- Agent必须先查弹性和趋势，再调用模拟工具，再解释销量、收入和毛利权衡；
- 60个SKU数据由generate_data.py合成，README明确为synthetic-only；
- 弹性从JSON数据读取，促销销量变化使用 elasticity × price_change_pct 的线性近似。

可借鉴：
- 最小工具集、工具调用轨迹、每一步结果可见；
- 先查数据、再调用确定性模拟、最后解释；
- Agent系统提示词明确工具调用顺序；
- 测试Agent图路由和工具序列。

不应照搬：
- 合成弹性不能作为真实需求估计；
- 简单线性百分比近似仅适合小幅变化，不替代完整需求模型；
- 不能让LLM自行编造SKU弹性。

PricePilot决策：优先借鉴Agent工具编排与Reasoning Ledger交互，不复制代码（许可未明确）。

### 3. E-Commerce Dynamic Pricing Optimization
仓库：https://github.com/chikuphuka11/ecom_dynamic_pricing_optimization
许可：本轮仓库文件清单未发现LICENSE文件；代码复用前须确认许可。

实际代码/README：
- LightGBM需求预测；
- EconML LinearDML、交叉拟合、BootstrapInference；
- 以log(price)作为treatment、log(units_sold)作为outcome；
- 支持异质性处理效应CATE；
- FastAPI、SciPy优化、MLflow、Evidently监控；
- README说明Instacart交易数据被加入synthetic pricing signals；
- README报告的R²最高约0.0553，且30% revenue lift来自项目实验报告，不能视为已验证的真实商户增收；
- DML依赖足够的混杂控制变量和识别假设，不能自动消除未观测混杂。

可借鉴：
- 价格内生性问题意识；
- DML双重机器学习、cross-fitting、异质性弹性和推断区间；
- 训练与推理一致的特征管道；
- 预测区间、模型监控和实验记录。

不应直接照搬：
- 该项目数据结构和规模面向大型电商，不适合当前小微服装店冷启动；
- 不能把项目报告的性能指标直接当成真实市场因果证据；
- 不能仅凭DML名称宣称“无偏”，必须审查价格处理、混杂变量、时间/商品层级、样本选择和识别假设。

PricePilot决策：作为下一阶段需求估计升级的技术参考。当前轻量log-log OLS仅作为探索性基线；真实数据足够后再引入DML/实验设计，先做识别诊断。

### 4. Price Optimization
仓库：https://github.com/gurezende/Price_Optimization
许可：本轮文件清单未发现LICENSE文件；代码复用前须确认许可。

实际项目：
- 5个产品的历史价格与销量分析；
- OLS分析折扣和需求关系；
- PyGAM拟合非线性需求曲线；
- 通过需求曲线寻找收入最大化价格，并展示95%置信带。

可借鉴：
- 先可视化历史价格—销量关系；
- 比较OLS与GAM等基准需求曲线；
- 展示置信区间而非只给单点最优价格；
- 将优化目标和预测需求曲线分开。

不应照搬：
- 仅最大化收入，不等于最大化贡献利润；
- 单商品模型不处理消费者异质性、商品替代和库存组合；
- 小样本历史数据的回归曲线不能解决新品冷启动；
- 无LICENSE时不复制Notebook代码。

PricePilot决策：把OLS/GAM列为模型对照基准，不作为HCMP替代方案。

### 5. Pricing Decision Agent
仓库：https://github.com/venkatchittoor/pricing-decision-agent
许可：CC BY-NC 4.0（非商业）。未经作者书面许可，不得将其代码用于商业产品。

实际代码：
- 收集收入、退货、基础价格信号；
- Claude进行分析、建议和行动分流；
- HIGH/MEDIUM/LOW置信等级；
- HIGH自动应用，其他进入人工审核；
- 本地JSON和Databricks Delta保存决策记录；
- 置信等级主要由LLM根据多信号一致性、调价幅度和判断规则给出，并非经过统计校准的概率置信度。

可借鉴：
- 决策日志、理由、风险因素、复核原因；
- 多信号矛盾时不应强行调价；
- 置信等级和人工复核队列；
- 决策后追踪结果。

不应照搬：
- LLM自评HIGH不能被当作统计置信度；
- 当前PricePilot不应自动改价；
- 该仓库非商业许可，不复制代码。

PricePilot决策：借鉴“建议—审批—审计”产品机制，不复制代码，不采用自动执行。

## 三、与PricePilot现有能力的重叠

| 能力 | PricePilot现状 | 开源对标 | 决策 |
|---|---|---|---|
| 成本、毛利、价格底线 | pricing_engine已实现 | AWS、Price Optimization均有 | 保留，不重写 |
| 恒定价格弹性 | 已实现 | PromoDesk、E-commerce均有 | 保留作基准 |
| Logistic WTP | 已实现 | 本轮五项中未见同等实现 | 保留，但标明参数来源 |
| Poisson库存截断 | 已实现 | AWS有库存信号，模型不同 | 保留单品基线 |
| 分群MNL/商品属性/竞品/外部选项 | HCMP已有模拟和基础估计 | 五项没有直接等同的完整实现 | 作为差异化核心继续 |
| Pareto多目标 | 已有基础实现，需测试与目标口径修正 | AWS多场景，但不等同HCMP Pareto | 保留并完善 |
| 贝叶斯需求网格更新 | 已有基础代码 | 本轮项目没有可直接替代实现 | 保留，先做数据识别校验 |
| DML因果弹性 | 尚未实现 | E-commerce项目有参考实现 | 后续研究，不为赶工整套搬入 |
| Agent工具编排 | 已有单Agent和工具调用 | PromoDesk/AWS有成熟模式 | 借鉴工具路由、审计轨迹 |
| 多源采集 | 李书赫已有OCR/竞品/账本 | AWS有数据工具层 | 统一数据契约，不重写OCR |
| 置信度和审批 | 有人工审批护栏 | AWS/Pricing Decision Agent有参考 | 引入证据等级和审批，不用LLM自评替代统计置信度 |

## 四、最重要的技术纠偏

1. 竞品挂牌价格只给出市场价格位置，不能单独识别价格弹性。
2. 商品属性用于相似商品匹配和效用解释；属性本身不能推导真实弹性。
3. 自有成交价—销量观察数据可估计关联弹性，但存在价格内生性；DML也需要可信混杂控制和识别假设。
4. 消费者调查属于陈述偏好；随机价格实验优于直接问“愿意付多少钱”，但仍需真实交易校准。
5. 新品冷启动应该输出证据分层的保守/中性/乐观需求情景，而不是虚构一个精准弹性值。
6. MNL价格系数是效用对价格的边际敏感度，不等同于恒定价格弹性；应从选择概率对价格求导，计算自身与交叉价格弹性。

## 五、推荐技术路线

### 48小时内
- 不再新写OCR、竞品爬取、成本核算和Agent框架；
- 李书赫输出统一商品/成本/竞品数据JSON；
- 纪嘉瑞将UI接入唯一主仓库API；
- 主仓库保留现有恒定弹性、WTP、MNL、Poisson、Pareto；
- 把弹性来源、样本数、证据等级和不确定性显示给用户；
- 先用一个真实商品完成端到端验收。

### 下一阶段
- 复用DML研究路线，建立价格内生性诊断和因果弹性估计；
- 建立相似商品层级先验/分层模型；
- 用随机化选择实验估计消费者异质性；
- 加入MNL自身/交叉价格弹性解析计算；
- 增加模型对照：成本加成、竞品参照、恒定弹性、Logistic WTP、HCMP MNL；
- 以真实门店的留出数据和小规模合规试验验证。

## 六、最终产品差异化表述

不要声称发明了价格弹性、Logit、DML或Pareto算法。

应强调PricePilot把成熟经济学/计量方法整合成适合小微商户的冷启动决策流程：

商品扫描和低门槛数据输入 → 商品与竞品匹配 → 多源需求证据识别 → 新品冷启动情景估计 → 消费者异质性与商品组合联合优化 → 人工确认 → 真实经营反馈更新。

这是产品整合与应用创新，不是宣称基础算法原创。
