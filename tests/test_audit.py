import copy
import unittest
from audit import paired, run
from verify import check_run


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.rows=[dict(id=i,stem='same',topic='math',pred=p,gold=p) for i,p in enumerate('AB')]

    def test_no_change(self):
        r=paired(self.rows,self.rows)
        self.assertEqual((r['counts'],r['exploratory_sign_test']),({'retained':1},1))

    def test_missing_and_duplicate(self):
        for bad in [[],self.rows[:1],self.rows*2]:
            with self.assertRaises(ValueError): paired(self.rows,bad)

    def test_reference_change(self):
        altered=copy.deepcopy(self.rows)
        altered[0]['gold']='B'
        with self.assertRaises(ValueError): paired(self.rows,altered)

    def test_invalid_label(self):
        self.rows[0]['pred']='?'
        with self.assertRaises(ValueError): paired(self.rows,self.rows)

    def test_stem_unit(self):
        r=run()
        self.assertEqual((r['stems'],r['counts']['fixed'],r['counts']['regressed']),(24,5,3))
        self.assertAlmostEqual(r['exploratory_sign_test'],.7265625)

    def test_replay(self):
        for i in [False,True]: check_run(i)
