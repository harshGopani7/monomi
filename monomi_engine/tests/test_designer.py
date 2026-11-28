import unittest
from monomi_engine.client.designer import PrecomputationDesigner

class TestPrecomputationDesigner(unittest.TestCase):
    def setUp(self):
        self.designer = PrecomputationDesigner()

    def test_workload_analysis(self):
        workload = [
            "SELECT SUM(l_extendedprice * (1 - l_discount)) FROM lineitem;",
            "SELECT l_partkey, SUM(l_extendedprice * (1 - l_discount) * (1 + l_tax)) FROM lineitem GROUP BY l_partkey;",
            "SELECT COUNT(*) FROM orders;"
        ]
        recommendations = self.designer.analyze_workload(workload)
        self.assertEqual(len(recommendations), 2)
        rec_cols = {r["column_name"] for r in recommendations}
        self.assertIn("l_gross_cost", rec_cols)
        self.assertIn("l_net_revenue", rec_cols)

    def test_ddl_generation(self):
        recommendations = [
            {"table": "lineitem", "column_name": "l_net_revenue", "encryption_type": "paillier", "expression": "l_extendedprice * (1 - l_discount)"}
        ]
        ddls = self.designer.generate_alter_table_ddl(recommendations)
        self.assertEqual(len(ddls), 1)
        self.assertEqual(ddls[0], "ALTER TABLE lineitem_enc ADD COLUMN l_net_revenue TEXT;")

if __name__ == '__main__':
    unittest.main()

