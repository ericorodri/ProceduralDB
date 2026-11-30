
import csv
import json
import os

with open("dados/registros.csv", encoding="utf-8") as arquivo:
    registros = list(csv.DictReader(arquivo))

# Criar dicionário compartilhado
modelo = {}

for coluna in registros[0]:
    valores = set(registro[coluna] for registro in registros)

    if len(valores) == 1 and coluna != "id":
        modelo[coluna] = list(valores)[0]

# Armazenar somente os IDs individualmente
dados_compactados = {
    "modelo": modelo,
    "ids": [registro["id"] for registro in registros]
}

with open("dados/procedural.db", "w", encoding="utf-8") as arquivo:
    json.dump(dados_compactados, arquivo, ensure_ascii=False)

original = os.path.getsize("dados/registros.csv")
compactado = os.path.getsize("dados/procedural.db")

print("\n=== PROCEDURALDB: EXPERIMENTO 003 ===")
print("Tamanho original:", original, "bytes")
print("Tamanho compactado:", compactado, "bytes")
print("Economia:", round((1 - compactado / original) * 100, 2), "%")
print("Registros representados:", len(registros))
