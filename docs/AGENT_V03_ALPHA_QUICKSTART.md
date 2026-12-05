# PricePilot Agent V0.3-alpha｜本地启动与验收

## 启动

在仓库根目录执行：

```powershell
python -m backend.agent_app
```

浏览器访问：

http://127.0.0.1:8770

同一进程里的冷启动定价页（与 `python3 -m examples.cold_start_demo` 同一组模拟数据，计算走 `optimize_prices`）：

http://127.0.0.1:8770/cold-start

说明见 docs/COLD_START_DEMO_UI.md。

保持 PowerShell 窗口开启。停止服务按 Ctrl+C。

## 当前能力

- 自然语言规则提取商品名称、进货价、数量、其他变动成本、品牌/款号。
- 对话式追问关键缺失信息，每轮最多3问。
- SQLite 保存会话状态，数据库在 private/agent_sessions.sqlite3。
- 调用主仓库 price_scenarios.py 进行候选价格和保守/中性/乐观情景模拟。
- 调用 pricing_risks.py 做基于输入证据的规则风险筛查。
- 输出人工确认要求，不会执行真实改价。

## 测试流程

输入：
“我刚进了20件女式羽绒服，拿货价300元一件。”

预期提取：
- 商品名称：羽绒服（规则识别）
- 数量：20
- 单位进货成本：300元

Agent继续询问品牌/款号及其他单位变动成本。回答“没有其他成本”会明确记录为0；未知值不得自动填0。

完成后点击“信息已齐，运行分析”，页面展示候选价格的三种需求情景、价格底线和风险筛查。

## 测试命令

```powershell
python -m unittest tests.test_agent_orchestrator -v
python -m unittest tests.test_v03_risk_and_scenarios -v
python -m unittest discover -s tests -v
```

## 重要边界

1. 当前是规则驱动的 Agent 编排原型，不是已经接入大模型的自主工具调用 Agent。
2. 尚未连接李书赫 Node.js 工作台；当前用本地输入完成流程。
3. 尚未接入语音和图片 OCR。
4. 保守/中性/乐观需求参数是演示模拟值，不是真实需求估计或销量预测。
5. 市场报价没有自动获取，不得把模拟报价当作真实市场事实。
6. SQLite 数据只保存在本机 private 目录，当前没有云端同步。
7. 任何实际调价都必须由商家确认。
