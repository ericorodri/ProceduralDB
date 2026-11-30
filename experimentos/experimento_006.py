import csv
import os
import random
import sys
import time
from datetime import datetime, timedelta

sys.path.append(".")
from proceduraldb_v1_3 import ProceduralDB


def gerar_telemetria_industrial(caminho_csv, total_registros=200_000):
    print(f"1. Gerando {total_registros:,} leituras de telemetria industrial (10 motores)...")
    t0 = time.perf_counter()
    random.seed(101)
    os.makedirs(os.path.dirname(caminho_csv), exist_ok=True)

    motores = [f"MOT-{i:02d}" for i in range(1, 11)]
    linhas = ["Linha_Prensas", "Linha_Usinagem", "Linha_Pintura"]
    data_inicio = datetime(2026, 11, 29, 6, 0, 0)

    cabecalho = [
        "timestamp",
        "motor_id",
        "linha_producao",
        "estado",
        "rpm",
        "corrente_amp",
        "vibracao_mms",
        "temp_mancal_c",
    ]

    with open(caminho_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(cabecalho)

        for i in range(total_registros):
            ciclo_atual = i // len(motores)
            idx_motor = i % len(motores)
            motor = motores[idx_motor]
            linha = linhas[idx_motor % len(linhas)]
            ts = (data_inicio + timedelta(seconds=ciclo_atual)).strftime("%Y-%m-%d %H:%M:%S")

            if linha == "Linha_Pintura" and 8000 <= ciclo_atual <= 8300:
                writer.writerow([ts, motor, linha, "PARADA_PROGRAMADA", 0, 0.0, 0.1, 34.5])
                continue

            rpm = 1750 + random.randint(-8, 8)
            corrente = round(18.5 + (idx_motor * 0.2) + random.uniform(-0.6, 0.6), 2)
            vibracao = round(1.8 + random.uniform(-0.25, 0.35), 2)
            temp_mancal = round(58.0 + (idx_motor * 0.5) + random.uniform(-1.0, 1.5), 1)
            estado = "OPERANDO"

            if motor == "MOT-07" and 14000 <= ciclo_atual <= 16800:
                progresso = min(1.0, (ciclo_atual - 14000) / 2500.0)
                vibracao = round(1.8 + (progresso * 6.4) + random.uniform(-0.15, 0.25), 2)
                temp_mancal = round(61.0 + (progresso * 31.0) + random.uniform(-0.5, 0.8), 1)
                corrente = round(19.7 + (progresso * 7.8) + random.uniform(-0.3, 0.4), 2)
                rpm = int(1750 - (progresso * 95) + random.randint(-5, 5))

                if ciclo_atual >= 16500:
                    estado = "FALHA"
                    rpm = 0
                    corrente = 0.0
                    vibracao = 0.0
                elif vibracao > 4.5 or temp_mancal > 75.0:
                    estado = "ALERTA_PRE_FALHA"

            writer.writerow([ts, motor, linha, estado, rpm, corrente, vibracao, temp_mancal])

    dt = time.perf_counter() - t0
    mb = os.path.getsize(caminho_csv) / (1024 * 1024)
    print(f"   Dataset gerado em {dt:.2f}s | Tamanho CSV: {mb:.2f} MB\n")


def executar_simulacao_industrial():
    csv_path = "dados/telemetria_motores.csv"
    pdb_path = "dados/telemetria_motores.pdb"

    if not os.path.exists(csv_path):
        gerar_telemetria_industrial(csv_path, total_registros=200_000)

    print("2. Compactando telemetria no ProceduralDB...")
    t0 = time.perf_counter()
    db = ProceduralDB.from_csv(csv_path)
    db.save(pdb_path)
    t_ingest = time.perf_counter() - t0

    csv_mb = os.path.getsize(csv_path) / (1024 * 1024)
    pdb_mb = os.path.getsize(pdb_path) / (1024 * 1024)
    economia = (1 - (pdb_mb / csv_mb)) * 100

    print("\n=== DIAGNÓSTICO DE ARMAZENAMENTO INDUSTRIAL ===")
    db.resumo()
    print(f"\nCSV SCADA bruto    : {csv_mb:.2f} MB")
    print(f"Arquivo .pdb       : {pdb_mb:.2f} MB (Economia de {economia:.1f}% em disco)")
    print(f"Tempo de ingestão  : {t_ingest:.2f} s")

    db_prod = ProceduralDB.load(pdb_path)

    print("\n3. Executando Análises de Manutenção Preditiva...")

    t_q1 = time.perf_counter()
    anomalias = db_prod.query(
        campos=["timestamp", "motor_id", "linha_producao", "vibracao_mms", "temp_mancal_c", "corrente_amp"],
        vibracao_mms__gt=4.5,
        temp_mancal_c__gt=75.0,
        estado__ne="FALHA",
    )
    ms_q1 = (time.perf_counter() - t_q1) * 1000

    falhas = db_prod.query(
        campos=["timestamp", "motor_id", "temp_mancal_c"],
        estado="FALHA",
    )

    print(f"\n[Análise 1 - Pré-Falha] {len(anomalias):,} leituras críticas detectadas em {ms_q1:.2f} ms")
    if anomalias:
        primeiro_alerta = next(iter(anomalias))
        ultima_anomalia = anomalias[-1]
        print(f"  -> Motor afetado         : {primeiro_alerta['motor_id']} ({primeiro_alerta['linha_producao']})")
        print(f"  -> 1º sinal de anomalia  : {primeiro_alerta['timestamp']} | Vib: {primeiro_alerta['vibracao_mms']} mm/s | Temp: {primeiro_alerta['temp_mancal_c']} °C")
        print(f"  -> Pico antes da quebra  : {ultima_anomalia['timestamp']} | Vib: {ultima_anomalia['vibracao_mms']} mm/s | Temp: {ultima_anomalia['temp_mancal_c']} °C")

    if falhas:
        primeira_falha = next(iter(falhas))
        print(f"\n[Análise 2 - Quebra Real] Motor {primeira_falha['motor_id']} entrou em FALHA às {primeira_falha['timestamp']} (Temp: {primeira_falha['temp_mancal_c']} °C)")
        print("  -> Conclusão Preditiva: O sistema detectou a falha com ~25 minutos de antecedência!")

    df_mot07 = db_prod.to_dataframe(motor_id="MOT-07")
    print(f"\n[Integração Power BI] DataFrame do MOT-07 gerado com {len(df_mot07):,} linhas pronto para gráfico de tendência.")


if __name__ == "__main__":
    executar_simulacao_industrial()
