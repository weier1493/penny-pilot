# PennyPilot

## 项目定位

PennyPilot 是一个面向个人日常消费的桌面记账工具。用户可以通过表单手动记账，也可以用自然语言描述消费内容。系统使用 AI 识别消费信息并生成消费诊断，同时由程序完成金额校验、数据统计和图表生成，兼顾记账效率与结果可靠性。

## 项目结构

```text
PennyPilot/
├── main.py                 # Qt 应用入口和全局样式加载
├── dbmanager.py            # SQLite 数据访问、校验和查询事务
├── analytics.py            # 收支汇总、趋势、预算和诊断快照
├── date_utils.py           # 日期、月份与统计周期工具
├── ai/
│   ├── config.py           # AI 环境配置与密钥脱敏
│   ├── llm_client.py       # 文本、JSON 和 Function Calling 客户端
│   ├── bookkeeping.py      # 自然语言记账草稿与确认服务
│   ├── diagnosis.py        # 有证据约束的月度消费诊断
│   └── agent.py            # 只读财务 Agent 工具路由与对话
├── ui/
│   ├── main_window.py      # 主窗口、导航和页面刷新联动
│   ├── dashboard.py        # 财务总览和图表
│   ├── transaction_form.py # 快速记账表单
│   ├── transactions.py     # 账目筛选、编辑和删除
│   ├── budget.py           # 预算设置与执行情况
│   ├── ai_page.py          # AI 标签页容器
│   ├── ai_bookkeeping.py   # AI 记账页面
│   ├── ai_diagnosis.py     # AI 消费诊断页面
│   ├── ai_agent.py         # 财务 Agent 对话页面
│   ├── ai_worker.py        # AI 后台线程与任务分发
│   └── styles.qss          # 全局 Qt 样式
├── tests/                  # AI、统计和 Qt 离屏测试
└── scripts/                # 连接检查与本地演示
```

## 功能清单

- **手动记账**：填写金额、分类、日期和备注，新增收入或支出记录。
- **自然语言记账**：输入消费描述，由 AI 提取金额、分类和日期，并在用户确认后保存。
- **账目管理**：浏览、筛选、编辑和删除历史账目。
- **预算设置**：设置月度分类预算，查看预算余额和超支情况。
- **统计分析**：通过分类占比、消费趋势和预算执行图表展示消费情况。
- **消费诊断**：由程序汇总统计数据，再由 AI 生成易于理解的消费分析与建议。

## AI 功能与开发

AI 源码在 `ai/`，界面源码在 `ui/`，AI 与界面测试在 `tests/`，演示与连接检查在 `scripts/`。
核心后端及原有 `test_analytics.py` 保持原位。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
# 首次配置：将 .env.example 复制为 .env，在本地填写 DeepSeek Key；不要提交 .env。
.\.venv\Scripts\python.exe -m unittest discover -v
# 离线 Agent 演示，无需 Key、不消耗 API
.\.venv\Scripts\python.exe .\scripts\demo_agent.py
# 以下会调用真实 API
.\.venv\Scripts\python.exe .\scripts\check_deepseek.py
.\.venv\Scripts\python.exe .\scripts\demo_bookkeeping.py
```

模块接口、安全限制及 GUI 接入见 [AI 说明](ai/README.md)。
