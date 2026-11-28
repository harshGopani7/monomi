import re
from typing import List, Dict, Set
from sqlglot import exp

class PrecomputationDesigner:
    """
    Automated Physical Schema Designer for Monomi.
    Analyzes an input SQL query workload, identifies per-row cross-column expressions
    that cannot be evaluated under standard addition homomorphic encryption (AHE),
    and recommends materialized columns to create on the server.
    """
    def __init__(self):
        # Known precomputation templates
        self.rules = [
            {
                "pattern": r"(extendedprice\s*\*\s*\(1\s*-\s*discount\)\s*\*\s*\(1\s*\+\s*tax\))",
                "col_name": "l_gross_cost",
                "table": "lineitem",
                "type": "paillier",
                "sql_expr": "l_extendedprice * (1 - l_discount) * (1 + l_tax)"
            },
            {
                "pattern": r"(extendedprice\s*\*\s*\(1\s*-\s*discount\))",
                "col_name": "l_net_revenue",
                "table": "lineitem",
                "type": "paillier",
                "sql_expr": "l_extendedprice * (1 - l_discount)"
            }
        ]

    def analyze_workload(self, sql_queries: List[str]) -> List[Dict[str, str]]:
        recommended = []
        seen = set()

        for q in sql_queries:
            q_clean = q.lower().replace("l_", "")
            for rule in self.rules:
                if re.search(rule["pattern"], q_clean):
                    key = (rule["table"], rule["col_name"])
                    if key not in seen:
                        seen.add(key)
                        recommended.append({
                            "table": rule["table"],
                            "column_name": rule["col_name"],
                            "encryption_type": rule["type"],
                            "expression": rule["sql_expr"]
                        })
        return recommended

    def generate_alter_table_ddl(self, recommendations: List[Dict[str, str]]) -> List[str]:
        ddls = []
        for rec in recommendations:
            tbl = f"{rec['table']}_enc"
            col = rec["column_name"]
            ddls.append(f"ALTER TABLE {tbl} ADD COLUMN {col} TEXT;")
        return ddls

