
import csv
import json
from collections import Counter

# Ler CSV
with open("dados/registros.csv", encoding="utf-8") as arquivo:
    dados = list(csv.DictReader(arquivo))

print("\n=== PROCEDURALDB: EXPERIMENTO 002 ===")

for coluna in dados[0]:
    valores = [registro[coluna] for registro in dados]
    frequencias = Counter(valores)

    print(f"\nColuna: {coluna}")
    print(f"Valores únicos: {len(frequencias)}")

    for valor, quantidade in frequencias.most_common(3):
        print(f"{valor}: {quantidade} vezes")
