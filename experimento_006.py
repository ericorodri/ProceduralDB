import csv
import random

random.seed(42)  # Garante reprodutibilidade nos testes

cidades = ["Criciúma", "Tubarão", "Araranguá", "Içara"]
status_opcoes = ["Ativo", "Ativo", "Ativo", "Pendente", "Concluído"]  # "Ativo" aparece 60% das vezes
turnos = ["Manhã", "Tarde", "Noite"]

total_registros = 5000

with open("dados/registros_mistos.csv", "w", newline="", encoding="utf-8") as arquivo:
    campos = ["id", "sistema", "turno", "cidade", "status", "temperatura"]
    writer = csv.DictWriter(arquivo, fieldnames=campos)
    writer.writeheader()

    for i in range(total_registros):
        writer.writerow({
            "id": i,
            "sistema": "SC-Monitor-v1",
            "turno": turnos[i % 3],  # Ciclo exato: 0=Manhã, 1=Tarde, 2=Noite...
            "cidade": random.choice(cidades),
            "status": random.choice(status_opcoes),
            "temperatura": round(random.uniform(14.0, 34.0), 1)
        })

import os
tamanho = os.path.getsize("dados/registros_mistos.csv")
print("\n=== PROCEDURALDB: EXPERIMENTO 006 ===")
print(f"Base realista gerada: {total_registros} registros")
print(f"Tamanho de dados/registros_mistos.csv: {tamanho} bytes")
