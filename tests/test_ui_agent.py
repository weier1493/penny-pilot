"""离屏 Qt 页面测试，覆盖 Agent 对话和诊断报告展示。"""

import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import time
import unittest
from unittest.mock import Mock
from datetime import date
from tests import test_diagnosis as diagnosis_tests
from ai.llm_client import LLMError
from PySide6.QtWidgets import QApplication
from ui.ai_agent import FinancialAgentPage
from ui.ai_diagnosis import AIDiagnosisPage
from ui.ai_page import AIPage


class DiagnosisPresentationTests(unittest.TestCase):
    """复用诊断测试数据，验证报告面向用户的呈现结果。"""

    setUp = diagnosis_tests.DiagnosisTests.setUp
    seed = diagnosis_tests.DiagnosisTests.seed

    def test_readable_findings_and_deduplication(self):
        self.seed()
        self.llm.generate_json.return_value = {'recommendations': [
            {'evidence_id': 'summary', 'advice': 'keep_tracking'},
            {'evidence_id': 'habit', 'advice': 'keep_tracking'},
            {'evidence_id': 'category:0', 'advice': 'review_category'},
        ]}
        report = self.service.diagnose('2026-11')
        self.assertEqual(len(report.recommendations), 2)
        self.assertIn('餐饮', report.recommendations[1].message)
        self.assertTrue(any('2026-11-03' in f.message for f in report.findings))
        self.assertTrue(any('仅一天' in f.message for f in report.findings))
        self.assertTrue(any('共 2 天' in text for text in report.limitations))
        self.assertFalse(any('share_percent' in text for text in report.limitations))

    def test_invalid_selection_after_duplicate_still_rejected(self):
        self.seed()
        self.llm.generate_json.return_value = {'recommendations': [
            {'evidence_id': 'summary', 'advice': 'keep_tracking'},
            {'evidence_id': 'fake', 'advice': 'keep_tracking'},
        ]}
        from ai.diagnosis import DiagnosisError
        with self.assertRaises(DiagnosisError):
            self.service.diagnose('2026-11')

    def test_current_month_scope(self):
        self.db.add_transaction('expense', 100, self.category['id'], date.today().isoformat())
        report = self.service.diagnose(date.today().strftime('%Y-%m'))
        self.assertTrue(any('阶段分析' in text for text in report.limitations))


class AgentPageTests(unittest.TestCase):
    """验证 Agent 页面交互、后台线程和标签页集成。"""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.page = FinancialAgentPage(':memory:')
        self.agent = Mock()
        self.agent.ask.return_value.model_dump.return_value = {'answer': '查询结果：¥60.50', 'limited': False}
        self.page.worker.get_agent_service = Mock(return_value=self.agent)
        self.addCleanup(self.close_page)

    def close_page(self):
        """停止页面线程并关闭窗口。"""

        self.assertTrue(self.page.shutdown())
        self.app.processEvents()
        self.page.close()

    def settle(self):
        """处理 Qt 事件，等待异步页面请求结束。"""

        deadline = time.monotonic() + 3
        while self.page.busy and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(.005)
        self.assertFalse(self.page.busy)

    def test_ask_followup_reset(self):
        for question in ('2026年12月支出多少？', '预算呢？'):
            self.page.question.setPlainText(question)
            self.page.send()
            self.assertTrue(self.page.busy)
            self.assertFalse(self.page.send_button.isEnabled())
            self.settle()
        self.assertEqual(self.agent.ask.call_count, 2)
        self.assertIn('¥60.50', self.page.conversation.toPlainText())
        self.page.worker.agent = self.agent
        self.page.reset_conversation()
        self.settle()
        self.agent.reset.assert_called_once()
        self.assertEqual(self.page.conversation.toPlainText(), '')

    def test_error_recovery_and_empty_input(self):
        self.page.send()
        self.assertFalse(self.page.busy)
        self.agent.ask.side_effect = LLMError('模拟网络错误')
        self.page.question.setPlainText('问题')
        self.page.send()
        self.settle()
        self.assertTrue(self.page.send_button.isEnabled())
        self.assertIn('模拟网络错误', self.page.conversation.toPlainText())

    def test_reset_without_api_configuration(self):
        self.page.reset_conversation()
        self.settle()
        self.page.worker.get_agent_service.assert_not_called()

    def test_integrated_tabs_and_shutdown(self):
        page = AIPage(':memory:')
        self.assertIsInstance(page.agent_page, FinancialAgentPage)
        self.assertEqual(page.tabs.count(), 3)
        self.assertTrue(page.shutdown())
        page.close()

    def test_report_labels(self):
        page = AIDiagnosisPage(':memory:')
        page.display_report({'month': '2026-12', 'recommendations': [
            {'message': '复核餐饮', 'evidence_id': 'category:0', 'evidence': {'category_name': '餐饮'}}
        ]})
        text = page.report_output.toPlainText()
        self.assertIn('对应证据：餐饮', text)
        self.assertNotIn('category:0', text)
        page.close()

