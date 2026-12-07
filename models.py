"""Source VPK v2 reader + asset cache for Portal 1.

vpk.exe in this install crashes on extraction (0xC0000005), so we parse the
VPK v2 directory tree ourselves. Format (verified against portal_pak_dir.vpk):

  header(28) : sig 0x55aa1234 | ver=2 | treeSize | fileDataSize |
               archiveMD5Size | otherMD5Size | signatureSize
  tree @28   : repeated [ext\0 path\0 fn\0 entry...] ; empty string ends a level
               entry = <I crc, <H preload, <H archive, <I offset, <I length,
                       <H term=0xffff> (18 bytes) then preload bytes
  payload    : archive==0x7fff -> embedded in dir after preload; else
               portal_pak_%03d.vpk (archive index) at offset, length.
"""
from __future__ import annotations
import os, struct
from pathlib import Path

PORTAL = Path(os.environ.get("PORTAL_DIR", r"C:\Program Files (x86)\Steam\steamapps\common\Portal"))
GAME = PORTAL / "portal"
CACHE = Path(__file__).resolve().parent / "models_cache"

PROPS = [
    "models/props/portal_cleanser_1.mdl", "models/props/portal_cleanser_1.vvd",
    "models/props/portal_cleanser_1.dx90.vtx",
    "models/props/door_01_lftdoor_reference.mdl", "models/props/door_01_lftdoor_reference.vvd",
    "models/props/door_01_lftdoor_reference.dx90.vtx",
    "models/props/door_01_rtdoor_reference.mdl", "models/props/door_01_rtdoor_reference.vvd",
    "models/props/door_01_rtdoor_reference.dx90.vtx",
    "models/props/door_01_frame_reference.mdl", "models/props/door_01_frame_reference.vvd",
    "models/props/door_01_frame_reference.dx90.vtx",
    "models/props/metal_box.mdl", "models/props/metal_box.vvd", "models/props/metal_box.dx90.vtx",
    "models/props/button_base_reference.mdl", "models/props/button_base_reference.vvd",
    "models/props/button_base_reference.dx90.vtx",
    "models/props/button_top_reference.mdl", "models/props/button_top_reference.vvd",
    "models/props/button_top_reference.dx90.vtx",
    "materials/models/props/door_01.vtf", "materials/models/props/door_01.vmt",
    "materials/models/props/portal_cleanser.vtf", "materials/models/props/portal_cleanser.vmt",
    "materials/models/props/metal_box.vtf", "materials/models/props/metal_box.vmt",
    "materials/models/props/button_top.vtf", "materials/models/props/button_base.vtf",
    "materials/effects/portal_cleanser.vtf", "materials/effects/portal_cleanser.vmt",
    "particles/cleansers.pcf",
]


def _readstr(b: bytes, p: int):
    e = b.index(b"\x00", p)
    return b[p:e].decode("latin1", "replace"), e + 1


def _chunks(vpkdir: Path):
    base = vpkdir.name[:-8] if vpkdir.name.endswith("_dir.vpk") else vpkdir.stem
    out, i = [], 0
    while True:
        f = vpkdir.with_name(f"{base}_{i:03d}.vpk")
        if not f.exists():
            break
        out.append(f)
        i += 1
    return out


def index(vpkdir: Path | None = None):
    vpkdir = vpkdir or (GAME / "portal_pak_dir.vpk")
    data = vpkdir.read_bytes()
    sig, ver, treesize = struct.unpack_from("<III", data, 0)
    if sig != 0x55AA1234:
        raise ValueError("not a VPK")
    pos = 28 if ver == 2 else 12
    tend = pos + treesize
    chunks = _chunks(vpkdir)
    entries: dict[str, tuple] = {}

    def readstr(p):
        return _readstr(data, p)

    p = pos
    while p < tend:
        ext, p = readstr(p)
        if ext == "":
            break
        while p < tend:
            path, p = readstr(p)
            if path == "":
                break
            while p < tend:
                fn, p = readstr(p)
                if fn == "":
                    break
                crc, pre, arc, off, ln, term = struct.unpack_from("<IHHIIH", data, p)
                p += 18 + pre
                full = ((path + "/" + fn + "." + ext) if path else (fn + "." + ext)).lower().lstrip("/")
                entries[full] = (arc, off, ln, pre, p - pre, vpkdir, chunks)
    return entries


def read_file(entries: dict, name: str) -> bytes:
    arc, off, ln, pre, prepos, vpkdir, chunks = entries[name.lower()]
    if arc == 0x7FFF:
        data = vpkdir.read_bytes()
        return data[prepos + pre: prepos + pre + ln]
    with chunks[arc].open("rb") as fh:
        fh.seek(off + pre)
        return fh.read(ln - pre)


def extract(entries: dict, name: str, dest: Path | None = None) -> Path:
    payload = read_file(entries, name)
    dest = dest or (CACHE / name.lower())
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(payload)
    return dest


def build_cache(vpkdir: Path | None = None) -> dict:
    entries = index(vpkdir)
    CACHE.mkdir(parents=True, exist_ok=True)
    have = set(entries)
    written, missing = [], []
    for name in PROPS:
        if name.lower() in have:
            written.append(str(extract(entries, name)))
        else:
            missing.append(name)
    return {"cached": len(written), "missing": missing, "total_in_pak": len(entries)}


if __name__ == "__main__":
    import json
    print(json.dumps(build_cache(), indent=2))
