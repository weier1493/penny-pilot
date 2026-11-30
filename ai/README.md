# 自然语言记账接口

`BookkeepingService(db, llm)` 不拥有 LLMClient 的生命周期，调用方负责 close。
同一轮 parse/confirm 必须使用同一个 service 实例。GUI 请在工作线程调用网络接口。

```python
from ai.config import AIConfig
from ai.llm_client import LLMClient
from ai.bookkeeping import BookkeepingService
from dbmanager import DBmanager

client = LLMClient(AIConfig.from_env())
service = BookkeepingService(DBmanager("pennypilot.db"), client)
draft = service.parse("昨天午饭25.10元，今天工资5000元")
# draft.model_dump(mode="json") 可以转为前端所需字典
# needs_clarification: 展示 questions，让用户重新提供完整描述并再次 parse
# pending_confirmation: 展示 bills，仅在用户明确点击确认后执行：
# rows = service.confirm(draft.draft_id, confirmed=True)
# 取消：service.cancel(draft.draft_id)
# 应用退出时：client.close()
```

数据库须事先具有合适的启用分类，服务不会创建分类。仅支持人民币。
金额接受正数元字符串且最多两位小数，用 Decimal 转为整数分，超精度不自动舍入。
相对日期由模型依据 today 解析；未说明日期默认当天。可显式传 `today=date(...)`。
模型可能误解文本，账单必须人工核对。需要修改时取消旧草稿并重新解析完整描述。
草稿仅内存保存；重启后失效。已确认草稿重复确认在同一实例内不会重复入账。

错误：LLMError 为模型/网络错误，DraftError 为输入、结构或确认状态错误。
现有后端逐笔提交，多笔保存不是原子事务。SaveError.saved_count 表示已保存数量；
在同一 service 上使用同一 draft_id 重试可续存，不应重新解析整个批次后重存。
进程重启后请先核对已保存记录，再处理剩余账目。跨进程不保证幂等。
确认前重新校验启用分类；停用、改名或类型变化将阻止未保存账目入库。

运行自动测试（不消耗 API）：
`.\.venv\Scripts\python.exe -m unittest discover -v`

运行完整交互演示（调用真实 API）：
`.\.venv\Scripts\python.exe .\scripts\demo_bookkeeping.py`

演示使用临时数据库并预置餐饮、交通、购物、工资分类，退出后删除演示数据。
可输入“昨天午饭25.10元，今天地铁3元，今天收到工资5000元”，核对后输入 YES 保存。
输入“昨天吃饭花了一些钱”可演示澄清流程。演示不会修改正式账本。

## 月度消费诊断

```python
from analytics import AnalyticsService
from ai.diagnosis import DiagnosisService

report = DiagnosisService(AnalyticsService(db), client).diagnose("2026-11")
data = report.model_dump(mode="json")
```

调用方创建并持有 db 和 client，退出时关闭 client。GUI 应在工作线程调用。
报告包含 status、message、snapshot、findings、recommendations 和 limitations。
无账目时 status=no_data，不调用模型，仍保留已有预算。
findings 覆盖收支、分类、逐日趋势、预算以及支出最高日复核提示。
recommendations 由 DeepSeek 从真实证据及适用建议代码中选择，服务使用固定中文文案呈现。
模型不能提供自由文本、金额、比例或新记录；引用不存在的证据、错误建议或额外字段会抛 DiagnosisError。
所有数值原样来自 get_diagnosis_snapshot；最高日只进行比较筛选，不生成虚构阈值或金额。
无历史月份和单笔明细，不确认欺诈或异常交易，也不推断长期消费习惯。
模型错误抛 LLMError，月份错误抛 ValueError。服务不写数据库，不自动重试。

## 只读财务 Agent

```python
from ai.agent import FinancialAgent
agent = FinancialAgent(db, AnalyticsService(db), client)
reply = agent.ask("对比2026年10月和11月的消费，再看看11月预算")
print(reply.answer)
# reply.model_dump(mode="json") 包含 answer、results 和 limited
agent.ask("列出11月的餐饮消费分类占比")
agent.reset()  # 清除对话上下文
```

同一用户保留同一个 Agent 实例，不同用户不能共享实例；GUI 网络调用放工作线程。
支持账目分页查询、月度收支、分类、预算、月份对比、记账草稿和月度诊断。
工具参数使用严格 Pydantic 校验。日期范围最多366天，账单单页最多100笔。
默认最多4轮、8次工具调用；记账/诊断工具各自可能再调用一次模型。
保留最近4轮对话，reset只清理上下文，不取消记账草稿。
记账草稿存于 agent.bookkeeping；GUI 完整展示并经用户确认后可单独调用
agent.bookkeeping.confirm(draft_id, confirmed=True)，Agent 没有该工具，不能执行确认。

模型负责选择工具及证据，最终只允许返回证据ID；程序从工具结果生成自然语言。
这样可以保证回答数值来自真实数据，但不提供任意自由发挥的模型文案。
月份对比提供各月原始收支及分类；不猜测消费变化原因。
工具错误脱敏返回，模型可修正参数；达到上限则返回已有结果和limited=True。
LLMError表示网络或响应证据校验失败，输入错误为ValueError。
上下文仅内存保存，应用退出即清除。工具数据会发送给配置的模型服务。
Function Calling协议参考：https://api-docs.deepseek.com/guides/tool_calls/

## 模块与目录

- config.py / llm_client.py：配置、脱敏错误、文本/JSON/Function Calling。
- bookkeeping.py：解析、校验、待确认草稿，显式确认保存。
- diagnosis.py：真实统计快照与受约束诊断。
- agent.py：工具路由、参数验证、轮数限制和连续对话。
- ../tests/：AI Mock测试；后端原测试仍位于根目录。
- ../scripts/：check_deepseek.py、demo_bookkeeping.py 和离线 demo_agent.py。

离线完整 Agent 演示：`.\.venv\Scripts\python.exe .\scripts\demo_agent.py`。
真实 Agent 使用 AIConfig.from_env() 创建 LLMClient 并传入 FinancialAgent，
再 ask("2026年11月支出多少？")；每次问答可能触发多个付费 API 请求。
此版本开发验收只运行 Mock 测试，未进行真实 Function Calling 联调。
