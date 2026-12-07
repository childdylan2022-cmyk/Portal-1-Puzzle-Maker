"""Minimal Source MDL v48 + VVD + VTX(dx90) -> JSON mesh. EXPERIMENTAL.

No live render is possible in this environment; structure verified against
Valve studio.h / optimize.h and the gkjohnson/source-engine-model-loader layout,
but exact visual correctness (winding, bone xform, texture) is NOT visually
confirmed here. Static unanimated props are the intended use.

Output: {name, hull_min, hull_max, verts:[x,y,z...], normals, uvs, indices, counts}
verts/normals/uvs are SOURCE space (Z-up, left-handed); caller converts.
"""
from __future__ import annotations
import json, struct, sys
from pathlib import Path

def _i32(b, o): return struct.unpack_from("<i", b, o)[0]
def _f32(b, o): return struct.unpack_from("<f", b, o)[0]
def _u16(b, o): return struct.unpack_from("<H", b, o)[0]
def _u8(b, o): return b[o]

def _cstr(b, o, n=10**9):
    end = b.index(b"\x00", o)
    return b[o:end if end < o + n else o + n].decode("latin1", "replace")

def parse_vvd(v: bytes):
    numLODs = struct.unpack_from("<I", v, 12)[0]
    numLODVertexes = list(struct.unpack_from("<8i", v, 16))
    numFixups = _i32(v, 48); fixupTableStart = _i32(v, 52)
    vertexDataStart = _i32(v, 56); tangentDataStart = _i32(v, 60)
    n = numLODVertexes[0]
    VERT = 48
    raw = bytearray(v[vertexDataStart: tangentDataStart])
    if numFixups:
        out = bytearray()
        for i in range(numFixups):
            lod = _i32(v, fixupTableStart + i * 12)
            src = _i32(v, fixupTableStart + i * 12 + 4)
            cnt = _i32(v, fixupTableStart + i * 12 + 8)
            out += raw[src * VERT: (src + cnt) * VERT]
        raw = out
    verts, normals, uvs = [], [], []
    for i in range(n):
        base = i * VERT
        # boneweights[0:16], position@16, normal@28, texcoord@40
        verts += [struct.unpack_from("<3f", raw, base + 16)]
        normals += [struct.unpack_from("<3f", raw, base + 28)]
        uvs += [struct.unpack_from("<2f", raw, base + 40)]
    return {"count": n, "verts": verts, "normals": normals, "uvs": uvs, "rawnum": numLODVertexes}

def parse_mdl(m: bytes):
    hull_min = struct.unpack_from("<3f", m, 112)
    hull_max = struct.unpack_from("<3f", m, 124)
    numtextures = _i32(m, 180); textureindex = _i32(m, 184)
    numbodyparts = _i32(m, 232); bodypartindex = _i32(m, 236)
    name = _cstr(m, 12, 64)
    textures = []
    for i in range(numtextures):
        off = textureindex + i * 64
        sz = _i32(m, off)
        textures.append(_cstr(m, off + sz))
    meshes = []  # flat list with global vertex base
    for bp in range(numbodyparts):
        bpoff = bodypartindex + bp * 16
        nummodels = _i32(m, bpoff + 4); modelindex = _i32(m, bpoff + 12)
        for mi in range(nummodels):
            mo = bpoff + modelindex + mi * 148
            nummeshes = _i32(m, mo + 72); meshindex = _i32(m, mo + 76)
            model_vertexindex = _i32(m, mo + 84)  # bytes into VVD vertex data
            model_vert_base = model_vertexindex // VERT if (VERT := 48) else 0
            for msh in range(nummeshes):
                me = mo + meshindex + msh * 116
                material = _i32(m, me + 0)
                numvertices = _i32(m, me + 8); vertexoffset = _i32(m, me + 12)
                meshes.append({
                    "material": material,
                    "mesh_vert_offset": vertexoffset,
                    "numvertices": numvertices,
                    "model_vert_base": model_vert_base,
                    "mesh_index_in_vtx": msh,
                    "model_index_in_vtx": mi,
                    "bodypart_index_in_vtx": bp,
                })
    return {"name": name, "hull_min": hull_min, "hull_max": hull_max,
            "textures": textures, "meshes": meshes}

def parse_vtx(t: bytes):
    numLODs = _i32(t, 24); bodyPartOffset = _i32(t, 32); numBodyParts = _i32(t, 28)
    tri = []  # (global_index, mesh_id, material-ish)
    for bp in range(numBodyParts):
        bpo = bodyPartOffset + bp * 8
        numModels = _i32(t, bpo + 0); modelOffset = _i32(t, bpo + 4)
        for mi in range(numModels):
            mo = bpo + modelOffset + mi * 8
            numLODs_m = _i32(t, mo + 0); lodOffset = _i32(t, mo + 4)
            if numLODs_m < 1: continue
            # LOD 0 only
            lo = mo + lodOffset
            numMeshes = _i32(t, lo + 0); meshOffset = _i32(t, lo + 4)
            for msh in range(numMeshes):
                me = lo + meshOffset + msh * 9
                numStripGroups = _i32(t, me + 0); sgOffset = _i32(t, me + 4)
                for sg in range(numStripGroups):
                    sgo = me + sgOffset + sg * 33
                    numVerts = _i32(t, sgo + 0); vertOffset = _i32(t, sgo + 4)
                    numIndices = _i32(t, sgo + 8); indexOffset = _i32(t, sgo + 12)
                    numStrips = _i32(t, sgo + 16); stripOffset = _i32(t, sgo + 20)
                    idx_base = sgo + indexOffset
                    vtx_base = sgo + vertOffset
                    for s in range(numStrips):
                        st = sgo + stripOffset + s * 35
                        s_numIndices = _i32(t, st + 0); s_indexOffset = _i32(t, st + 4)
                        flags = _u8(t, st + 18)
                        # STRIP_IS_TRISTRIP=1, STRIP_IS_TRILIST=2
                        seq = []
                        for k in range(s_numIndices):
                            ix = _u16(t, idx_base + (s_indexOffset + k) * 2)
                            origMeshVertID = _u16(t, vtx_base + ix * 6 + 4)  # Vertex_t = u8 boneWeightIndex[3]+u8 numBones+u16 origMeshVertID (6 bytes)
                            seq.append(origMeshVertID)
                        if flags & 1:  # tristrip -> triangles
                            for k in range(len(seq) - 2):
                                a, b, c = seq[k], seq[k + 1], seq[k + 2]
                                if a == b or b == c or a == c: continue
                                if k % 2: tri.append((a, c, b))
                                else: tri.append((a, b, c))
                        else:  # trilist
                            for k in range(0, len(seq) - 2, 3):
                                a, b, c = seq[k], seq[k + 1], seq[k + 2]
                                if a == b or b == c or a == c: continue
                                tri.append((a, b, c))
    return tri

def convert(mdl_path: Path):
    stem = str(mdl_path)
    mdl = mdl_path.read_bytes()
    vvd = Path(stem[:-4] + ".vvd").read_bytes()
    vtx = Path(stem[:-4] + ".dx90.vtx").read_bytes()
    M = parse_mdl(mdl); V = parse_vvd(vvd); tri = parse_vtx(vtx)
    # flatten triangles; note DX(CW)->reverse winding handled by caller; keep raw
    flat = [i for t in tri for i in t]
    return {
        "name": M["name"], "hull_min": M["hull_min"], "hull_max": M["hull_max"],
        "textures": M["textures"], "meshes": M["meshes"],
        "vert_count": V["count"], "index_count": len(flat),
        "positions": [c for v in V["verts"] for c in v],
        "normals": [c for v in V["normals"] for c in v],
        "uvs": [c for v in V["uvs"] for c in v],
        "indices": flat,
        "note": "SOURCE space Z-up LH; DX clockwise winding; not visually verified",
    }

if __name__ == "__main__":
    src = Path(sys.argv[1])
    out = convert(src)
    dest = src.with_suffix(".json")
    dest.write_text(json.dumps(out))
    print("wrote", dest, "verts", out["vert_count"], "indices", out["index_count"],
          "tris", out["index_count"] // 3, "textures", out["textures"])
