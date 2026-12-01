"""月度消费诊断服务测试，验证统计证据约束和错误边界。"""

import unittest
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock
from back.dbmanager import DBmanager
from back.analytics import AnalyticsService
from ai.diagnosis import DiagnosisService, DiagnosisError
from ai.llm_client import LLMError


class DiagnosisTests(unittest.TestCase):
    """诊断报告应只使用数据库产生的真实证据。"""

    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.db=DBmanager(Path(self.tmp.name)/'test.db');self.analytics=AnalyticsService(self.db)
        self.llm=Mock();self.service=DiagnosisService(self.analytics,self.llm)
        self.category=self.db.add_category('餐饮','expense')
        self.llm.generate_json.return_value={'recommendations':[{'evidence_id':'summary','advice':'watch_balance'}]}
    def seed(self):
        """写入收入、支出和预算，形成可诊断的月度数据。"""

        self.db.add_transaction('expense',3500,self.category['id'],'2026-11-03')
        salary=self.db.add_category('工资','income')
        self.db.add_transaction('income',10000,salary['id'],'2026-11-01')
        self.db.set_budget(self.category['id'],'2026-11',3000)
    def test_grounded_report(self):
        self.seed();report=self.service.diagnose('2026-11')
        self.assertEqual(report.status,'ok')
        self.assertEqual(report.snapshot,self.analytics.get_diagnosis_snapshot('2026-11'))
        self.assertEqual(report.recommendations[0].evidence['balance_cents'],6500)
        self.assertTrue(any(f.topic=='potential_anomaly' and f.evidence['expense_cents']==3500 for f in report.findings))
        self.assertTrue(any(f.topic=='budget' and f.evidence['over_budget'] for f in report.findings))
        self.assertIn('habit',[f.topic for f in report.findings])
        payload=json.loads(self.llm.generate_json.call_args.args[0])
        self.assertEqual(payload['snapshot'],report.snapshot)
        json.loads(report.model_dump_json())
    def test_no_data_skips_api_but_preserves_budget(self):
        self.db.set_budget(self.category['id'],'2026-11',0)
        report=self.service.diagnose('2026-11')
        self.assertEqual(report.status,'no_data');self.llm.generate_json.assert_not_called()
        self.assertIsNone(report.snapshot['budget_status'][0]['usage_ratio'])
    def test_fabricated_numbers_and_text_rejected(self):
        self.seed()
        for result in [{'recommendations':[{'evidence_id':'summary','advice':'watch_balance','amount':999}]}, {'recommendations':[], 'summary':'花了999元'}, {'recommendations':[{'evidence_id':'fake','advice':'keep_tracking'}]}, {'recommendations':[{'evidence_id':'summary','advice':'review_peak'}]}]:
            self.llm.generate_json.return_value=result
            with self.assertRaises(DiagnosisError):self.service.diagnose('2026-11')
    def test_api_error(self):
        self.seed();self.llm.generate_json.side_effect=LLMError('网络错误')
        with self.assertRaises(LLMError):self.service.diagnose('2026-11')
    def test_invalid_month(self):
        with self.assertRaises(ValueError):self.service.diagnose('2026-13')
        self.llm.generate_json.assert_not_called()
    def test_budget_and_peak_recommendations(self):
        self.seed()
        self.llm.generate_json.return_value={'recommendations':[{'evidence_id':'budget:0','advice':'adjust_budget'},{'evidence_id':'peak:2','advice':'review_peak'}]}
        report=self.service.diagnose('2026-11')
        self.assertEqual(report.recommendations[0].evidence['remaining_cents'],-500)
        self.assertEqual(report.recommendations[1].evidence['period'],'2026-11-03')
    def test_income_only(self):
        c=self.db.add_category('工资','income');self.db.add_transaction('income',100,c['id'],'2026-11-01')
        report=self.service.diagnose('2026-11')
        self.assertEqual(report.status,'ok');self.assertFalse(any(f.topic=='potential_anomaly' for f in report.findings))

if __name__=='__main__':unittest.main()
