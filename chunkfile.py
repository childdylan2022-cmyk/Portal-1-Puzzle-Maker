"""Python port of Valve Hammer's CChunkFile (public/chunkfile.cpp, tyabus/sdk-2013-hammer).

We are NOT just shelling out to Hammer; this reuses Hammer's actual VMF
chunk-file engine semantics. Hammer itself is proprietary; the sdk-2013-hammer
fork ships its source. Original format comment from chunkfile.cpp preserved.

Format:
    chunkname { "key" "value" ... chunkname { ... } }
Chunk names and keys need not be unique.

ReadNext returns ('ok'|'end_of_chunk'|'eof'|'unexpected_eof'|'unexpected_symbol', ...).
"""
from __future__ import annotations

MAX_KEYVALUE_LEN = 1024
MAX_INDENT_DEPTH = 80

class CChunkFile:
    def __init__(self):
        self.depth = 0
        self.indent = ""
        self._toks = []
        self._pos = 0
        self._error_token = ""

    # ---------------- reading ----------------
    @staticmethod
    def _tokenize(text):
        toks, i, n = [], 0, len(text)
        while i < n:
            ch = text[i]
            if ch.isspace(): i += 1; continue
            if ch == '/' and i + 1 < n and text[i + 1] == '/':
                while i < n and text[i] != chr(10): i += 1
                continue
            if ch == '"':
                j = text.index('"', i + 1)
                toks.append(("STRING", text[i + 1:j])); i = j + 1; continue
            if ch in '{}':
                toks.append(("OPERATOR", ch)); i += 1; continue
            j = i
            while j < n and not text[j].isspace() and text[j] not in '{}"': j += 1
            toks.append(("IDENT", text[i:j])); i = j
        return toks

    def open_text(self, text):
        self._toks = self._tokenize(text); self._pos = 0; self.depth = 0; return self

    def open_file(self, path):
        with open(path, 'r', encoding='utf-8', errors='replace') as f:
            return self.open_text(f.read())

    def read_next(self):
        """Returns (result, name, value, chunk_type)."""
        toks = self._toks
        if self._pos < len(toks):
            kind, name = toks[self._pos]; self._pos += 1
            if kind in ("IDENT", "STRING"):
                if self._pos < len(toks):
                    nkind, nval = toks[self._pos]; self._pos += 1
                    if nkind == "OPERATOR":
                        if nval == "{":
                            self.depth += 1
                            return ("ok", name, "", "chunk")
                        self._error_token = nval
                        return ("unexpected_symbol", name, nval, None)
                    return ("ok", name, nval, "key")
                return ("unexpected_eof", name, "", None)
            if kind == "OPERATOR":
                if name == "}":
                    self.depth -= 1
                    return ("end_of_chunk", name, "", None)
                self._error_token = name
                return ("unexpected_symbol", name, name, None)
        if self.depth != 0:
            return ("unexpected_eof", "", "", None)
        return ("eof", "", "", None)

    def read_chunk(self, key_handler=None, chunk_handler=None, skip_unknown=True):
        """Read keys; dispatch keys + nested chunks. Returns result."""
        while True:
            result, name, value, ctype = self.read_next()
            if result == "ok":
                if ctype == "chunk":
                    if chunk_handler:
                        r = chunk_handler(self, name)
                        if r not in (None, "ok"): return r
                    elif skip_unknown:
                        self._skip_chunk()
                else:
                    if key_handler:
                        r = key_handler(name, value)
                        if r not in (None, "ok"): return r
            elif result == "end_of_chunk":
                return "ok"
            else:
                return result

    def _skip_chunk(self):
        d = 1
        while True:
            result, _, _, ctype = self.read_next()
            if result == "ok" and ctype == "chunk": d += 1
            elif result == "end_of_chunk":
                d -= 1
                if d == 0: return
            elif result in ("eof", "unexpected_eof", "unexpected_symbol"): return

    # ---------------- writing ----------------
    def _build_indent(self, depth): self.indent = "	" * max(0, depth)

    def begin_chunk(self, name, out):
        out.append(name + "\r\n" + self.indent + "{"); self.depth += 1; self._build_indent(self.depth); return out

    def end_chunk(self, out):
        if self.depth > 0: self.depth -= 1; self._build_indent(self.depth)
        out.append("}"); return out

    def write_key_value(self, key, value, out):
        out.append(f'"{key}" "{value}"'); return out

    def render(self, out_lines):
        # re-indent according to CChunkFile.WriteLine semantics
        text, res, depth = "", [], 0
        for raw in out_lines:
            line = raw.strip()
            if line == "}":
                depth = max(0, depth - 1); res.append("	" * depth + line)
            else:
                res.append("	" * depth + line)
                if line.endswith("{"): depth += 1
        return (chr(13)+chr(10)).join(res) + chr(13)+chr(10)
