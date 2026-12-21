import unittest
import tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
import ledger

class Tests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)/'test.db'
        self.call('create','1')

    def call(self, action, who=None):
        return ledger.run(self.path,action,'workshop',who)

    def test_order_and_rejoin(self):
        one=self.call('join','One')
        self.assertEqual(one,self.call('join',' ONE '))
        two=self.call('join','two')
        self.call('join','three')
        self.assertEqual(self.call('cancel','one'),('promoted',two[0]))
        self.assertEqual(self.call('join','one')[1],'waiting')
        self.assertEqual(len(self.call('audit')),6)

    def test_rollback_during_promotion(self):
        self.call('join','A')
        self.call('join','B')
        before=self.call('roster'),self.call('audit')
        real=ledger.change
        def fail(db,ticket,state):
            real(db,ticket,state)
            if state=='confirmed':
                raise RuntimeError()
        with patch('ledger.change',fail), self.assertRaises(RuntimeError):
            self.call('cancel','A')
        self.assertEqual(before,(self.call('roster'),self.call('audit')))

    def test_simultaneous_requests(self):
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(lambda i:self.call('join',str(i%12)),range(36)))
        roster=self.call('roster')
        self.assertEqual(len(roster),12)
        self.assertEqual(sum(r[2]=='confirmed' for r in roster),1)

    def test_isolation(self):
        ledger.run(self.path,'create','other','2')
        self.call('join','x')
        self.assertEqual(ledger.run(self.path,'roster','other'),[])
