import csv
import json
import sqlite3
import time
import zlib

# Consulta alvo: cidade == "Criciúma" AND turno == "Noite" AND float(temperatura) > 30.0

# 1. Consulta no CSV tradicional (lendo linha a linha)
inicio = time.perf_counter()
res_csv = []
with open("dados/registros_mistos.csv", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        if r["cidade"] == "Criciúma" and r["turno"] == "Noite" and float(r["temperatura"]) > 30.0:
            res_csv.append(int(r["id"]))
tempo_csv = (time.perf_counter() - inicio) * 1000

# 2. Consulta no SQLite
inicio = time.perf_counter()
conn = sqlite3.connect("dados/comparacao.sqlite")
cur = conn.cursor()
cur.execute("SELECT id FROM registros WHERE cidade = 'Criciúma' AND turno = 'Noite' AND temperatura > 30.0")
res_sqlite = [row[0] for row in cur.fetchall()]
conn.close()
tempo_sqlite = (time.perf_counter() - inicio) * 1000

# 3. Consulta Procedural Direta no .pdb (sem reconstruir os 5.000 registros!)
inicio = time.perf_counter()
with open("dados/procedural_v4.pdb", "rb") as f:
    schema = json.loads(zlib.decompress(f.read()).decode("utf-8"))

total = schema["total_registros"]
cols = schema["colunas"]

# Resolve filtros no espaço comprimido (índices e regras matemáticas)
idx_criciúma = cols["cidade"]["mapa"].index("Criciúma")
indices_cidade = cols["cidade"]["indices"]

padrao_turno = cols["turno"]["padrao"]
tam_ciclo = len(padrao_turno)
resto_noite = padrao_turno.index("Noite")  # Só checa posições onde i % 3 == resto_noite!

mapa_temp = [float(t) for t in cols["temperatura"]["mapa"]]
indices_temp = cols["temperatura"]["indices"]
ids_validos_temp = {idx for idx, val in enumerate(mapa_temp) if val > 30.0}

# Varredura ultra-rápida pulando direto pelo ciclo do turno (1/3 das linhas!)
res_pdb = []
regra_id = cols["id"]
for i in range(resto_noite, total, tam_ciclo):
    if indices_cidade[i] == idx_criciúma and indices_temp[i] in ids_validos_temp:
        id_real = regra_id["inicio"] + i * regra_id["passo"]
        res_pdb.append(id_real)

tempo_pdb = (time.perf_counter() - inicio) * 1000

print("\n=== PROCEDURALDB: EXPERIMENTO 009 (QUERY ENGINE) ===")
print(f"Registros encontrados: {len(res_pdb)}")
print(f"Resultados 100% idênticos?: {'SIM ✅' if res_csv == res_sqlite == res_pdb else 'NÃO ❌'}")
print("-" * 48)
print(f"CSV (leitura + parse):     {tempo_csv:>8.3f} ms")
print(f"SQLite (engine SQL):       {tempo_sqlite:>8.3f} ms")
print(f"ProceduralDB (.pdb):       {tempo_pdb:>8.3f} ms")
