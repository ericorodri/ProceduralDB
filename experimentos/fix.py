p = r"experimentos\proceduraldb_v1_4.py"
t = open(p, encoding="utf-8").read()

idx0 = int(0)
idx1 = int(1)

substituicoes = [
    ("epochs[rep] == epochs:", f"epochs[rep] == epochs[{idx0}]:"),
    ("if np.all(arr_ou_lista == arr_ou_lista):", f"if np.all(arr_ou_lista == arr_ou_lista[{idx0}]):"),
    ('"valor": int(arr_ou_lista)', f'"valor": int(arr_ou_lista[{idx0}])'),
    ("passo = int(diffs)", f"passo = int(diffs[{idx0}])"),
    ('"inicio": int(arr_ou_lista)', f'"inicio": int(arr_ou_lista[{idx0}])'),
    ("base = int(arr_ou_lista)", f"base = int(arr_ou_lista[{idx0}])"),
    ('"valor": unicos,', f'"valor": unicos[{idx0}],'),
    ('if b == "reg":', f'if b[{idx0}] == "reg":'),
    ("fb = b\n", f"fb = b[{idx1}]\n"),
    ('raw = self.colunas_dados[col].tobytes()', f'raw = self.colunas_dados[col][{idx1}].tobytes()'),
    ('hlen = struct.unpack("<I", f.read(4))', f'hlen = struct.unpack("<I", f.read(4))[{idx0}]'),
    ('a = r["base"]', f'a[{idx0}] = r["base"]'),
    ("return self.colunas_dados[col] if self.schema", f"return self.colunas_dados[col][{idx0}] if self.schema"),
    ("len(partes) == 2 and partes in", f"len(partes) == 2 and partes[{idx1}] in"),
]

for antigo, novo in substituicoes:
    t = t.replace(antigo, novo)

open(p, "w", encoding="utf-8").write(t)
print("TUDO CORRIGIDO COM SUCESSO!")
