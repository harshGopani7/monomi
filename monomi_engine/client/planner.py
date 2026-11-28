import sqlglot
from sqlglot import exp
from typing import Dict, Any, List, Tuple
from monomi_engine.crypto.paillier import PaillierPublicKey, PaillierPrivateKey
from monomi_engine.crypto.deterministic import DeterministicCipher
from monomi_engine.crypto.ope import LinearOPE
from monomi_engine.server.db_server import MonomiDatabaseServer

class MonomiClientPlanner:
    """
    Client-side AST parser, split execution planner, and local coordinator.
    Translates standard plaintext SQL -> RemoteSQL (server with UDFs) + LocalPlan.
    Supports single tables and multi-table equi-joins on deterministically encrypted keys.
    """
    def __init__(self, pub_key: PaillierPublicKey, priv_key: PaillierPrivateKey, det_cipher: DeterministicCipher, server: MonomiDatabaseServer, ope_cipher: LinearOPE = None):
        self.pub_key = pub_key
        self.priv_key = priv_key
        self.det = det_cipher
        self.ope = ope_cipher if ope_cipher is not None else LinearOPE()
        self.server = server

        # Table & Column encryption classification
        self.enc_schema = {
            "orders": {
                "target_table": "orders_enc",
                "det_columns": ["o_orderkey", "o_custkey", "o_orderstatus", "o_orderdate"],
                "hom_columns": ["o_totalprice"],
                "ope_columns": {}
            },
            "lineitem": {
                "target_table": "lineitem_enc",
                "det_columns": ["l_orderkey", "l_partkey", "l_suppkey"],
                "plain_columns": ["l_linenumber", "l_discount", "l_tax"],
                "hom_columns": ["l_quantity", "l_extendedprice", "l_net_revenue", "l_gross_cost"],
                "ope_columns": {"l_quantity": "l_quantity_ope"}
            }
        }

    def _replace_conditions_in_where(self, where_clause):
        """Encrypts equality literals with DET and range literals with OPE."""
        if not where_clause:
            return

        # 1. Handle Equality (DET)
        for eq in where_clause.find_all(exp.EQ):
            if isinstance(eq.left, exp.Column) and isinstance(eq.right, exp.Literal):
                lit_val = eq.right.this
                enc_val = self.det.encrypt(lit_val)
                eq.right.replace(exp.Literal.string(enc_val))
            elif isinstance(eq.right, exp.Column) and isinstance(eq.left, exp.Literal):
                lit_val = eq.left.this
                enc_val = self.det.encrypt(lit_val)
                eq.left.replace(exp.Literal.string(enc_val))

        # 2. Handle Range Conditions (OPE) for <, <=, >, >=
        for comp_type in (exp.LT, exp.LTE, exp.GT, exp.GTE):
            for comp in where_clause.find_all(comp_type):
                if isinstance(comp.left, exp.Column) and isinstance(comp.right, exp.Literal):
                    col_name = comp.left.name
                    target_ope_col = self._resolve_ope_col(col_name)
                    if target_ope_col:
                        comp.left.replace(exp.Column(this=exp.to_identifier(target_ope_col)))
                        enc_lit = self.ope.encrypt(int(comp.right.this))
                        comp.right.replace(exp.Literal.number(enc_lit))
                elif isinstance(comp.right, exp.Column) and isinstance(comp.left, exp.Literal):
                    col_name = comp.right.name
                    target_ope_col = self._resolve_ope_col(col_name)
                    if target_ope_col:
                        comp.right.replace(exp.Column(this=exp.to_identifier(target_ope_col)))
                        enc_lit = self.ope.encrypt(int(comp.left.this))
                        comp.left.replace(exp.Literal.number(enc_lit))

    def _resolve_ope_col(self, col_name: str):
        for table_meta in self.enc_schema.values():
            ope_map = table_meta.get("ope_columns", {})
            if col_name in ope_map:
                return ope_map[col_name]
        return None

    def _check_and_rewrite_precomputation(self, expression) -> str:
        expr_str = expression.sql().replace(" ", "").lower()
        if "extendedprice*(1-discount)*(1+tax)" in expr_str or "l_extendedprice*(1-l_discount)*(1+l_tax)" in expr_str:
            return "l_gross_cost"
        if "extendedprice*(1-discount)" in expr_str or "l_extendedprice*(1-l_discount)" in expr_str:
            return "l_net_revenue"
        return None

    def plan_and_execute(self, sql_query: str) -> List[Dict[str, Any]]:
        ast = sqlglot.parse_one(sql_query)

        # Mapping from table name to target table name
        table_rename = {}
        for tbl in ast.find_all(exp.Table):
            t_orig = tbl.name.lower()
            if t_orig in self.enc_schema:
                t_target = self.enc_schema[t_orig]["target_table"]
                table_rename[t_orig] = t_target
                tbl.set("this", exp.to_identifier(t_target))

        # Rewrite column table qualifiers (e.g. orders.o_orderstatus -> orders_enc.o_orderstatus)
        for col in ast.find_all(exp.Column):
            if col.table and col.table.lower() in table_rename:
                col.set("table", exp.to_identifier(table_rename[col.table.lower()]))

        # 1. Target table for FROM
        from_table_node = ast.find(exp.From).this
        from_target = from_table_node.name

        # 2. Extract selects and map aggregations
        select_expressions = ast.expressions
        remote_selects = []
        local_decrypt_cols = []
        local_det_cols = []

        all_det_columns = set()
        for t_info in self.enc_schema.values():
            all_det_columns.update(t_info.get("det_columns", []))

        for idx, s in enumerate(select_expressions):
            alias = s.alias_or_name
            inner = s.this if isinstance(s, exp.Alias) else s
            if not alias:
                alias = f"col_{idx}"

            if isinstance(inner, exp.Sum):
                sum_arg = inner.this
                precomputed_col = self._check_and_rewrite_precomputation(sum_arg)
                target_col = precomputed_col if precomputed_col else sum_arg.sql()
                remote_selects.append(f"PAILLIER_SUM({target_col}) AS {alias}")
                local_decrypt_cols.append(alias)
            elif isinstance(inner, exp.Column):
                col_name = inner.name
                remote_selects.append(f"{inner.sql()} AS {alias}")
                if col_name in all_det_columns:
                    local_det_cols.append(alias)
            else:
                remote_selects.append(f"{inner.sql()} AS {alias}")

        # 3. Handle WHERE clause
        where_clause = ast.find(exp.Where)
        if where_clause:
            self._replace_conditions_in_where(where_clause)
            where_sql = f" {where_clause.sql()}"
        else:
            where_sql = ""

        # 4. Handle JOINs
        joins = list(ast.find_all(exp.Join))
        join_sql_parts = []
        for j in joins:
            join_sql_parts.append(f" {j.sql()}")
        join_sql = "".join(join_sql_parts)

        # 5. Handle GROUP BY
        group_by = ast.find(exp.Group)
        group_sql = f" {group_by.sql()}" if group_by else ""

        # 6. Handle HAVING clause
        having_clause = ast.find(exp.Having)
        having_filter = having_clause.this if having_clause else None

        # 7. Handle ORDER BY
        order_clause = ast.find(exp.Order)
        order_spec = []
        if order_clause:
            for ordered in order_clause.expressions:
                col_name = ordered.this.name if hasattr(ordered.this, "name") else ordered.this.sql()
                is_desc = bool(ordered.args.get("desc", False))
                order_spec.append((col_name, is_desc))

        # Construct RemoteSQL
        remote_sql = f"SELECT {', '.join(remote_selects)} FROM {from_target}{join_sql}{where_sql}{group_sql}"

        # 8. Execute RemoteSQL on Database Server
        server_rows = self.server.execute(remote_sql)

        # 9. Local Execution Plan: Decrypt & Post-process
        client_results = []
        for row in server_rows:
            processed_row = dict(row)
            for col in local_det_cols:
                if col in processed_row and processed_row[col] is not None:
                    processed_row[col] = self.det.decrypt(str(processed_row[col]))
            for col in local_decrypt_cols:
                if col in processed_row and processed_row[col] is not None:
                    enc_val = int(str(processed_row[col]), 16)
                    processed_row[col] = self.priv_key.decrypt(enc_val)
            client_results.append(processed_row)

        # 10. Local HAVING evaluation
        if having_filter:
            filtered_results = []
            for row in client_results:
                if self._eval_local_condition(having_filter, row):
                    filtered_results.append(row)
            client_results = filtered_results

        # 11. Local Sorting (ORDER BY)
        if order_spec:
            for col, is_desc in reversed(order_spec):
                client_results.sort(key=lambda r: r.get(col, 0), reverse=is_desc)

        return client_results

    def _eval_local_condition(self, condition_node, row: Dict[str, Any]) -> bool:
        if isinstance(condition_node, exp.GT):
            left_val = self._extract_term_val(condition_node.left, row)
            right_val = self._extract_term_val(condition_node.right, row)
            return left_val > right_val
        elif isinstance(condition_node, exp.GTE):
            left_val = self._extract_term_val(condition_node.left, row)
            right_val = self._extract_term_val(condition_node.right, row)
            return left_val >= right_val
        elif isinstance(condition_node, exp.LT):
            left_val = self._extract_term_val(condition_node.left, row)
            right_val = self._extract_term_val(condition_node.right, row)
            return left_val < right_val
        elif isinstance(condition_node, exp.LTE):
            left_val = self._extract_term_val(condition_node.left, row)
            right_val = self._extract_term_val(condition_node.right, row)
            return left_val <= right_val
        return True

    def _extract_term_val(self, term_node, row: Dict[str, Any]):
        if isinstance(term_node, exp.Literal):
            val_str = term_node.this
            try:
                return float(val_str) if '.' in val_str else int(val_str)
            except ValueError:
                return val_str
        elif isinstance(term_node, exp.Column):
            return row.get(term_node.name)
        elif isinstance(term_node, exp.Sum):
            for k, v in row.items():
                if "sum" in k.lower() or "val" in k.lower() or "rev" in k.lower() or "total" in k.lower():
                    return v
            for v in row.values():
                if isinstance(v, (int, float)):
                    return v
        return 0
