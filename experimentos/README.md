# ProceduralDB — Motor de Armazenamento Procedural e Analítico

O **ProceduralDB** é um motor experimental de armazenamento colunar e consulta analítica em Python inspirado em arquiteturas como *Succinct* e *Apache Parquet*. Em vez de gravar dados brutos repetitivos linha a linha, o motor detecta regras estruturais (**constantes, sequências aritméticas, ciclos periódicos, blocos temporais, deltas escalonados e dicionários**) para compactar séries temporais e executar consultas diretamente sobre a representação comprimida.

## Resultados de Benchmark

### 1. Estresse em Séries Temporais IoT (500.000 registros / 8 colunas)

| Motor / Formato | Tamanho em Disco | Tempo de Carga | Consulta Simples | Pico de RAM |
| :--- | :---: | :---: | :---: | :---: |
| CSV Bruto | 37.81 MB | — | — | — |
| ProceduralDB v1.3 (JSON + Zlib) | 2.80 MB (-92.6%) | 3,014.51 ms | 868.05 ms | 108.79 MB |
| **ProceduralDB v1.4 (Binário + Delta)** | **2.38 MB (-93.7%)** | **44.54 ms** | **11.62 ms** | **48.09 MB** |

### 2. Caso de Uso Real: Manutenção Preditiva Industrial (200.000 leituras SCADA)
Simulação de telemetria de 10 motores elétricos (`vibracao_mms`, `temp_mancal_c`, `corrente_amp`, `rpm`):
- **Compressão:** Redução de **13.76 MB (CSV)** para **0.83 MB (`.pdb`)** — **94.0% de economia em disco**.
- **Detecção de Anomalia:** **1.379 leituras críticas** filtradas em **18.12 ms**.
- **Resultado Preditivo:** Identificação de desgaste de rolamento no `MOT-07` com **~24 minutos de antecedência** antes da quebra (`FALHA`).

## Como Executar

```bash
pip install -r requirements.txt
python experimentos/experimento_006.py
```
