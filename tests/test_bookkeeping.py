"""自然语言记账服务的解析、校验、确认和续存测试。"""

import unittest
from datetime import date
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import Mock, patch
from ai.bookkeeping import BookkeepingService, DraftError, SaveError, amount_to_cents
from ai.llm_client import LLMError
from back.dbmanager import DBmanager


class BookkeepingTests(unittest.TestCase):
    """验证草稿在用户确认前不会写入正式账本。"""

    def setUp(self):
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.db=DBmanager(Path(self.temp.name)/'test.db')
        self.food=self.db.add_category('餐饮','expense')
        self.salary=self.db.add_category('工资','income')
        self.llm=Mock();self.service=BookkeepingService(self.db,self.llm)
        self.entry=dict(kind='expense',amount='25.10',occurred_on='2026-11-29',category_name='餐饮',note='午饭')
        self.reply([self.entry])
    def reply(self,entries,questions=None):
        """设置模型返回的候选账目和澄清问题。"""

        self.llm.generate_json.return_value={'entries':entries,'questions':questions or []}

    def count(self):
        """返回当前数据库中的账目总数。"""

        return self.db.list_transactions()['total']
    def test_multiple_preview_confirm_and_repeat(self):
        self.reply([self.entry,dict(self.entry,kind='income',amount='5000',category_name='工资')])
        draft=self.service.parse('昨天午饭25.10元，工资5000元',today=date(2026,11,30))
        self.assertEqual(draft.status,'pending_confirmation');self.assertEqual(self.count(),0)
        self.assertEqual([b.amount_cents for b in draft.bills],[2510,500000])
        with self.assertRaises(DraftError): self.service.confirm(draft.draft_id)
        saved=self.service.confirm(draft.draft_id,confirmed=True)
        self.assertEqual(self.count(),2)
        self.assertEqual(saved,self.service.confirm(draft.draft_id,confirmed=True))
        self.assertEqual(self.count(),2)
        self.assertIn('2026-11-30',self.llm.generate_json.call_args.args[0])
    def test_amounts(self):
        for value,expected in [('0.01',1),('1.10',110),('001.20',120)]: self.assertEqual(amount_to_cents(value),expected)
        for value in ['0','-1','1.001','NaN','Infinity','1e2','99999999999999999999',True,1.2,None]:
            with self.subTest(value=value),self.assertRaises(ValueError): amount_to_cents(value)
    def test_clarification_blocks_whole_draft(self):
        for changes in [dict(amount=None),dict(amount='1.001'),dict(occurred_on='2026-02-30'),dict(occurred_on=None),dict(category_name='编造'),dict(kind=None),dict(category_name='工资')]:
            self.reply([self.entry,dict(self.entry,**changes)])
            draft=self.service.parse('示例')
            self.assertEqual(draft.status,'needs_clarification');self.assertTrue(draft.questions)
            with self.assertRaises(DraftError):self.service.confirm(draft.draft_id,confirmed=True)
        self.assertEqual(self.count(),0)
    def test_disabled_category(self):
        self.db.set_category_active(self.food['id'],False)
        self.assertEqual(self.service.parse('午饭25元').status,'needs_clarification')
    def test_category_changes_before_confirmation(self):
        draft=self.service.parse('午饭25元')
        self.db.set_category_active(self.food['id'],False)
        with self.assertRaises(DraftError):self.service.confirm(draft.draft_id,confirmed=True)
        self.assertEqual(self.count(),0)
    def test_schema_rejects_ids_and_numeric_amount(self):
        for changes in [dict(category_id=999),dict(amount=25.1),dict(kind='transfer')]:
            self.reply([dict(self.entry,**changes)])
            with self.assertRaises(DraftError):self.service.parse('示例')
        self.assertEqual(self.count(),0)
    def test_empty_questions_and_cancellation(self):
        self.reply([]);self.assertTrue(self.service.parse('你好').questions)
        self.reply([self.entry],['是否人民币？'])
        self.assertEqual(self.service.parse('示例').status,'needs_clarification')
        self.reply([self.entry]);draft=self.service.parse('午饭25元')
        self.service.cancel(draft.draft_id)
        with self.assertRaises(DraftError):self.service.confirm(draft.draft_id,confirmed=True)
    def test_network_error_and_invalid_input(self):
        self.llm.generate_json.side_effect=LLMError('连接失败')
        with self.assertRaises(LLMError):self.service.parse('午饭25元')
        for text in ['',None,'x'*12001]:
            with self.assertRaises(DraftError):self.service.parse(text)
        self.assertEqual(self.count(),0)
    def test_partial_save_resume(self):
        self.reply([self.entry,self.entry]);draft=self.service.parse('两笔午饭')
        original=self.db.add_transaction
        calls=0
        def failing(**kwargs):
            nonlocal calls
            calls+=1
            if calls==2:raise RuntimeError('database error')
            return original(**kwargs)
        with patch.object(self.db,'add_transaction',side_effect=failing):
            with self.assertRaises(SaveError) as caught:self.service.confirm(draft.draft_id,confirmed=True)
        self.assertEqual(caught.exception.saved_count,1);self.assertEqual(self.count(),1)
        self.assertEqual(len(self.service.confirm(draft.draft_id,confirmed=True)),2)
        self.assertEqual(self.count(),2)
    def test_returned_draft_cannot_change_saved_values(self):
        draft=self.service.parse('午饭25元')
        forged=draft.model_copy(update={'bills':()})
        self.assertEqual(len(self.service.confirm(forged.draft_id,confirmed=True)),1)

if __name__=='__main__':unittest.main()
