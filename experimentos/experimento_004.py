import csv
import os
import random
import time
import tracemalloc
from datetime import datetime, timedelta
import sys; sys.path.append("."); from proceduraldb_v1_3 import ProceduralDB


def gerar_dataset_iot(caminho_csv, total_linhas=500_000):
    print(f"1. Gerando {total_linhas:,} registros de sensores IoT em '{caminho_csv}'...")
    t0 = time.perf_counter()

    random.seed(42)
    os.makedirs(os.path.dirname(caminho_csv), exist_ok=True)

    sensores = [f"SENS-{i:03d}" for i in range(1, 21)]  # 20 sensores cíclicos
    localizacoes = [
        "Florianópolis - Centro",
        "Joinville - Norte",
        "Blumenau - Vale",
        "Criciúma - Sul",
        "Chapecó - Oeste",
    ]
    tipos_sensor = ["DHT22", "BME280", "SHT31", "PT100"]
    status_opcoes = ["OK", "OK", "OK", "OK", "ALERTA", "MANUTENCAO"]

    data_base = datetime(2026, 11, 1, 0, 0, 0)
    cabecalho = [
        "id_sensor",
        "timestamp",
        "localizacao",
        "temperatura",
        "umidade",
        "pressao",
        "status",
        "tipo_sensor",
    ]

    with open(caminho_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(cabecalho)

        for i in range(total_linhas):
            idx_sensor = i % len(sensores)
            id_sensor = sensores[idx_sensor]
            # Avança 1 segundo a cada ciclo completo de 20 sensores
            ts = (data_base + timedelta(seconds=i // len(sensores))).strftime("%Y-%m-%d %H:%M:%S")
            loc = localizacoes[idx_sensor % len(localizacoes)]
            tipo = tipos_sensor[idx_sensor % len(tipos_sensor)]

            # Leituras contínuas realistas (2 casas decimais)
            temp = round(22.0 + (idx_sensor * 0.4) + random.uniform(-2.5, 4.5), 2)
            umid = round(60.0 + random.uniform(-15.0, 20.0), 2)
            pressao = round(1013.2 + random.uniform(-8.0, 8.0), 2)
            status = "CRITICO" if temp > 32.0 else random.choice(status_opcoes)

            writer.writerow([id_sensor, ts, loc, temp, umid, pressao, status, tipo])

    tempo_s = time.perf_counter() - t0
    tamanho_mb = os.path.getsize(caminho_csv) / (1024 * 1024)
    print(f"   Concluído em {tempo_s:.2f}s | Tamanho CSV: {tamanho_mb:.2f} MB\n")


def executar_experimento_004():
    csv_path = "dados/iot_500k.csv"
    pdb_path = "dados/iot_500k.pdb"

    if not os.path.exists(csv_path):
        gerar_dataset_iot(csv_path, total_linhas=500_000)
    else:
        tamanho_mb = os.path.getsize(csv_path) / (1024 * 1024)
        print(f"1. Dataset '{csv_path}' já existe ({tamanho_mb:.2f} MB).\n")

    # --- ETAPA 2: Ingestão e Compressão (CSV -> ProceduralDB v1.3) ---
    print("2. Executando ingestão e análise estrutural (ProceduralDB v1.3)...")
    tracemalloc.start()
    t0 = time.perf_counter()
    db = ProceduralDB.from_csv(csv_path)
    t_ingestao = time.perf_counter() - t0

    t1 = time.perf_counter()
    db.save(pdb_path)
    t_save = time.perf_counter() - t1
    _, pico_ram_ingestao = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    print("\n=== DIAGNÓSTICO DE REPRESENTAÇÃO (v1.3 - BASELINE) ===")
    db.resumo()

    csv_bytes = os.path.getsize(csv_path)
    pdb_bytes = os.path.getsize(pdb_path)
    reducao = (1 - (pdb_bytes / csv_bytes)) * 100

    print("\n=== MÉTRICAS DE ARMAZENAMENTO & INGESTÃO ===")
    print(f"CSV original       : {csv_bytes / (1024*1024):>8.2f} MB ({csv_bytes:,} B)")
    print(f"ProceduralDB (.pdb): {pdb_bytes / (1024*1024):>8.2f} MB ({pdb_bytes:,} B)")
    print(f"Redução em disco   : {reducao:>8.2f}%")
    print(f"Tempo ingestão CSV : {t_ingestao:>8.2f} s")
    print(f"Tempo gravação PDB : {t_save:>8.2f} s")
    print(f"Pico RAM ingestão  : {pico_ram_ingestao / (1024*1024):>8.2f} MB")

    # --- ETAPA 3: Carga e Consultas Analíticas ---
    print("\n3. Testando carga do .pdb e consultas em 500.000 registros...")
    tracemalloc.start()
    t2 = time.perf_counter()
    db_load = ProceduralDB.load(pdb_path)
    t_load = (time.perf_counter() - t2) * 1000

    # Consulta 1: Filtro em coluna cíclica + status
    q_start = time.perf_counter()
    r1 = db_load.query(campos=["id_sensor", "temperatura"], id_sensor="SENS-005", status="CRITICO")
    t_q1 = (time.perf_counter() - q_start) * 1000

    # Consulta 2: Filtro numérico contínuo (temperatura > 32.5)
    q_start = time.perf_counter()
    r2 = db_load.query(campos=["id_sensor", "localizacao", "temperatura"], temperatura__gt=32.5)
    t_q2 = (time.perf_counter() - q_start) * 1000

    # Consulta 3: Filtro composto (Localização + Umidade + Pressão)
    q_start = time.perf_counter()
    r3 = db_load.query(
        campos=["timestamp", "temperatura"],
        localizacao="Florianópolis - Centro",
        umidade__gte=75.0,
        pressao__lt=1008.0,
    )
    t_q3 = (time.perf_counter() - q_start) * 1000

    # Consulta 4: Exportação pré-filtrada para Power BI (to_dataframe)
    q_start = time.perf_counter()
    df_pbi = db_load.to_dataframe(
        campos=["id_sensor", "timestamp", "localizacao", "temperatura", "status"],
        status="CRITICO",
    )
    t_df = (time.perf_counter() - q_start) * 1000

    _, pico_ram_query = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    print("\n=== BENCHMARK DE CONSULTA EM 500K REGISTROS (v1.3) ===")
    print(f"Tempo de carga (.pdb)              : {t_load:>8.2f} ms")
    print(f"Q1 (Ciclo + Dicionário)            : {t_q1:>8.2f} ms -> {len(r1):,} registros")
    print(f"Q2 (Filtro contínuo temp > 32.5)   : {t_q2:>8.2f} ms -> {len(r2):,} registros")
    print(f"Q3 (Filtro composto 3 colunas)     : {t_q3:>8.2f} ms -> {len(r3):,} registros")
    print(f"Q4 (Exportação Power BI DataFrame) : {t_df:>8.2f} ms -> {len(df_pbi):,} linhas x {len(df_pbi.columns)} colunas")
    print(f"Pico RAM na carga + consultas      : {pico_ram_query / (1024*1024):>8.2f} MB")


if __name__ == "__main__":
    executar_experimento_004()
