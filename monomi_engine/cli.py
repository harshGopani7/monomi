import sys
import cmd
from monomi_engine.crypto.paillier import generate_paillier_keypair
from monomi_engine.crypto.deterministic import DeterministicCipher
from monomi_engine.crypto.ope import LinearOPE
from monomi_engine.server.db_server import MonomiDatabaseServer
from monomi_engine.server.schema_migration import populate_synthetic_data
from monomi_engine.client.planner import MonomiClientPlanner

class MonomiCLI(cmd.Cmd):
    intro = """
=============================================================
   MONOMI Encrypted SQL Shell
   Query your encrypted database in standard SQL.
   
   Examples to try:
     - SELECT o_orderstatus, SUM(o_totalprice) FROM orders GROUP BY o_orderstatus;
     - SELECT l_partkey, SUM(l_extendedprice * (1 - l_discount)) FROM lineitem WHERE l_quantity < 20 GROUP BY l_partkey;
     - exit / quit to leave.
=============================================================
"""
    prompt = "monomi-sql> "

    def __init__(self, planner: MonomiClientPlanner):
        super().__init__()
        self.planner = planner

    def default(self, line):
        query = line.strip()
        if not query:
            return
        if query.lower() in ("exit", "quit", "exit;", "quit;"):
            return True
        try:
            results = self.planner.plan_and_execute(query)
            if not results:
                print("Empty set (0 rows returned)")
                return
            headers = list(results[0].keys())
            col_widths = {h: max(len(h), max(len(str(r[h])) for r in results)) for h in headers}
            header_str = " | ".join(h.ljust(col_widths[h]) for h in headers)
            separator = "-+-".join("-" * col_widths[h] for h in headers)
            print(header_str)
            print(separator)
            for r in results:
                print(" | ".join(str(r[h]).ljust(col_widths[h]) for h in headers))
            print(f"({len(results)} rows returned)\n")
        except Exception as e:
            print(f"Error executing query: {e}\n")

    def do_exit(self, arg):
        return True

    def do_quit(self, arg):
        return True

def main():
    print("Initializing cryptographic engine and loading encrypted database...")
    pub, priv = generate_paillier_keypair(bits=512)
    det = DeterministicCipher(b"CLI_SESSION_KEY_0123456789ABCDEF")
    ope = LinearOPE()
    server = MonomiDatabaseServer(db_path=":memory:", pub_key=pub)
    populate_synthetic_data(server, pub, det, ope)
    planner = MonomiClientPlanner(pub, priv, det, server, ope)
    MonomiCLI(planner).cmdloop()

if __name__ == '__main__':
    main()

