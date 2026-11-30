import csv
import json
import os

with open("dados/registros.csv", encoding="utf-8") as arquivo:
    registros = list(csv.DictReader(arquivo))

# 1. Separar colunas constantes (modelo compartilhado)
modelo = {}
for coluna in registros[0]:
    valores = set(registro[coluna] for registro in registros)
    if len(valores) == 1 and coluna != "id":
        modelo[coluna] = list(valores)[0]

# 2. Analisar se o ID segue uma regra procedural (sequência numérica)
ids_numericos = [int(r["id"]) for r in registros]
eh_sequencia = all(
    ids_numericos[i] - ids_numericos[i - 1] == 1
    for i in range(1, len(ids_numericos))
)

if eh_sequencia:
    regra_id = {
        "tipo": "sequencia",
        "inicio": ids_numericos[0],
        "fim": ids_numericos[-1],
        "passo": 1
    }
else:
    regra_id = {"tipo": "lista", "valores": [r["id"] for r in registros]}

dados_procedurais = {
    "modelo": modelo,
    "id": regra_id
}

with open("dados/procedural_v2.db", "w", encoding="utf-8") as arquivo:
    json.dump(dados_procedurais, arquivo, ensure_ascii=False)

# 3. Reconstruir e validar integridade imediatamente
reconstruidos = []
if dados_procedurais["id"]["tipo"] == "sequencia":
    ini = dados_procedurais["id"]["inicio"]
    fim = dados_procedurais["id"]["fim"]
    passo = dados_procedurais["id"]["passo"]
    for i in range(ini, fim + 1, passo):
        reg = {"id": str(i)}
        reg.update(modelo)
        reconstruidos.append(reg)

original = os.path.getsize("dados/registros.csv")
v1 = os.path.getsize("dados/procedural.db")
v2 = os.path.getsize("dados/procedural_v2.db")

print("\n=== PROCEDURALDB: EXPERIMENTO 005 ===")
print(f"CSV Original:       {original} bytes")
print(f"Procedural v1 (003): {v1} bytes")
print(f"Procedural v2 (005): {v2} bytes")
print(f"Economia total:      {round((1 - v2 / original) * 100, 2)} %")
print(f"Integridade 100%?:   {'SIM ✅' if registros == reconstruidos else 'NÃO ❌'}")
