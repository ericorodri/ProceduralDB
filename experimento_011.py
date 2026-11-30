import csv
import os
import sqlite3
import time
import tracemalloc
from proceduraldb import ProceduralDB


def medir_csv(caminho_csv):
    tracemalloc.start()
    t0 = time.perf_counter()
    with open(caminho_csv, encoding="utf-8") as f:
        registros = list(csv.DictReader(f))
    t_carga = (time.perf_counter() - t0) * 1000

    t1 = time.perf_counter()
    q1 = [r["id"] for r in registros if r["cidade"] == "Criciúma"]
    q2 = [r["id"] for r in registros if float(r["temperatura"]) > 30]
    q3 = [r["id"] for r in registros if float(r["temperatura"]) >= 25]
    q4 = [r["id"] for r in registros if r["status"] != "Ativo"]
    q5 = [r["id"] for r in registros if r["turno"] in ("Noite", "Manhã")]
    q6 = [
        r["id"]
        for r in registros
        if r["cidade"] == "Criciúma"
        and r["turno"] == "Noite"
        and float(r["temperatura"]) > 30
    ]
    t_query = (time.perf_counter() - t1) * 1000

    _, pico_ram = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    return {
        "disco": os.path.getsize(caminho_csv),
        "carga_ms": t_carga,
        "query_ms": t_query,
        "ram_kb": pico_ram / 1024,
        "resultados": [q1, q2, q3, q4, q5, q6],
    }


def medir_sqlite(caminho_sqlite):
    tracemalloc.start()
    t0 = time.perf_counter()
    conn = sqlite3.connect(caminho_sqlite)
    cur = conn.cursor()
    t_carga = (time.perf_counter() - t0) * 1000

    t1 = time.perf_counter()
    q1 = [str(r[0]) for r in cur.execute("SELECT id FROM registros WHERE cidade = 'Criciúma'").fetchall()]
    q2 = [str(r[0]) for r in cur.execute("SELECT id FROM registros WHERE temperatura > 30").fetchall()]
    q3 = [str(r[0]) for r in cur.execute("SELECT id FROM registros WHERE temperatura >= 25").fetchall()]
    q4 = [str(r[0]) for r in cur.execute("SELECT id FROM registros WHERE status != 'Ativo'").fetchall()]
    q5 = [str(r[0]) for r in cur.execute("SELECT id FROM registros WHERE turno IN ('Noite', 'Manhã')").fetchall()]
    q6 = [
        str(r[0])
        for r in cur.execute(
            "SELECT id FROM registros WHERE cidade = 'Criciúma' AND turno = 'Noite' AND temperatura > 30"
        ).fetchall()
    ]
    t_query = (time.perf_counter() - t1) * 1000

    conn.close()
    _, pico_ram = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    return {
        "disco": os.path.getsize(caminho_sqlite),
        "carga_ms": t_carga,
        "query_ms": t_query,
        "ram_kb": pico_ram / 1024,
        "resultados": [q1, q2, q3, q4, q5, q6],
    }


def medir_proceduraldb(caminho_pdb):
    tracemalloc.start()
    t0 = time.perf_counter()
    db = ProceduralDB.load(caminho_pdb)
    t_carga = (time.perf_counter() - t0) * 1000

    t1 = time.perf_counter()
    q1 = [r["id"] for r in db.query(cidade="Criciúma")]
    q2 = [r["id"] for r in db.query(temperatura__gt=30)]
    q3 = [r["id"] for r in db.query(temperatura__gte=25)]
    q4 = [r["id"] for r in db.query(status__ne="Ativo")]
    q5 = [r["id"] for r in db.query(turno__in=["Noite", "Manhã"])]
    q6 = [r["id"] for r in db.query(cidade="Criciúma", turno="Noite", temperatura__gt=30)]
    t_query = (time.perf_counter() - t1) * 1000

    _, pico_ram = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    return {
        "disco": os.path.getsize(caminho_pdb),
        "carga_ms": t_carga,
        "query_ms": t_query,
        "ram_kb": pico_ram / 1024,
        "resultados": [q1, q2, q3, q4, q5, q6],
    }


if __name__ == "__main__":
    csv_path = "dados/registros_mistos.csv"
    sqlite_path = "dados/comparacao.sqlite"
    pdb_path = "dados/final.pdb"

    # Garante que o .pdb atualizado da v1.1 existe
    db_temp = ProceduralDB.from_csv(csv_path)
    db_temp.save(pdb_path)

    m_csv = medir_csv(csv_path)
    m_sql = medir_sqlite(sqlite_path)
    m_pdb = medir_proceduraldb(pdb_path)

    # Validação de integridade das 6 consultas
    identicos = (m_csv["resultados"] == m_sql["resultados"] == m_pdb["resultados"])

    print("\n=== PROCEDURALDB v1.2: VALIDAÇÃO & BENCHMARK ===")
    print(f"Todas as 6 consultas 100% idênticas (CSV == SQLite == PDB)?: {'SIM ✅' if identicos else 'NÃO ❌'}")
    print("-" * 68)
    print(f"{'Motor':<16} | {'Disco':>10} | {'Carga':>10} | {'6 Queries':>10} | {'Pico RAM':>10}")
    print("-" * 68)
    print(f"{'CSV (DictReader)':<16} | {m_csv['disco']:>8} B | {m_csv['carga_ms']:>7.2f} ms | {m_csv['query_ms']:>7.2f} ms | {m_csv['ram_kb']:>7.1f} KB")
    print(f"{'SQLite':<16} | {m_sql['disco']:>8} B | {m_sql['carga_ms']:>7.2f} ms | {m_sql['query_ms']:>7.2f} ms | {m_sql['ram_kb']:>7.1f} KB")
    print(f"{'ProceduralDB':<16} | {m_pdb['disco']:>8} B | {m_pdb['carga_ms']:>7.2f} ms | {m_pdb['query_ms']:>7.2f} ms | {m_pdb['ram_kb']:>7.1f} KB")
