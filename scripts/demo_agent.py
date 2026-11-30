"""Offline Agent demonstration; no API key or network required."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import json
from tempfile import TemporaryDirectory
from unittest.mock import Mock
from dbmanager import DBmanager
from analytics import AnalyticsService
from ai.agent import FinancialAgent

def main():
    with TemporaryDirectory() as folder:
        db=DBmanager(Path(folder)/'demo.db')
        category=db.add_category('餐饮','expense')
        db.add_transaction('expense',2510,category['id'],'2026-11-01')
        client=Mock()
        client.chat_tools.side_effect=[
            {'role':'assistant','tool_calls':[{'id':'demo1','type':'function','function':{'name':'monthly_summary','arguments':json.dumps({'month':'2026-11'})}}]},
            {'role':'assistant','content':json.dumps({'evidence_ids':['r1']})}]
        print('离线演示：2026年11月支出多少？')
        print(FinancialAgent(db,AnalyticsService(db),client).ask('2026年11月支出多少？').answer)
        print('原始账单数量：',db.list_transactions()['total'])

if __name__=='__main__':main()
