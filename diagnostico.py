import os
from proceduraldb_v1_3 import ProceduralDB

arquivo_csv = "dados/amostra_cliente.csv"
arquivo_pdb = "dados/amostra_cliente.pdb"

db = ProceduralDB.from_csv(arquivo_csv)
db.save(arquivo_pdb)

db.resumo()
csv_mb = os.path.getsize(arquivo_csv) / (1024 * 1024)
pdb_mb = os.path.getsize(arquivo_pdb) / (1024 * 1024)
print(f"\nOriginal: {csv_mb:.2f} MB -> PDB: {pdb_mb:.2f} MB (-{(1 - pdb_mb/csv_mb)*100:.1f}%)")
