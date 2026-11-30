import csv
import json
import os

with open("dados/registros_mistos.csv", encoding="utf-8") as arquivo:
    registros = list(csv.DictReader(arquivo))

total = len(registros)
colunas = list(registros[0].keys())
schema_procedural = {"total_registros": total, "colunas": {}}

def detectar_ciclo(valores):
    # Testa ciclos de tamanho 2 até 20
    for tamanho in range(2, min(21, len(valores) // 2)):
        padrao = valores[:tamanho]
        if all(valores[i] == padrao[i % tamanho] for i in range(len(valores))):
            return padrao
    return None

for col in colunas:
    valores = [r[col] for r in registros]
    unicos = list(dict.fromkeys(valores))  # Preserva ordem de aparição

    # Estratégia 1: Constante
    if len(unicos) == 1:
        schema_procedural["colunas"][col] = {
            "tipo": "constante",
            "valor": unicos[0]
        }
        continue

    # Estratégia 2: Sequência numérica
    try:
        nums = [int(v) for v in valores]
        passo = nums[1] - nums[0]
        if all(nums[i] - nums[i - 1] == passo for i in range(1, total)):
            schema_procedural["colunas"][col] = {
                "tipo": "sequencia",
                "inicio": nums[0],
                "passo": passo
            }
            continue
    except ValueError:
        pass

    # Estratégia 3: Ciclo determinístico
    ciclo = detectar_ciclo(valores)
    if ciclo:
        schema_procedural["colunas"][col] = {
            "tipo": "ciclo",
            "padrao": ciclo
        }
        continue

    # Estratégia 4: Dicionário (quando únicos < 20% do total)
    if len(unicos) < total * 0.2:
        mapa = {val: idx for idx, val in enumerate(unicos)}
        indices = [mapa[v] for v in valores]
        schema_procedural["colunas"][col] = {
            "tipo": "dicionario",
            "mapa": unicos,
            "indices": indices
        }
        continue

    # Estratégia 5: Bruto (alta entropia)
    schema_procedural["colunas"][col] = {
        "tipo": "bruto",
        "valores": valores
    }

with open("dados/procedural_v3.db", "w", encoding="utf-8") as arquivo:
    json.dump(schema_procedural, arquivo, ensure_ascii=False, separators=(",", ":"))

# --- RECONSTRUÇÃO E VALIDAÇÃO ---
reconstruidos = [{} for _ in range(total)]

for col, regra in schema_procedural["colunas"].items():
    tipo = regra["tipo"]
    if tipo == "constante":
        for i in range(total):
            reconstruidos[i][col] = regra["valor"]
    elif tipo == "sequencia":
        for i in range(total):
            reconstruidos[i][col] = str(regra["inicio"] + i * regra["passo"])
    elif tipo == "ciclo":
        padrao = regra["padrao"]
        tam = len(padrao)
        for i in range(total):
            reconstruidos[i][col] = padrao[i % tam]
    elif tipo == "dicionario":
        mapa = regra["mapa"]
        for i, idx in enumerate(regra["indices"]):
            reconstruidos[i][col] = mapa[idx]
    elif tipo == "bruto":
        for i, val in enumerate(regra["valores"]):
            reconstruidos[i][col] = val

original = os.path.getsize("dados/registros_mistos.csv")
v3 = os.path.getsize("dados/procedural_v3.db")

print("\n=== PROCEDURALDB: EXPERIMENTO 007 ===")
print("Estratégias detectadas por coluna:")
for col, regra in schema_procedural["colunas"].items():
    print(f"  - {col:12} -> {regra['tipo']}")

print(f"\nCSV Original:        {original} bytes")
print(f"Procedural v3 (007): {v3} bytes")
print(f"Economia:            {round((1 - v3 / original) * 100, 2)} %")
print(f"Integridade 100%?:    {'SIM ✅' if registros == reconstruidos else 'NÃO ❌'}")
