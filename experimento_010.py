
from proceduraldb import ProceduralDB

db = ProceduralDB.load("dados/final.pdb")

print("\n=== PROCEDURALDB ENGINE v1.1 ===")

print("Criciúma:", len(db.query(cidade="Criciúma")))

print(
    "Temperatura acima de 30:",
    len(db.query(temperatura__gt=30))
)

print(
    "Temperatura a partir de 25:",
    len(db.query(temperatura__gte=25))
)

print(
    "Status diferente de Ativo:",
    len(db.query(status__ne="Ativo"))
)

print(
    "Turnos Noite ou Manhã:",
    len(db.query(turno__in=["Noite", "Manhã"]))
)

print(
    "Criciúma + Noite + temperatura acima de 30:",
    len(db.query(
        cidade="Criciúma",
        turno="Noite",
        temperatura__gt=30
    ))
)
