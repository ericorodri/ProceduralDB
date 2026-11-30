import csv
import gzip
import json
import lzma
import os
import sqlite3
import zlib

# 1. Ler CSV original
with open("dados/registros_mistos.csv", "rb") as f:
    csv_bytes = f.read()

# 2. Gerar SQLite equivalente para comparação justa
sqlite_path = "dados/comparacao.sqlite"
if os.path.exists(sqlite_path):
    os.remove(sqlite_path)

conn = sqlite3.connect(sqlite_path)
cur = conn.cursor()
cur.execute("""
    CREATE TABLE registros (
        id INTEGER PRIMARY KEY,
        sistema TEXT,
        turno TEXT,
        cidade TEXT,
        status TEXT,
        temperatura REAL
    )
""")

with open("dados/registros_mistos.csv", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    linhas = [(int(r["id"]), r["sistema"], r["turno"], r["cidade"], r["status"], float(r["temperatura"])) for r in reader]

cur.executemany("INSERT INTO registros VALUES (?, ?, ?, ?, ?, ?)", linhas)
conn.commit()
conn.close()

# 3. Gerar GZIP e LZMA sobre o CSV original
with gzip.open("dados/registros_mistos.csv.gz", "wb", compresslevel=9) as f:
    f.write(csv_bytes)

with lzma.open("dados/registros_mistos.csv.xz", "wb") as f:
    f.write(csv_bytes)

# 4. Gerar ProceduralDB v4 (Schema Procedural + Camada Binária)
with open("dados/procedural_v3.db", "rb") as f:
    v3_bytes = f.read()

v4_binario = zlib.compress(v3_bytes, level=9)
with open("dados/procedural_v4.pdb", "wb") as f:
    f.write(v4_binario)

# 5. Coletar métricas
tamanhos = {
    "CSV Original": os.path.getsize("dados/registros_mistos.csv"),
    "SQLite (.sqlite)": os.path.getsize(sqlite_path),
    "Procedural v3 (JSON)": len(v3_bytes),
    "CSV + GZIP (.gz)": os.path.getsize("dados/registros_mistos.csv.gz"),
    "CSV + LZMA (.xz)": os.path.getsize("dados/registros_mistos.csv.xz"),
    "Procedural v4 (.pdb)": len(v4_binario),
}

base = tamanhos["CSV Original"]

print("\n=== PROCEDURALDB: EXPERIMENTO 008 (BENCHMARK) ===")
print(f"{'Formato':<22} | {'Tamanho':>10} | {'Economia':>10}")
print("-" * 48)
for nome, tam in tamanhos.items():
    eco = (1 - tam / base) * 100
    print(f"{nome:<22} | {tam:>8} B | {eco:>8.2f} %")
