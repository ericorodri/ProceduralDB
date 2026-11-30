import csv
import json
import operator
import zlib


class ProceduralDB:

    def __init__(self, schema=None):
        self.schema = schema or {
            "total_registros": 0,
            "colunas": {}
        }

    @staticmethod
    def _detectar_tipo_e_converter(valores):
        # Tenta converter para inteiro (preservando strings com zero à esquerda, ex: "001")
        try:
            convertidos = []
            for v in valores:
                iv = int(v)
                if str(iv) != v.strip():
                    raise ValueError
                convertidos.append(iv)
            return "int", convertidos
        except (ValueError, TypeError):
            pass

        # Tenta converter para float
        try:
            convertidos = [float(v) for v in valores]
            return "float", convertidos
        except (ValueError, TypeError):
            pass

        return "str", valores

    @staticmethod
    def _detectar_ciclo(valores):
        limite = min(21, len(valores) // 2 + 1)

        for tamanho in range(2, limite):
            padrao = valores[:tamanho]
            if all(valores[i] == padrao[i % tamanho] for i in range(len(valores))):
                return padrao

        return None

    @classmethod
    def from_csv(cls, caminho_csv, encoding="utf-8"):
        with open(caminho_csv, encoding=encoding) as arquivo:
            registros = list(csv.DictReader(arquivo))

        total = len(registros)
        if total == 0:
            return cls()

        colunas = list(registros[0].keys())
        schema = {
            "total_registros": total,
            "colunas": {}
        }

        for col in colunas:
            valores_brutos = [registro[col] for registro in registros]
            dtype, valores = cls._detectar_tipo_e_converter(valores_brutos)
            unicos = list(dict.fromkeys(valores))

            # 1. Valores constantes
            if len(unicos) == 1:
                schema["colunas"][col] = {
                    "tipo": "constante",
                    "dtype": dtype,
                    "valor": unicos[0]
                }
                continue

            # 2. Sequências numéricas inteiras
            if dtype == "int" and total >= 2:
                passo = valores[1] - valores[0]
                if all(valores[i] - valores[i - 1] == passo for i in range(1, total)):
                    schema["colunas"][col] = {
                        "tipo": "sequencia",
                        "dtype": "int",
                        "inicio": valores[0],
                        "passo": passo
                    }
                    continue

            # 3. Padrões cíclicos
            ciclo = cls._detectar_ciclo(valores)
            if ciclo:
                schema["colunas"][col] = {
                    "tipo": "ciclo",
                    "dtype": dtype,
                    "padrao": ciclo
                }
                continue

            # 4. Dicionário para valores repetidos (< 25% de cardinalidade)
            if len(unicos) < total * 0.25:
                mapa = {valor: idx for idx, valor in enumerate(unicos)}
                schema["colunas"][col] = {
                    "tipo": "dicionario",
                    "dtype": dtype,
                    "mapa": unicos,
                    "indices": [mapa[valor] for valor in valores]
                }
                continue

            # 5. Armazenamento bruto (já tipado em int, float ou str)
            schema["colunas"][col] = {
                "tipo": "bruto",
                "dtype": dtype,
                "valores": valores
            }

        return cls(schema)

    def save(self, caminho_pdb):
        bruto = json.dumps(
            self.schema,
            ensure_ascii=False,
            separators=(",", ":")
        ).encode("utf-8")

        with open(caminho_pdb, "wb") as arquivo:
            arquivo.write(zlib.compress(bruto, level=9))

    @classmethod
    def load(cls, caminho_pdb):
        with open(caminho_pdb, "rb") as arquivo:
            dados = zlib.decompress(arquivo.read()).decode("utf-8")

        return cls(json.loads(dados))

    @staticmethod
    def _criar_predicado(operador_str, esperado, dtype):
        ops_num = {
            "gt": operator.gt,
            "lt": operator.lt,
            "gte": operator.ge,
            "lte": operator.le,
        }

        if operador_str == "eq":
            if dtype == "int":
                try:
                    alvo = int(esperado)
                    return lambda v: v == alvo
                except (ValueError, TypeError):
                    return lambda v: False
            if dtype == "float":
                try:
                    alvo = float(esperado)
                    return lambda v: v == alvo
                except (ValueError, TypeError):
                    return lambda v: False
            alvo = str(esperado)
            return lambda v: v == alvo

        if operador_str == "ne":
            if dtype in ("int", "float"):
                try:
                    alvo = float(esperado)
                    return lambda v: v != alvo
                except (ValueError, TypeError):
                    return lambda v: True
            alvo = str(esperado)
            return lambda v: v != alvo

        if operador_str == "in":
            try:
                if dtype == "int":
                    alvo = {int(x) for x in esperado}
                elif dtype == "float":
                    alvo = {float(x) for x in esperado}
                else:
                    alvo = {str(x) for x in esperado}
                return lambda v: v in alvo
            except (ValueError, TypeError):
                return lambda v: False

        if operador_str in ops_num:
            op_fn = ops_num[operador_str]
            try:
                alvo = float(esperado)
                if dtype in ("int", "float"):
                    return lambda v: op_fn(v, alvo)
                return lambda v: op_fn(float(v), alvo)
            except (ValueError, TypeError):
                return lambda v: False

        return lambda v: False

    def _filtrar_indices(self, filtros):
        total = self.schema["total_registros"]
        colunas = self.schema["colunas"]
        if total == 0:
            return []

        operadores_validos = ("gt", "lt", "gte", "lte", "ne", "in")
        indices = range(total)

        for chave, esperado in filtros.items():
            partes = chave.rsplit("__", 1)
            if len(partes) == 2 and partes[1] in operadores_validos:
                coluna, op = partes
            else:
                coluna, op = chave, "eq"

            if coluna not in colunas:
                return []

            regra = colunas[coluna]
            tipo = regra["tipo"]
            dtype = regra.get("dtype", "str")
            pred = self._criar_predicado(op, esperado, dtype)

            # 1. Coluna Constante: avalia 1 única vez
            if tipo == "constante":
                if not pred(regra["valor"]):
                    return []
                continue

            # 2. Coluna Sequência: busca O(1) para igualdade ou cálculo direto
            if tipo == "sequencia":
                inicio = regra["inicio"]
                passo = regra["passo"]
                if op == "eq" and passo != 0:
                    try:
                        alvo = int(esperado)
                        diff = alvo - inicio
                        if diff % passo == 0:
                            idx_exato = diff // passo
                            if 0 <= idx_exato < total:
                                if isinstance(indices, range):
                                    indices = [idx_exato]
                                else:
                                    indices = [idx_exato] if idx_exato in indices else []
                                if not indices:
                                    return []
                                continue
                        return []
                    except (ValueError, TypeError):
                        return []
                indices = [i for i in indices if pred(inicio + i * passo)]

            # 3. Coluna Ciclo: pré-filtra posições do ciclo
            elif tipo == "ciclo":
                padrao = regra["padrao"]
                tam = len(padrao)
                pos_validas = {pos for pos, val in enumerate(padrao) if pred(val)}
                if not pos_validas:
                    return []
                indices = [i for i in indices if (i % tam) in pos_validas]

            # 4. Coluna Dicionário: pré-filtra IDs do mapa e compara inteiros
            elif tipo == "dicionario":
                ids_validos = {idx for idx, val in enumerate(regra["mapa"]) if pred(val)}
                if not ids_validos:
                    return []
                arr_indices = regra["indices"]
                indices = [i for i in indices if arr_indices[i] in ids_validos]

            # 5. Coluna Bruta: varredura direta no array já tipado
            else:
                valores = regra["valores"]
                indices = [i for i in indices if pred(valores[i])]

            if not indices:
                return []

        return list(indices)

    def _extrair_coluna_filtrada(self, col, indices, como_texto=False):
        regra = self.schema['colunas'][col]
        tipo = regra['tipo']
        if tipo == 'constante':
            val = str(regra['valor']) if como_texto else regra['valor']
            return [val] * len(indices)
        if tipo == 'sequencia':
            inicio, passo = regra['inicio'], regra['passo']
            return [str(inicio + i * passo) if como_texto else (inicio + i * passo) for i in indices]
        if tipo == 'ciclo':
            padrao = [str(v) for v in regra['padrao']] if como_texto else regra['padrao']
            tam = len(padrao)
            return [padrao[i % tam] for i in indices]
        if tipo == 'dicionario':
            mapa = [str(v) for v in regra['mapa']] if como_texto else regra['mapa']
            arr = regra['indices']
            return [mapa[arr[i]] for i in indices]
        valores = regra['valores']
        return [str(valores[i]) if como_texto else valores[i] for i in indices]

    def query(self, campos=None, manter_tipos=False, **filtros):
        indices = self._filtrar_indices(filtros)
        if not indices:
            return []

        colunas_alvo = campos if campos is not None else list(self.schema["colunas"].keys())
        dados_colunares = {
            col: self._extrair_coluna_filtrada(col, indices, como_texto=not manter_tipos)
            for col in colunas_alvo
            if col in self.schema["colunas"]
        }

        chaves = list(dados_colunares.keys())
        listas = [dados_colunares[c] for c in chaves]

        return [dict(zip(chaves, linha)) for linha in zip(*listas)]

    def to_dataframe(self, campos=None, **filtros):
        try:
            import pandas as pd
        except ImportError as exc:
            raise ImportError(
                "O pacote 'pandas' é necessário para exportar ao Power BI. "
                "Instale com: pip install pandas"
            ) from exc

        colunas_alvo = campos if campos is not None else list(self.schema["colunas"].keys())
        indices = self._filtrar_indices(filtros)

        if not indices:
            return pd.DataFrame(columns=colunas_alvo)

        dados_colunares = {
            col: self._extrair_coluna_filtrada(col, indices, como_texto=False)
            for col in colunas_alvo
            if col in self.schema["colunas"]
        }

        return pd.DataFrame(dados_colunares)

    def resumo(self):
        print(f"Total de registros: {self.schema['total_registros']}")
        for coluna, regra in self.schema["colunas"].items():
            dtype = regra.get("dtype", "str")
            print(f"  - {coluna:14}: {regra['tipo']} ({dtype})")


if __name__ == "__main__":
    db = ProceduralDB.from_csv("dados/registros_mistos.csv")
    db.save("dados/final.pdb")

    db_carregado = ProceduralDB.load("dados/final.pdb")
    print("\n=== PROCEDURALDB ENGINE v1.3 ===")
    db_carregado.resumo()

    encontrados = db_carregado.query(
        cidade="Criciúma",
        turno="Noite",
        status="Pendente"
    )
    print(f"\nConsulta (Criciúma + Noite + Pendente): {len(encontrados)} registros")
    if encontrados:
        print("Exemplo do primeiro registro:", encontrados)

