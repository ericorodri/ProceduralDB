import csv
import json
import operator
import zlib


class ProceduralDB:
    def __init__(self, schema=None):
        self.schema = schema or {"total_registros": 0, "colunas": {}}

    @staticmethod
    def _detectar_ciclo(valores):
        limite = min(20, len(valores) // 2 + 1)
        for tamanho in range(2, limite):
            padrao = valores[:tamanho]
            if all(valores[i] == padrao[i % tamanho] for i in range(len(valores))):
                return padrao
        return None

    @staticmethod
    def _inferir_e_converter(valores):
        nao_vazios = [v.strip() for v in valores if v is not None and v.strip() not in ("", "NULL", "null", "NaN", "nan")]
        if not nao_vazios:
            return "str", valores

        # Tenta inteiro
        try:
            ints = [int(v) for v in nao_vazios]
            if all(str(iv) == v for iv, v in zip(ints, nao_vazios)):
                return "int", [int(v.strip()) if v and v.strip() not in ("", "NULL", "null", "NaN", "nan") else None for v in valores]
        except ValueError:
            pass

        # Tenta float (aceita ponto '.' ou vírgula ',' brasileira)
        try:
            conv = []
            for v in valores:
                if v is None or v.strip() in ("", "NULL", "null", "NaN", "nan"):
                    conv.append(None)
                else:
                    conv.append(float(v.strip().replace(",", ".")))
            return "float", conv
        except ValueError:
            return "str", valores

    @staticmethod
    def _converter_valor_filtro(valor, dtype):
        if valor is None:
            return None
        if dtype == "int":
            return int(valor)
        if dtype == "float":
            return float(str(valor).replace(",", "."))
        return str(valor)

    @classmethod
    def from_csv(cls, caminho_csv, encoding="utf-8-sig"):
        with open(caminho_csv, encoding=encoding, newline="") as f:
            amostra = f.read(4096)
            f.seek(0)
            delimitador = ";" if amostra.count(";") > amostra.count(",") else ","
            registros = list(csv.DictReader(f, delimiter=delimitador))

        total = len(registros)
        if total == 0:
            return cls()

        colunas = list(registros[0].keys())
        schema = {"total_registros": total, "colunas": {}}

        for col in colunas:
            valores_brutos = [r[col] for r in registros]
            dtype, valores = cls._inferir_e_converter(valores_brutos)
            unicos = list(dict.fromkeys(valores))

            if len(unicos) == 1:
                schema["colunas"][col] = {"tipo": "constante", "dtype": dtype, "valor": unicos[0]}
                continue

            if dtype == "int" and None not in valores and total >= 2:
                passo = valores[1] - valores[0]
                if all(valores[i] == valores[0] + i * passo for i in range(total)):
                    schema["colunas"][col] = {"tipo": "sequencia", "dtype": "int", "inicio": valores[0], "passo": passo}
                    continue

            ciclo = cls._detectar_ciclo(valores)
            if ciclo:
                schema["colunas"][col] = {"tipo": "ciclo", "dtype": dtype, "padrao": ciclo}
                continue

            if len(unicos) < total * 0.25:
                mapa = {v: idx for idx, v in enumerate(unicos)}
                schema["colunas"][col] = {"tipo": "dicionario", "dtype": dtype, "mapa": unicos, "indices": [mapa[v] for v in valores]}
                continue

            schema["colunas"][col] = {"tipo": "bruto", "dtype": dtype, "valores": valores}

        return cls(schema)

    def save(self, caminho_pdb):
        raw = json.dumps(self.schema, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        with open(caminho_pdb, "wb") as f:
            f.write(zlib.compress(raw, level=9))

    @classmethod
    def load(cls, caminho_pdb):
        with open(caminho_pdb, "rb") as f:
            raw = zlib.decompress(f.read()).decode("utf-8")
        return cls(json.loads(raw))

    def _materializar_coluna(self, col):
        total = self.schema["total_registros"]
        regra = self.schema["colunas"][col]
        tipo = regra["tipo"]
        if tipo == "constante":
            return [regra["valor"]] * total
        if tipo == "sequencia":
            return [regra["inicio"] + i * regra["passo"] for i in range(total)]
        if tipo == "ciclo":
            padrao = regra["padrao"]
            tam = len(padrao)
            return [padrao[i % tam] for i in range(total)]
        if tipo == "dicionario":
            mapa = regra["mapa"]
            return [mapa[idx] for idx in regra["indices"]]
        return regra["valores"]

    def _filtrar_indices(self, filtros):
        total = self.schema["total_registros"]
        if not filtros:
            return range(total)

        ops = {"gt": operator.gt, "lt": operator.lt, "gte": operator.ge, "lte": operator.le, "eq": operator.eq, "ne": operator.ne}
        indices = list(range(total))

        for chave, esperado in filtros.items():
            partes = chave.rsplit("__", 1)
            coluna, op = partes if (len(partes) == 2 and partes[1] in ops or (len(partes) == 2 and partes[1] == "in")) else (chave, "eq")
            if coluna not in self.schema["colunas"]:
                return []

            regra = self.schema["colunas"][coluna]
            dtype = regra.get("dtype", "str")
            col_vals = self._materializar_coluna(coluna)

            if op == "in":
                alvos = {self._converter_valor_filtro(x, dtype) for x in esperado}
                indices = [i for i in indices if col_vals[i] in alvos]
            else:
                alvo = self._converter_valor_filtro(esperado, dtype)
                fn = ops[op]
                indices = [i for i in indices if col_vals[i] is not None and fn(col_vals[i], alvo)]

            if not indices:
                break
        return indices

    def query(self, campos=None, **filtros):
        indices = self._filtrar_indices(filtros)
        if not indices:
            return []
        colunas_alvo = [c for c in (campos or self.schema["colunas"].keys()) if c in self.schema["colunas"]]
        cols_mat = {c: self._materializar_coluna(c) for c in colunas_alvo}
        return [{c: cols_mat[c][i] for c in colunas_alvo} for i in indices]

    def to_dataframe(self, campos=None, **filtros):
        import pandas as pd
        colunas_alvo = [c for c in (campos or self.schema["colunas"].keys()) if c in self.schema["colunas"]]
        indices = self._filtrar_indices(filtros)
        if not indices:
            return pd.DataFrame(columns=colunas_alvo)
        cols_mat = {c: self._materializar_coluna(c) for c in colunas_alvo}
        return pd.DataFrame({c: [cols_mat[c][i] for i in indices] for c in colunas_alvo})

    def resumo(self):
        print(f"Total de registros: {self.schema['total_registros']}")
        for col, regra in self.schema["colunas"].items():
            print(f"  - {col:18}: {regra['tipo']} ({regra.get('dtype', 'str')})")
