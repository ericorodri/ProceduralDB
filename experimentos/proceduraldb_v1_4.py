import csv
import json
import operator
import struct
import zlib
from datetime import datetime, timezone
import numpy as np


class ProceduralDBv14:
    MAGIC = b"PDB4"

    def __init__(self, schema=None, colunas_dados=None):
        self.schema = schema or {"total_registros": 0, "colunas": {}}
        self.colunas_dados = colunas_dados or {}

    @staticmethod
    def _detectar_ciclo(valores):
        limite = min(25, len(valores) // 2 + 1)
        for tamanho in range(2, limite):
            padrao = valores[:tamanho]
            if all(valores[i] == padrao[i % tamanho] for i in range(len(valores))):
                return padrao
        return None

    @staticmethod
    def _tentar_bloco_temporal(valores):
        try:
            epochs = [
                int(datetime.strptime(v.strip(), "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp())
                for v in valores
            ]
        except (ValueError, TypeError):
            return None

        total = len(epochs)
        if total == 0:
            return None

        rep = 1
        while rep < total and epochs[rep] == epochs[0]:
            rep += 1

        blocos = []
        i = 0
        while i < total:
            if i + rep < total and all(epochs[i + k] == epochs[i] for k in range(rep)):
                passo = epochs[i + rep] - epochs[i]
                j = i + rep
                while j + rep <= total:
                    esperado = epochs[i] + ((j - i) // rep) * passo
                    if all(epochs[j + k] == esperado for k in range(rep)):
                        j += rep
                    else:
                        break
                qtd_bloco = j - i
                if qtd_bloco >= rep * 2:
                    blocos.append(["reg", epochs[i], passo, qtd_bloco, rep])
                    i = j
                    continue

            fb = [epochs[i]]
            i += 1
            while i < total:
                if i + rep < total and all(epochs[i + k] == epochs[i] for k in range(rep)):
                    passo_teste = epochs[i + rep] - epochs[i]
                    if i + 2 * rep <= total and all(
                        epochs[i + rep + k] == epochs[i] + passo_teste for k in range(rep)
                    ):
                        break
                fb.append(epochs[i])
                i += 1
            blocos.append(["fallback", fb])
        return blocos

    @staticmethod
    def _tentar_inteiro_ou_escalonado(valores):
        try:
            ints = []
            for v in valores:
                iv = int(v)
                if str(iv) != v.strip():
                    raise ValueError
                ints.append(iv)
            return "int", 1, np.array(ints, dtype=np.int64)
        except (ValueError, TypeError):
            pass

        try:
            max_casas = 0
            floats = []
            for v in valores:
                s = v.strip()
                f = float(s)
                floats.append(f)
                if "." in s:
                    casas = len(s.split(".")[-1])
                    if casas > max_casas:
                        max_casas = casas
            if max_casas <= 4:
                fator = 10 ** max_casas
                escalonados = np.rint(np.array(floats, dtype=np.float64) * fator).astype(np.int64)
                if np.allclose(escalonados / fator, floats, atol=1e-9):
                    return "scaled_int", fator, escalonados
        except (ValueError, TypeError):
            pass

        return "str", 1, valores

    @classmethod
    def from_csv(cls, caminho_csv, encoding="utf-8"):
        with open(caminho_csv, encoding=encoding) as f:
            registros = list(csv.DictReader(f))

        total = len(registros)
        if total == 0:
            return cls()

        colunas = list(registros[0].keys())
        schema = {"total_registros": total, "colunas": {}}
        colunas_dados = {}

        for col in colunas:
            valores_brutos = [r[col] for r in registros]
            blocos_temp = cls._tentar_bloco_temporal(valores_brutos)
            if blocos_temp is not None:
                schema["colunas"][col] = {"tipo": "bloco_temporal", "dtype": "timestamp", "blocos": blocos_temp}
                colunas_dados[col] = cls._materializar_bloco_temporal(blocos_temp, total)
                continue

            kind, fator, arr_ou_lista = cls._tentar_inteiro_ou_escalonado(valores_brutos)

            if kind in ("int", "scaled_int"):
                if np.all(arr_ou_lista == arr_ou_lista[0]):
                    schema["colunas"][col] = {"tipo": "constante", "dtype": kind, "fator": fator, "valor": int(arr_ou_lista[0])}
                    colunas_dados[col] = arr_ou_lista
                    continue
                if kind == "int" and total >= 2:
                    diffs = np.diff(arr_ou_lista)
                    passo = int(diffs[0])
                    if np.all(diffs == passo):
                        schema["colunas"][col] = {"tipo": "sequencia", "dtype": "int", "inicio": int(arr_ou_lista[0]), "passo": passo}
                        colunas_dados[col] = arr_ou_lista
                        continue
                if total >= 2:
                    base = int(arr_ou_lista[0])
                    deltas = np.diff(arr_ou_lista)
                    if deltas.min() >= -32768 and deltas.max() <= 32767:
                        deltas_i16 = deltas.astype(np.int16)
                        schema["colunas"][col] = {"tipo": "delta_escalonado", "dtype": kind, "fator": fator, "base": base, "bin_dtype": "int16"}
                        colunas_dados[col] = (arr_ou_lista, deltas_i16)
                        continue
                schema["colunas"][col] = {"tipo": "binario_num", "dtype": kind, "fator": fator, "bin_dtype": "int64"}
                colunas_dados[col] = arr_ou_lista
                continue

            unicos = list(dict.fromkeys(arr_ou_lista))
            if len(unicos) == 1:
                schema["colunas"][col] = {"tipo": "constante", "dtype": "str", "valor": unicos}
                colunas_dados[col] = arr_ou_lista
                continue
            ciclo = cls._detectar_ciclo(arr_ou_lista)
            if ciclo:
                schema["colunas"][col] = {"tipo": "ciclo", "dtype": "str", "padrao": ciclo}
                colunas_dados[col] = arr_ou_lista
                continue
            if len(unicos) < total * 0.25:
                mapa = {v: idx for idx, v in enumerate(unicos)}
                idx_dtype = np.uint8 if len(unicos) <= 255 else np.uint16
                arr_idx = np.array([mapa[v] for v in arr_ou_lista], dtype=idx_dtype)
                schema["colunas"][col] = {"tipo": "dicionario", "dtype": "str", "mapa": unicos, "bin_dtype": "uint8" if idx_dtype == np.uint8 else "uint16"}
                colunas_dados[col] = arr_idx
                continue

            schema["colunas"][col] = {"tipo": "bruto", "dtype": "str"}
            colunas_dados[col] = arr_ou_lista

        return cls(schema, colunas_dados)

    @staticmethod
    def _materializar_bloco_temporal(blocos, total):
        epochs = np.empty(total, dtype=np.int64)
        pos = 0
        for b in blocos:
            if b[0] == "reg":
                _, inicio, passo, qtd, rep = b
                base_grupos = inicio + np.arange(qtd // rep, dtype=np.int64) * passo
                epochs[pos : pos + qtd] = np.repeat(base_grupos, rep)
                pos += qtd
            else:
                fb = b[1]
                epochs[pos : pos + len(fb)] = fb
                pos += len(fb)
        return epochs

    def save(self, caminho_pdb):
        chunks, offset, meta = [], 0, {}
        for col, regra in self.schema["colunas"].items():
            rc = dict(regra)
            t = regra["tipo"]
            if t == "delta_escalonado":
                raw = self.colunas_dados[col][1].tobytes()
            elif t in ("binario_num", "dicionario"):
                raw = self.colunas_dados[col][1].tobytes()
            elif t == "bruto":
                raw = json.dumps(self.colunas_dados[col], ensure_ascii=False).encode("utf-8")
            else:
                raw = None
            if raw is not None:
                rc["offset"], rc["nbytes"] = offset, len(raw)
                chunks.append(raw)
                offset += len(raw)
            meta[col] = rc

        hb = json.dumps({"total_registros": self.schema["total_registros"], "colunas": meta}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        comp = zlib.compress(b"".join(chunks), level=6)
        with open(caminho_pdb, "wb") as f:
            f.write(self.MAGIC + struct.pack("<I", len(hb)) + hb + comp)

    @classmethod
    def load(cls, caminho_pdb):
        with open(caminho_pdb, "rb") as f:
            if f.read(4) != cls.MAGIC:
                raise ValueError("PDB4 invalido")
            hlen = struct.unpack("<I", f.read(4))[0]
            header = json.loads(f.read(hlen).decode("utf-8"))
            pay = zlib.decompress(f.read())

        total, dados = header["total_registros"], {}
        for col, r in header["colunas"].items():
            t = r["tipo"]
            if t == "bloco_temporal":
                dados[col] = cls._materializar_bloco_temporal(r["blocos"], total)
            elif t == "constante":
                dados[col] = np.full(total, r["valor"], dtype=np.int64) if r["dtype"] in ("int", "scaled_int") else [r["valor"]] * total
            elif t == "sequencia":
                dados[col] = r["inicio"] + np.arange(total, dtype=np.int64) * r["passo"]
            elif t == "delta_escalonado":
                d = np.frombuffer(pay, dtype=np.int16, count=r["nbytes"] // 2, offset=r["offset"])
                a = np.empty(total, dtype=np.int64)
                a[0] = r["base"]
                if total > 1:
                    np.cumsum(d, out=a[1:])
                    a[1:] += r["base"]
                dados[col] = (a, d)
            elif t == "binario_num":
                dados[col] = np.frombuffer(pay, dtype=np.int64, count=r["nbytes"] // 8, offset=r["offset"])
            elif t == "dicionario":
                dt = np.uint8 if r["bin_dtype"] == "uint8" else np.uint16
                dados[col] = np.frombuffer(pay, dtype=dt, count=r["nbytes"] // (1 if dt == np.uint8 else 2), offset=r["offset"])
            elif t == "ciclo":
                dados[col] = r["padrao"]
            elif t == "bruto":
                dados[col] = json.loads(pay[r["offset"] : r["offset"] + r["nbytes"]].decode("utf-8"))
        return cls(header, dados)

    def _get_array_numerico(self, col):
        return self.colunas_dados[col][0] if self.schema["colunas"][col]["tipo"] == "delta_escalonado" else self.colunas_dados[col]

    def _filtrar_indices(self, filtros):
        total = self.schema["total_registros"]
        if total == 0:
            return np.array([], dtype=np.int64)
        operadores_validos = ("gt", "lt", "gte", "lte", "ne", "in")
        ops_np = {"gt": operator.gt, "lt": operator.lt, "gte": operator.ge, "lte": operator.le, "eq": operator.eq, "ne": operator.ne}
        mask = np.ones(total, dtype=bool)

        for chave, esperado in filtros.items():
            partes = chave.rsplit("__", 1)
            coluna, op = partes if (len(partes) == 2 and partes[1] in operadores_validos) else (chave, "eq")
            if coluna not in self.schema["colunas"]:
                return np.array([], dtype=np.int64)
            regra = self.schema["colunas"][coluna]
            tipo, dtype = regra["tipo"], regra.get("dtype", "str")

            if dtype in ("int", "scaled_int"):
                fator = regra.get("fator", 1)
                arr = self._get_array_numerico(coluna)
                if op == "in":
                    mask &= np.isin(arr, [int(round(float(x) * fator)) for x in esperado])
                else:
                    mask &= ops_np[op](arr, int(round(float(esperado) * fator)))
            elif tipo == "bloco_temporal":
                epochs = self.colunas_dados[coluna]
                if op == "in":
                    mask &= np.isin(epochs, [int(datetime.strptime(str(x).strip(), "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()) for x in esperado])
                else:
                    mask &= ops_np[op](epochs, int(datetime.strptime(str(esperado).strip(), "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()))
            elif tipo == "ciclo":
                padrao, tam = regra["padrao"], len(regra["padrao"])
                if op == "eq": pos_validas = [i for i, v in enumerate(padrao) if v == str(esperado)]
                elif op == "ne": pos_validas = [i for i, v in enumerate(padrao) if v != str(esperado)]
                elif op == "in": pos_validas = [i for i, v in enumerate(padrao) if v in {str(x) for x in esperado}]
                else: pos_validas = []
                if not pos_validas: return np.array([], dtype=np.int64)
                mask &= np.isin(np.arange(total) % tam, pos_validas)
            elif tipo == "dicionario":
                mapa = regra["mapa"]
                if op == "eq": ids = [i for i, v in enumerate(mapa) if v == str(esperado)]
                elif op == "ne": ids = [i for i, v in enumerate(mapa) if v != str(esperado)]
                elif op == "in": ids = [i for i, v in enumerate(mapa) if v in {str(x) for x in esperado}]
                else: ids = []
                if not ids: return np.array([], dtype=np.int64)
                mask &= np.isin(self.colunas_dados[coluna], ids)
            elif tipo == "constante":
                val = regra["valor"]
                if not ((val == str(esperado)) if op == "eq" else (val != str(esperado))):
                    return np.array([], dtype=np.int64)
            if not np.any(mask):
                return np.array([], dtype=np.int64)
        return np.flatnonzero(mask)

    def _extrair_coluna_np(self, col, idx_np):
        regra = self.schema["colunas"][col]
        tipo, dtype = regra["tipo"], regra.get("dtype", "str")
        if tipo == "bloco_temporal":
            return [datetime.fromtimestamp(int(e), tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S") for e in self.colunas_dados[col][idx_np]]
        if dtype == "scaled_int":
            return self._get_array_numerico(col)[idx_np] / regra["fator"]
        if dtype == "int":
            return self._get_array_numerico(col)[idx_np]
        if tipo == "ciclo":
            padrao, tam = regra["padrao"], len(regra["padrao"])
            return [padrao[int(m)] for m in (idx_np % tam)]
        if tipo == "dicionario":
            return np.array(regra["mapa"], dtype=object)[self.colunas_dados[col][idx_np]]
        if tipo == "constante":
            return [regra["valor"]] * len(idx_np)
        valores = self.colunas_dados[col]
        return [valores[int(i)] for i in idx_np]

    def query(self, campos=None, **filtros):
        idx_np = self._filtrar_indices(filtros)
        if len(idx_np) == 0:
            return []
        colunas_alvo = campos if campos is not None else list(self.schema["colunas"].keys())
        dados = {col: (self._extrair_coluna_np(col, idx_np).tolist() if isinstance(self._extrair_coluna_np(col, idx_np), np.ndarray) else self._extrair_coluna_np(col, idx_np)) for col in colunas_alvo if col in self.schema["colunas"]}
        chaves = list(dados.keys())
        return [dict(zip(chaves, linha)) for linha in zip(*[dados[c] for c in chaves])]

    def to_dataframe(self, campos=None, **filtros):
        import pandas as pd
        colunas_alvo = campos if campos is not None else list(self.schema["colunas"].keys())
        idx_np = self._filtrar_indices(filtros)
        if len(idx_np) == 0:
            return pd.DataFrame(columns=colunas_alvo)
        return pd.DataFrame({col: self._extrair_coluna_np(col, idx_np) for col in colunas_alvo if col in self.schema["colunas"]})

    def resumo(self):
        print(f"Total de registros: {self.schema['total_registros']}")
        for col, regra in self.schema["colunas"].items():
            extra = ""
            if regra["tipo"] == "delta_escalonado":
                extra = f" | fator={regra['fator']}, bin={regra['bin_dtype']}"
            elif regra["tipo"] == "bloco_temporal":
                extra = f" | blocos={len(regra['blocos'])}"
            print(f"  - {col:14}: {regra['tipo']} ({regra.get('dtype', 'str')}){extra}")
