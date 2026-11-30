from proceduraldb_v1_5 import ProceduralDB

csv_br = """id;cidade;temperatura;umidade;status
1;Criciúma;24,5;78,2;OK
2;Florianópolis;28,9;81,0;ALERTA
3;Joinville;;75,4;OK
4;Criciúma;31,2;69,8;CRITICO
"""

with open("dados/teste_br.csv", "w", encoding="utf-8") as f:
    f.write(csv_br)

db = ProceduralDB.from_csv("dados/teste_br.csv")
db.save("dados/teste_br.pdb")

db_load = ProceduralDB.load("dados/teste_br.pdb")
db_load.resumo()
print("\nFiltro temperatura > 25,0:", db_load.query(temperatura__gt="25,0"))
