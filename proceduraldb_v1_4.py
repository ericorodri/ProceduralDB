
    def save(self, caminho_pdb):
        payload_chunks = []
        offset = 0
        meta_colunas = {}

        for col, regra in self.schema["colunas"].items():
            regra_copia = dict(regra)
            tipo = regra["tipo"]

            if tipo == "delta_escalonado":
                _, deltas_i16 = self.colunas_dados[col]
                raw = deltas_i16.tobytes()
                regra_copia["offset"] = offset
                regra_copia["nbytes"] = len(raw)
                payload_chunks.append(raw)
                offset += len(raw)

            elif tipo in ("binario_num", "dicionario"):
                raw = self.colunas_dados[col].tobytes()
                regra_copia["offset"] = offset
                regra_copia["nbytes"] = len(raw)
                payload_chunks.append(raw)
                offset += len(raw)

            elif tipo == "bruto":
                raw = json.dumps(self.colunas_dados[col], ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                regra_copia["offset"] = offset
                regra_copia["nbytes"] = len(raw)
                payload_chunks.append(raw)
                offset += len(raw)

            meta_colunas[col] = regra_copia

        header_dict = {
            "total_registros": self.schema["total_registros"],
            "colunas": meta_colunas,
        }
        header_bytes = json.dumps(header_dict, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        payload_comprimido = zlib.compress(b"".join(payload_chunks), level=6)

        with open(caminho_pdb, "wb") as f:
            f.write(self.MAGIC)
            f.write(struct.pack("<I", len(header_bytes)))
            f.write(header_bytes)
            f.write(payload_comprimido)

    @classmethod
    def load(cls, caminho_pdb):
        with open(caminho_pdb, "rb") as f:
            if f.read(4) != cls.MAGIC:
                raise ValueError("Arquivo inválido ou versão incompatível com PDB4.")
            header_len = struct.unpack("<I", f.read(4))
            header = json.loads(f.read(header_len).decode("utf-8"))
            payload = zlib.decompress(f.read())

        total = header["total_registros"]
        colunas_dados = {}

        for col, regra in header["colunas"].items():
            tipo = regra["tipo"]
            if tipo == "bloco_temporal":
                colunas_dados[col] = cls._materializar_bloco_temporal(regra["blocos"], total)
            elif tipo == "constante":
                if regra["dtype"] in ("int", "scaled_int"):
                    colunas_dados[col] = np.full(total, regra["valor"], dtype=np.int64)
                else:
                    colunas_dados[col] = [regra["valor"]] * total
            elif tipo == "sequencia":
                colunas_dados[col] = regra["inicio"] + np.arange(total, dtype=np.int64) * regra["passo"]
            elif tipo == "delta_escalonado":
                off, nb = regra["offset"], regra["nbytes"]
                deltas = np.frombuffer(payload, dtype=np.int16, count=nb // 2, offset=off)
                arr = np.empty(total, dtype=np.int64)
                arr = regra["base"]
                if total > 1:
                    np.cumsum(deltas, out=arr[1:])
                    arr[1:] += regra["base"]
                colunas_dados[col] = (arr, deltas)
            elif tipo == "binario_num":
                off, nb = regra["offset"], regra["nbytes"]
                colunas_dados[col] = np.frombuffer(payload, dtype=np.int64, count=nb // 8, offset=off)
            elif tipo == "dicionario":
                off, nb = regra["offset"], regra["nbytes"]
                dt = np.uint8 if regra["bin_dtype"] == "uint8" else np.uint16
                colunas_dados[col] = np.frombuffer(payload, dtype=dt, count=nb // (1 if dt == np.uint8 else 2), offset=off)
            elif tipo == "ciclo":
                colunas_dados[col] = regra["padrao"]
            elif tipo == "bruto":
                off, nb = regra["offset"], regra["nbytes"]
                colunas_dados[col] = json.loads(payload[off : off + nb].decode("utf-8"))

        return cls(header, colunas_dados)

    def _get_array_numerico(self, col):
        return self.colunas_dados[col] if self.schema["colunas"][col]["tipo"] == "delta_escalonado" else self.colunas_dados[col]

    def _filtrar_indices(self, filtros):
        total = self.schema["total_registros"]
        if total == 0:
            return np.array([], dtype=np.int64)
        operadores_validos = ("gt", "lt", "gte", "lte", "ne", "in")
        ops_np = {"gt": operator.gt, "lt": operator.lt, "gte": operator.ge, "lte": operator.le, "eq": operator.eq, "ne": operator.ne}
        mask = np.ones(total, dtype=bool)

        for chave, esperado in filtros.items():
            partes = chave.rsplit("__", 1)
            coluna, op = partes if (len(partes) == 2 and partes in operadores_validos) else (chave, "eq")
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
                padrao = regra["padrao"]
                tam = len(padrao)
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
