"""财务 Agent 工具调用、上下文和客户端协议测试。"""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from ai.agent import FinancialAgent
from ai.llm_client import LLMError
from back.analytics import AnalyticsService
from back.dbmanager import DBmanager


def call(name, args, cid="c1"):
    """构造一条包含单个工具调用的模型响应。"""

    return {
        "role": "assistant",
        "tool_calls": [
            {
                "id": cid,
                "type": "function",
                "function": {
                    "name": name,
                    "arguments": json.dumps(args),
                },
            }
        ],
    }


def final(ids):
    """构造只返回证据编号的最终模型响应。"""

    return {"role": "assistant", "content": json.dumps({"evidence_ids": ids})}


class AgentTests(unittest.TestCase):
    """验证 Agent 的只读工具、对话上下文和异常边界。"""

    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.db=DBmanager(Path(self.tmp.name)/'test.db');c=self.db.add_category('餐饮','expense')
        self.db.add_transaction('expense',2510,c['id'],'2026-11-01')
        self.client=Mock();self.agent=FinancialAgent(self.db,AnalyticsService(self.db),self.client)
    def test_summary_and_context(self):
        self.client.chat_tools.side_effect=[call('monthly_summary',{'month':'2026-11'}),final(['r1']),call('budget_status',{'month':'2026-11'}),final(['r1'])]
        reply=self.agent.ask('十一月支出多少')
        self.assertEqual(reply.results[0]['data']['total_expense_cents'],2510)
        second=self.client.chat_tools.call_args_list[1].args[0]
        self.assertEqual(second[-1]['tool_call_id'],'c1')
        self.agent.ask('那预算呢')
        self.assertIn('十一月支出多少',str(self.client.chat_tools.call_args_list[2].args[0]))
        self.agent.reset();self.assertEqual(self.agent._turns,[])
    def test_read_tools(self):
        for name,args in [('query_transactions',{'start_date':'2026-11-01','end_date':'2026-11-30'}),('category_analysis',{'start_date':'2026-11-01','end_date':'2026-11-30'}),('compare_months',{'first_month':'2026-10','second_month':'2026-11'}),('budget_status',{'month':'2026-11'})]:
            self.client.chat_tools.side_effect=[call(name,args),final(['r1'])]
            self.assertTrue(self.agent.ask('查询').results[0]['ok'])
        self.assertEqual(self.db.list_transactions()['total'],1)
    def test_invalid_and_write_tools(self):
        for name,args in [('delete_transaction',{'id':1}),('monthly_summary',{'month':'2026-13'}),('query_transactions',{'start_date':'2026-12-01','end_date':'2026-01-01'}),('query_transactions',{'start_date':'2026-11-01','end_date':'2026-11-30','limit':True}),('monthly_summary',{'month':'2026-11','sql':'DROP TABLE'})]:
            self.client.chat_tools.side_effect=[call(name,args),final(['r1'])]
            self.assertFalse(self.agent.ask('查询').results[0]['ok'])
        self.assertEqual(self.db.list_transactions()['total'],1)
    def test_limits(self):
        self.client.chat_tools.side_effect=None;self.client.chat_tools.return_value=call('monthly_summary',{'month':'2026-11'})
        self.assertTrue(self.agent.ask('循环').limited)
        self.assertEqual(self.client.chat_tools.call_count,4)
    def test_draft_never_saved(self):
        self.client.chat_tools.side_effect=[call('prepare_bookkeeping',{'text':'午饭25元'}),final(['r1'])]
        self.client.generate_json.return_value={'entries':[{'kind':'expense','amount':'25','occurred_on':'2026-11-30','category_name':'餐饮','note':'午饭'}],'questions':[]}
        reply=self.agent.ask('记午饭25元')
        self.assertEqual(reply.results[0]['data']['status'],'pending_confirmation')
        self.assertEqual(self.db.list_transactions()['total'],1)
    def test_malformed_final_and_network(self):
        self.client.chat_tools.return_value={'content':'你花了999元'}
        with self.assertRaises(LLMError):self.agent.ask('查询')
        self.client.chat_tools.side_effect=LLMError('连接失败')
        with self.assertRaises(LLMError):self.agent.ask('查询')
        self.assertEqual(self.agent._turns,[])
    def test_parallel_calls_limit(self):
        message=call('monthly_summary',{'month':'2026-11'})
        message['tool_calls']*=9
        self.client.chat_tools.return_value=message
        self.assertTrue(self.agent.ask('查询').limited)
    def test_false_evidence(self):
        self.client.chat_tools.return_value=final(['invented'])
        with self.assertRaises(LLMError):self.agent.ask('查询')
    def test_empty_input(self):
        with self.assertRaises(ValueError):self.agent.ask('')
        self.client.chat_tools.assert_not_called()

class FunctionCallingClientTests(unittest.TestCase):
    """验证 LLMClient 的 Function Calling 请求与响应解析。"""

    def test_tool_protocol(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from ai.config import AIConfig
        from ai.llm_client import LLMClient
        with patch('ai.llm_client.OpenAI') as factory:
            sdk=factory.return_value
            message=Mock();message.model_dump.return_value=call('monthly_summary',{'month':'2026-11'})
            sdk.chat.completions.create.return_value=SimpleNamespace(choices=[SimpleNamespace(finish_reason='tool_calls',message=message)])
            client=LLMClient(AIConfig(api_key='mock-secret',base_url='https://api.deepseek.com',model='deepseek-flash'))
            result=client.chat_tools([{'role':'user','content':'查询'}],[])
            self.assertTrue(result['tool_calls'])
            self.assertEqual(sdk.chat.completions.create.call_args.kwargs['extra_body'],{'thinking':{'type':'disabled'}})
            sdk.chat.completions.create.return_value=SimpleNamespace(choices=[])
            with self.assertRaises(LLMError):client.chat_tools([],[])


if __name__ == "__main__":
    unittest.main()
