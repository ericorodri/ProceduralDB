
import csv
import json
import os

os.makedirs("dados", exist_ok=True)

# Dados de teste
registros = []

for i in range(1000):
    registros.append({
        "id": i,
        "cidade": "Criciúma",
        "status": "Ativo",
        "categoria": "Operacional",
        "responsavel": "Sistema Central"
    })

# Criar CSV
with open("dados/registros.csv", "w", newline="", encoding="utf-8") as arquivo:
    escritor = csv.DictWriter(arquivo, fieldnames=registros[0].keys())
    escritor.writeheader()
    escritor.writerows(registros)

# Criar JSON
with open("dados/registros.json", "w", encoding="utf-8") as arquivo:
    json.dump(registros, arquivo, ensure_ascii=False)

# Criar LOG
with open("dados/registros.log", "w", encoding="utf-8") as arquivo:
    for registro in registros:
        arquivo.write(
            f"ID={registro['id']} | "
            f"Cidade={registro['cidade']} | "
            f"Status={registro['status']} | "
            f"Categoria={registro['categoria']} | "
            f"Responsavel={registro['responsavel']}\n"
        )

# Medir tamanho dos arquivos
print("\n=== PROCEDURALDB: EXPERIMENTO 001 ===")

for nome in os.listdir("dados"):
    caminho = os.path.join("dados", nome)
    tamanho = os.path.getsize(caminho)

    print(f"{nome}: {tamanho:,} bytes")

print("\n1.000 registros gerados em cada formato.")
