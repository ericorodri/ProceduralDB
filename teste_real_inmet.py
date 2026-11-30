import os
from proceduraldb_v1_5 import ProceduralDB

# Limpa as 8 primeiras linhas de cabeçalho institucional do arquivo do INMET
with open("dados/inmet_sc.csv", encoding="latin-1") as f:
    linhas = f.readlines()[8:]

with open("dados/inmet_limpo.csv", "w", encoding="utf-8") as f:
    f.writelines(linhas)

db = ProceduralDB.from_csv("dados/inmet_limpo.csv")
db.save("dados/inmet_sc.pdb")

db.resumo()
orig = os.path.getsize("dados/inmet_limpo.csv") / 1024
comp = os.path.getsize("dados/inmet_sc.pdb") / 1024
print(f"\nCSV INMET: {orig:.1f} KB -> PDB: {comp:.1f} KB (-{(1 - comp/orig)*100:.1f}%)")
