import os
import sys
import time
import tracemalloc

sys.path.append(".")
from proceduraldb_v1_4 import ProceduralDBv14


def executar_experimento_005():
    csv_path = "dados/iot_500k.csv"
    pdb_v14_path = "dados/iot_500k_v14.pdb"

    if not os.path.exists(csv_path):
        print(f"Erro: Arquivo '{csv_path}' não encontrado. Rode o experimento_004.py primeiro.")
        return

    print("1. Executando ingestão e compressão binária (ProceduralDB v1.4)...")
    tracemalloc.start()
    t0 = time.perf_counter()
    db = ProceduralDBv14.from_csv(csv_path)
    t_ingestao = time.perf_counter() - t0

    t1 = time.perf_counter()
    db.save(pdb_v14_path)
    t_save = time.perf_counter() - t1
    _, pico_ram_ingestao = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    print("\n=== DIAGNÓSTICO DE REPRESENTAÇÃO (v1.4) ===")
    db.resumo()

    csv_bytes = os.path.getsize(csv_path)
    pdb_v13_bytes = os.path.getsize("dados/iot_500k.pdb") if os.path.exists("dados/iot_500k.pdb") else 0
    pdb_v14_bytes = os.path.getsize(pdb_v14_path)

    print("\n=== ARMAZENAMENTO: CSV vs v1.3 vs v1.4 ===")
    print(f"CSV original       : {csv_bytes / (1024*1024):>8.2f} MB ({csv_bytes:,} B)")
    if pdb_v13_bytes:
        print(f"ProceduralDB v1.3  : {pdb_v13_bytes / (1024*1024):>8.2f} MB ({pdb_v13_bytes:,} B)")
    print(f"ProceduralDB v1.4  : {pdb_v14_bytes / (1024*1024):>8.2f} MB ({pdb_v14_bytes:,} B)")
    print(f"Tempo ingestão CSV : {t_ingestao:>8.2f} s")
    print(f"Tempo gravação PDB : {t_save:>8.2f} s")
    print(f"Pico RAM ingestão  : {pico_ram_ingestao / (1024*1024):>8.2f} MB")

    print("\n2. Testando carga binária e consultas vetorizadas em 500.000 registros...")
    tracemalloc.start()
    t2 = time.perf_counter()
    db_load = ProceduralDBv14.load(pdb_v14_path)
    t_load = (time.perf_counter() - t2) * 1000

    q_start = time.perf_counter()
    r1 = db_load.query(campos=["id_sensor", "temperatura"], id_sensor="SENS-005", status="CRITICO")
    t_q1 = (time.perf_counter() - q_start) * 1000

    q_start = time.perf_counter()
    r2 = db_load.query(campos=["id_sensor", "localizacao", "temperatura"], temperatura__gt=32.5)
    t_q2 = (time.perf_counter() - q_start) * 1000

    q_start = time.perf_counter()
    r3 = db_load.query(
        campos=["timestamp", "temperatura"],
        localizacao="Florianópolis - Centro",
        umidade__gte=75.0,
        pressao__lt=1008.0,
    )
    t_q3 = (time.perf_counter() - q_start) * 1000

    q_start = time.perf_counter()
    df_pbi = db_load.to_dataframe(
        campos=["id_sensor", "timestamp", "localizacao", "temperatura", "status"],
        status="CRITICO",
    )
    t_df = (time.perf_counter() - q_start) * 1000

    _, pico_ram_query = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    print("\n=== BENCHMARK DE CONSULTA EM 500K REGISTROS (v1.4) ===")
    print(f"Tempo de carga (.pdb)              : {t_load:>8.2f} ms  (antes v1.3: 3014.51 ms)")
    print(f"Q1 (Ciclo + Dicionário)            : {t_q1:>8.2f} ms  (antes v1.3:  868.05 ms) -> {len(r1):,} registros")
    print(f"Q2 (Filtro contínuo temp > 32.5)   : {t_q2:>8.2f} ms  (antes v1.3: 1044.45 ms) -> {len(r2):,} registros")
    print(f"Q3 (Filtro composto 3 colunas)     : {t_q3:>8.2f} ms  (antes v1.3:  874.29 ms) -> {len(r3):,} registros")
    print(f"Q4 (Exportação Power BI DataFrame) : {t_df:>8.2f} ms  (antes v1.3: 3121.72 ms) -> {len(df_pbi):,} linhas")
    print(f"Pico RAM na carga + consultas      : {pico_ram_query / (1024*1024):>8.2f} MB  (antes v1.3:   108.79 MB)")


if __name__ == "__main__":
    executar_experimento_005()
