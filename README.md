# 价有据 PricePilot

> 新品定价卖 19 还是 29？让 AI 帮助小微经营者做出有依据的定价与调价决策。

PricePilot 是面向小微企业经营者与初创创业者的 AI 定价决策助手。项目重点解决新品缺少历史销售数据时的冷启动定价问题，并在商品上市后结合真实经营反馈持续优化价格。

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
python3 -m examples.cold_start_demo
```

在浏览器里用同一组模拟数据比较候选价格（若 `python` 已指向 Python 3.10+，可把 `python3` 换成 `python`）：

```bash
python3 -m backend.agent_app
```

打开 http://127.0.0.1:8770/cold-start 。页面调用 `optimize_prices`，不在浏览器里另算利润。启动说明见 [冷启动演示界面](docs/COLD_START_DEMO_UI.md)。需要 Python 3.10 及以上，不需要 Node.js。

所有示例输入均为模拟假设。Poisson和恒定弹性模型是MVP基线，不代表所有商品的真实需求分布。观察数据的贝叶斯更新不自动具备因果解释。

## Research knowledge base

- [Interdisciplinary pricing theory and AI implementation](docs/PRICING_THEORY.md)
- [Research 01 — WTP and new-product cold-start pricing](docs/RESEARCH_01_WTP_COLD_START.md)
- [Research 02 — Price elasticity and causal machine learning](docs/RESEARCH_02_PRICE_ELASTICITY_CAUSAL_ML.md)
- [Research 03 — Dynamic pricing and online learning](docs/RESEARCH_03_DYNAMIC_PRICING_ONLINE_LEARNING.md)

These documents are research and product-design references, not evidence that PricePilot has already implemented or validated the described models. See each document for assumptions, evidence limitations, and implementation priorities.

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
