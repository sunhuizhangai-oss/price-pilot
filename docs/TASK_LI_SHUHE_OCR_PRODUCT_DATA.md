# PricePilot V0.3｜李书赫开发任务：多模态商品资料采集、OCR与标准数据接入

**负责人：李书赫（GitHub：xuyame1978-create）**  
**任务发布仓库：** sunhuizhangai-oss/price-pilot  
**主要代码仓库：** https://github.com/xuyame1978-create/PricePilot

## 1. 任务目标
把服装店老板提供的吊牌、洗水标、进货单、商品照片和报价资料，转换成可核验、可追溯的结构化商品数据，供 PricePilot Agent 和定价引擎使用。本任务负责数据采集与商品事实层，不负责最终定价和主对话 Agent 编排。

## 2. P0：统一商品数据结构
建立 Product / ProductAttribute / Evidence / CostRecord 数据结构。

Product 至少包含：
- product_id（稳定唯一ID）、name、category、brand、style_code/SKU、supplier
- color、size、season（未知可空）
- image_refs（原图引用，不将图片写入公开仓库）
- attributes、created_at、updated_at、data_source、is_simulated

ProductAttribute 至少包含：
- field_name、field_value、unit
- source_type（hangtag / care_label / invoice / user_voice / user_text / manual）
- source_ref、extraction_method（OCR / vision / manual / speech）
- confidence（如服务可提供）
- verification_status（unverified / user_confirmed / source_verified）、verified_at

CostRecord 至少包含：
- product_id、purchase_date、quantity、unit_purchase_cost、currency
- freight、packaging、other_variable_cost、fee_rate（可选）
- supplier_invoice_ref、source_type、verification_status

未知字段必须为 null/unknown，不得猜测或填0。保留原始识别文本和来源，不能只保留模型整理结果。

## 3. P0：服装标签 OCR / 图片识别
支持 JPG、PNG、WEBP，单张建议不超过10MB。优先识别：
- 吊牌：品牌、款号、品名、尺码、建议零售价、条码
- 洗水标：纤维成分及比例、维护说明、执行标准、安全类别
- 羽绒服：填充物种类、绒子含量/含绒量、充绒量（若明确出现，字段分别保存，禁止混淆）
- 采购单：供应商、商品、数量、单价、日期、费用

要求：
1. 保留原图引用、OCR原文和结构化字段。
2. OCR原文与视觉模型推断必须区分；推断不得冒充标签原文。
3. 低清晰度、遮挡、反光、冲突字段标记待确认，不得自动补值。
4. 数字、百分比和单位保留原文并规范化双存。
5. 支持用户逐字段确认、修改或标记不适用。
6. 不凭图片自动判定质量等级、真伪或合格性。
7. API Key 仅服务端安全配置，不进入前端、仓库或日志。
8. OCR/视觉能力封装为可替换 adapter，记录服务名称和识别时间。

## 4. P0：采购单和商品图片
- 支持采购单照片或手工录入。
- 采购单可能包含多商品行，保留行号和原文。
- 校验数量×单价与行金额；冲突时提示复核。
- 商品外观图可用于档案和辅助检索，不能单凭外观推断材质与品质。

## 5. P0：标准导出与主仓库契约
与孙香玉确认字段后提供 JSON 导出和接口说明，至少包含 Product、ProductAttribute/Evidence、CostRecord、MarketQuote、SalesObservation。
字段名、单位、币种、时间格式固定；未知值为 null；模拟数据必须 is_simulated=true。

## 6. P1：接入 Agent
不负责完整语音 Agent，但要提供导入函数/API，让纪嘉瑞的 Agent 能把语音/文字提取结果写入或更新 Product、CostRecord。说明幂等更新规则。

## 7. 安全
上传文件保存在本地私有目录或受控存储，不提交 Git；限制 MIME、格式、大小；校验文件内容；安全处理文件名；日志不记录密钥和无关顾客个人信息。

## 8. 验收标准
1. 吊牌图能识别可见品牌/款号/尺码字段。
2. 洗水标能识别纤维成分与比例；不清晰时标记待确认。
3. 含绒量/绒子含量与充绒量不混淆。
4. 采购单能提取数量、单价；金额冲突提示复核。
5. 用户可逐字段确认/修改，保留原始识别文本。
6. 导出符合主仓库契约的 JSON。
7. 超大文件、空文件、错误格式、损坏图片有测试。
8. 提供经授权并脱敏的真实样例和明确标注的模拟样例。
9. 提交可运行演示、测试命令/结果、截图或录屏、字段说明。

不要求本阶段实现自动质量评级、真伪判断、全网爬虫或自动调价。

## 9. 汇报格式
- 代码提交链接和已完成项
- 演示步骤
- OCR原文与结构化结果样例
- 字段核验/置信度处理方式
- 自动化测试结果
- 未完成与阻塞问题
