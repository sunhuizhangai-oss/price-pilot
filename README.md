# 价有据 PricePilot

> 新品定价卖 19 还是 29？让 AI 帮助小微经营者做出有依据的定价与调价决策。

PricePilot 是面向小微企业经营者与初创创业者的 AI 定价决策助手。项目重点解决新品缺少历史销售数据时的冷启动定价问题，并在商品上市后结合真实经营反馈持续优化价格。

## 小微企业金融经营引擎 V1

新增老板劳动机会成本访谈、现金成本/经济成本双口径、固定资产折旧、多商品月度盈亏平衡、初始投资拆分及未折现投资回收分析。按产品决策，V1不计借款利息、库存资金占用利息、WACC或其他资本成本；因此只报告累计现金流和回收期，不将未折现结果称为NPV。

- [金融经营引擎口径与数据采集规范](docs/FINANCIAL_ENGINE_V1.md)
- `backend/cost_accounting.py`
- `backend/cashflow_model.py`
- 访谈式页面：`GET /finance`（主工作台“门店财务诊断”入口）
- 多SKU：支持多个商品的独立售价、单位变动成本、手续费、月销售额/估计收入占比，按商品收入结构计算加权贡献毛益率和整店盈亏平衡。
- 商品导入：支持多选李书赫原生商品JSON，自动读取已确认商品成本、手续费率、试卖售价/市场参考价和最近有记录月份销售额，导入后由店主核对。
- API：`POST /api/finance/product-portfolio`
- 可选NPV：老板自填期望年回报率，折现逐月经营现金流；同时展示现金NPV和扣除老板劳动机会成本后的经济NPV，不把回报率作为经营利息费用。
- API：`/api/finance/cost-accounting`、`/api/finance/break-even`、`/api/finance/portfolio-break-even`、`/api/finance/initial-investment`、`/api/finance/payback`、`/api/finance/npv`

## 数学模型与计算引擎

- [数学模型规格书](docs/MATHEMATICAL_MODEL_SPEC.md)
- [计算引擎API契约](docs/ENGINE_API.md)
- [计算引擎集成任务书](docs/ENGINE_IMPLEMENTATION_TASKS.md)
- [Python计算引擎源码](backend/pricing_engine/engine.py)
- [计算引擎单元测试](tests/test_pricing_engine.py)
- [新品冷启动模拟示例](examples/cold_start_demo.py)

当前引擎包含：
- 单位经济性、毛利率、贡献利润、盈亏平衡和价格底线；
- 恒定价格弹性需求曲线；
- 基于Logistic对数WTP分布的需求曲线；
- Poisson需求下的库存截断期望销量；
- base-case、expected-value和maximin候选价格优化；
- 基于离散参数网格的贝叶斯需求更新，缺货观察采用右截断似然。

运行测试：

```bash
python -m unittest discover -s tests -v
```

运行模拟示例：

```bash
python examples/cold_start_demo.py
```

所有示例输入均为模拟假设。Poisson和恒定弹性模型是MVP基线，不代表所有商品的真实需求分布。观察数据的贝叶斯更新不自动具备因果解释。

## Research knowledge base

- [Interdisciplinary pricing theory and AI implementation](docs/PRICING_THEORY.md)
- [Research 01 — WTP and new-product cold-start pricing](docs/RESEARCH_01_WTP_COLD_START.md)
- [Research 02 — Price elasticity and causal machine learning](docs/RESEARCH_02_PRICE_ELASTICITY_CAUSAL_ML.md)
- [Research 03 — Dynamic pricing and online learning](docs/RESEARCH_03_DYNAMIC_PRICING_ONLINE_LEARNING.md)

These documents are research and product-design references, not evidence that PricePilot has already implemented or validated the described models. See each document for assumptions, evidence limitations, and implementation priorities.

## 李书赫商品应用接入与实测试卖弹性

主仓库直接读取李书赫原生导出的 `demand_learning`：该数据由其 `web/demand.js` 从同店、同SKU、同试卖时段的完整可比销售期中筛选得到。新增 `backend/merchant_demand_learning.py`，估计观察性log-log价格弹性，并在已观察价格范围内计算不同售价的单品销量和贡献情景。该弹性不是随机实验因果效应，聚合导出不提供标准误/置信区间；不同门店、SKU和时段不自动合并。

## 李书赫商品应用接入与HCMP统一计算

主仓库可导入李书赫 `web/garment.js::exportData` 的原生JSON，保留商品、采购成本、竞品报价、试卖计划和实际销售记录。可通过 `POST /api/evidence/price-portfolio` 将其店主客群选择假设映射到Python HCMP，输出价格组合、Pareto方案和模型隐含自身/交叉弹性；假设证据会明确标注，不冒充实证需求。

## 消费者支付意愿小实验（V1.1开发分支）

新增商户证据标准化接口、三价格随机调查、匿名回答、Wilson 95%区间和店主独立经验调整。详见 [V1.1接入与实验说明](docs/V1.1_MERCHANT_INTAKE_WTP_EXPERIMENT.md)。启动 Agent 后访问 `/survey-admin`。该实验测量陈述购买意愿，不代表真实成交率。

## 需求模型统一注册表与HCMP交叉价格弹性

新增 `POST /api/demand/assess`，根据可用证据判断应使用本店销售估计、可比商品、MNL、调查或店主先验；挂牌价仅作为价格带参考，不会被错误地转换为价格弹性。

参见 [统一需求模型注册表](docs/HCMP_DEMAND_MODEL_REGISTRY_V1.md)。HCMP新增从分群MNL效用参数计算当前价格点的自身价格弹性和交叉价格弹性，支持由拟合后的分群MNL参数推导弹性，并通过 `/api/hcmp/elasticities` 与 `/api/hcmp/elasticities-from-fit` 暴露。

## 需求估计与价格弹性（V1.1开发分支）

新增 [多源证据需求估计引擎规格](docs/HCMP_2_DEMAND_ESTIMATION_V1.md) 与 `backend/demand_estimation.py`：支持从本店实际成交价/销量数据估计观察性价格弹性，控制商品固定效应、曝光和促销，排除售罄截断样本；分开保留可比商品与店主判断，不自动混合。还可将有来源的弹性转成不同价格的销量/贡献利润情景。挂牌价本身不能识别价格弹性，属性只能用于匹配和先验，不能直接推出真实弹性。

## 整合重审与验收计划

参见 [整合根因分析与分阶段验收计划](docs/INTEGRATION_RESCOPING_AND_ACCEPTANCE_PLAN.md)。当前已将原生试卖学习数据接入需求证据路由；MNL多商品交叉弹性仍需真实消费者选择数据，店主手动竞争情景仅作为假设模拟。

## 当前项目阶段

- 阶段：48 小时黑客马拉松 MVP
- 仓库：GitHub 私有仓库
- 当前重点：先跑通「商品信息输入 → 数据整理 → 定价测算 → AI 解释 → 人工确认」的完整闭环
- 产品方向：新品冷启动定价 + 上市后动态调价
- 首选演示场景：面包店或饮品店新品（最终以团队用户调研结果为准）

## 核心原则

1. **计算由确定性代码完成，AI 负责理解、规划、分析和解释。**
2. 不把模拟数据、假设、公开市场数据和真实商户数据混为一谈。
3. 新品没有历史数据时，不伪造价格弹性或预测准确率；采用相似产品、成本约束、消费者支付意愿和情景分析形成初始判断。
4. 所有价格建议展示依据、假设、数据时间、数据来源、风险和置信度。
5. 不未经商户授权修改真实售价；所有实际调价必须由经营者确认。
6. 优先完成一个可运行、可测试、可演示的端到端 MVP，不为追求功能数量牺牲稳定性。

## 48 小时 MVP 目标

- 自然语言录入商品与经营信息
- 支持一份简单 CSV/Excel 经营数据导入（按实际开发能力确定）
- 整理商品成本、价格约束和竞品参考
- 比较多个候选价格的销量情景、销售额、贡献利润和毛利率
- 给出可解释的初始定价建议与试销验证计划
- 录入上市后的日度销量、价格和库存，形成基础调价建议
- 提供明确标注的演示数据，确保演示可重复

## 团队分工

| 成员 | 主要职责 |
|---|---|
| 孙香玉 | 产品负责人、用户研究、商业逻辑、定价理论与模型验收 |
| 纪嘉瑞 | 技术负责人、Agent、API、系统集成与核心应用 |
| 李书赫 | 数据采集、竞品研究、数据整理、导入与测试 |

## 开发约定

- 稳定版本进入 `main` 分支。
- 功能开发优先使用独立分支，通过 Pull Request 合并。
- 每次提交只包含一个清晰、可说明的改动。
- API Key、密码、令牌、商户隐私数据不得提交到 Git。
- 新功能必须有运行说明和必要测试。
- 任何预测值必须注明是真实估计、用户假设还是模拟情景。

## 目录规划

目录会随着技术栈和 MVP 方案确定逐步建立，避免提前搭建不必要的复杂结构。

```text
price-pilot/
├── AGENTS.md
├── README.md
├── .gitignore
├── .env.example
├── docs/
│   ├── PRODUCT_BRIEF.md
│   └── DEVELOPMENT_WORKFLOW.md
├── frontend/
├── backend/
├── tests/
└── data/
    └── demo/
```

## 下一步

1. 在 Codex 中授权并打开本仓库。
2. 与技术负责人确认最小技术栈。
3. 先实现定价计算模块及测试，再接入 Agent 和界面。
4. 每完成一个可验证的阶段就提交 GitHub。
