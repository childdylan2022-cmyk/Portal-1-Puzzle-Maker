"""
ppm_core.py - Portal Puzzle Maker core (Valve-accurate pieces).

Design JSON -> Portal 1 VMF, compile with bundled VBSP/VVIS/VRAD, launch Portal.
This VBSP build requires brush sides wound clockwise from outside (see side()).
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

PORTAL = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Portal")
GAME = PORTAL / "portal"
BIN = PORTAL / "bin"
PPM = GAME / "custom" / "ppm"
MAPS = PPM / "maps"
GAME_MAPS = GAME / "maps"
DESIGNS = PPM / "designs"

COLS, ROWS, CELL = 16, 12, 128
WALL_T = 16
FLOOR_Z, CEIL_Z = 0.0, 256.0

MAT_FLOOR = "concrete/concrete_modular_floor001a"
MAT_CEILING = "concrete/concrete_modular_ceiling001a"
MAT_PANEL = "concrete/concrete_modular_wall001a"
MAT_METAL = "metal/metalwall061f"
MAT_DOOR = "metal/metaldoor028a"
MAT_NODRAW = "tools/toolsnodraw"

UV_H = ('[1 0 0 0] 0.25', '[0 -1 0 0] 0.25')
UV_X = ('[0 1 0 0] 0.25', '[0 0 -1 0] 0.25')
UV_Y = ('[1 0 0 0] 0.25', '[0 0 -1 0] 0.25')

_UID = [1000]
def uid():
    _UID[0] += 1
    return _UID[0]

def fmt(v):
    if isinstance(v, float):
        s = f"{v:.3f}".rstrip("0").rstrip(".")
        return s if s not in ("", "-0") else "0"
    return str(v)

def vec(v):
    return " ".join(fmt(x) for x in v)

def side(i, a, b, c, mat, uv):
    u, v = uv
    return (f'\t\t"side"\n\t\t{{\n'
            f'\t\t\t"id" "{i}"\n'
            f'\t\t\t"plane" "({vec(a)}) ({vec(c)}) ({vec(b)})"\n'
            f'\t\t\t"material" "{mat}"\n'
            f'\t\t\t"uaxis" "{u}"\n\t\t\t"vaxis" "{v}"\n'
            f'\t\t\t"rotation" "0"\n\t\t\t"lightmapscale" "16"\n'
            f'\t\t\t"smoothing_groups" "0"\n\t\t}}\n')

def box(i, x0, y0, z0, x1, y1, z1, mat):
    s = ""
    s += side(i+1, (x0,y0,z1), (x1,y0,z1), (x1,y1,z1), mat, UV_H)
    s += side(i+2, (x0,y1,z0), (x1,y1,z0), (x1,y0,z0), mat, UV_H)
    s += side(i+3, (x1,y0,z0), (x1,y1,z0), (x1,y1,z1), mat, UV_X)
    s += side(i+4, (x0,y0,z0), (x0,y0,z1), (x0,y1,z1), mat, UV_X)
    s += side(i+5, (x0,y1,z0), (x0,y1,z1), (x1,y1,z1), mat, UV_Y)
    s += side(i+6, (x0,y0,z0), (x1,y0,z0), (x1,y0,z1), mat, UV_Y)
    return f'\t"solid"\n\t{{\n\t\t"id" "{i}"\n{s}\t}}\n'

def entity(keys, outputs=None, solid=None):
    lines = ["entity", "{"]
    lines.append(f'\t"id" "{uid()}"')
    for k, v in keys.items():
        lines.append(f'\t"{k}" "{fmt(v)}"')
    for out in outputs or []:
        lines.append(f'\t"{out[0]}" "{out[1]}"')
    if solid:
        lines.append(solid.rstrip("\n"))
    lines.append("}")
    return "\n".join(lines) + "\n"

def cell_bounds(col, row):
    x0 = (col - COLS // 2) * CELL
    y0 = (row - ROWS // 2) * CELL
    return float(x0), float(y0), float(x0 + CELL), float(y0 + CELL)

def cell_center(col, row):
    x0, y0, x1, y1 = cell_bounds(col, row)
    return ((x0 + x1) / 2.0, (y0 + y1) / 2.0)

def rot_angles(rot):
    return f"0 {int(rot) % 360} 0"

def default_design():
    return {
        "name": "My First Test Chamber",
        "pieces": [
            {"type": "start", "col": 2, "row": 9, "rot": 0},
            {"type": "button", "col": 4, "row": 9, "rot": 0, "link": 4},
            {"type": "cube", "col": 6, "row": 6, "rot": 0},
            {"type": "turret", "col": 11, "row": 4, "rot": 180},
            {"type": "door", "col": 8, "row": 2, "rot": 0, "id": 4},
            {"type": "exit", "col": 14, "row": 2, "rot": 0},
            {"type": "wall", "col": 8, "row": 6, "rot": 0},
            {"type": "wall", "col": 9, "row": 6, "rot": 0},
            {"type": "metal", "col": 10, "row": 7, "rot": 0},
            {"type": "goo", "col": 3, "row": 3, "rot": 0},
            {"type": "light", "col": 4, "row": 3, "rot": 0},
        ],
    }

def generate_vmf(design):
    _UID[0] = 1000
    pieces = design.get("pieces", [])

    head = (
        "versioninfo\n{\n"
        '\t"editorversion" "400"\n\t"editorbuild" "5304"\n'
        '\t"mapversion" "1"\n\t"formatversion" "100"\n\t"prefab" "0"\n}\n'
        "visgroups\n{\n}\n"
        "viewsettings\n{\n\t\"bSnapToGrid\" \"1\"\n\t\"bShowGrid\" \"1\"\n"
        '\t"bShowLogicalGrid" "0"\n\t"nGridSpacing" "16"\n\t"bShow3DGrid" "0"\n}\n'
        "world\n{\n"
        '\t"id" "1"\n\t"mapversion" "1"\n\t"classname" "worldspawn"\n'
        '\t"detailmaterial" "detail/detailsprites"\n\t"detailvbsp" "detail.vbsp"\n'
        '\t"maxpropscreenwidth" "-1"\n\t"skyname" "sky_blank"\n'
    )
    wx0, wy0 = -(COLS // 2) * CELL, -(ROWS // 2) * CELL
    wx1, wy1 = (COLS // 2) * CELL, (ROWS // 2) * CELL

    body = ""
    body += box(10, wx0, wy0, -16, wx1, wy1, FLOOR_Z, MAT_FLOOR)
    body += box(20, wx0, wy0, CEIL_Z, wx1, wy1, CEIL_Z + 16, MAT_CEILING)
    body += box(30, wx0 - WALL_T, wy0 - WALL_T, 0, wx0, wy1 + WALL_T, CEIL_Z, MAT_PANEL)
    body += box(40, wx1, wy0 - WALL_T, 0, wx1 + WALL_T, wy1 + WALL_T, CEIL_Z, MAT_PANEL)
    body += box(50, wx0, wy0 - WALL_T, 0, wx1, wy0, CEIL_Z, MAT_PANEL)
    body += box(60, wx0, wy1, 0, wx1, wy1 + WALL_T, CEIL_Z, MAT_PANEL)

    ents = ""
    for lx, ly in [(-512, -384), (512, -384), (-512, 384), (512, 384)]:
        ents += entity({"classname": "light", "origin": f"{lx} {ly} 224",
                        "_light": "255 255 255 70", "_distance": "0"})

    ids = {}
    for i, p in enumerate(pieces):
        pid = int(p.get("id") or (i + 1))
        ids[pid] = p
        p["_pid"] = pid

    def targets_for(link):
        p = ids.get(int(link)) if link not in (None, "", 0) else None
        if not p:
            return []
        t = p.get("type")
        if t == "door":
            return [f"door_{p['_pid']}_left"]
        if t == "turret":
            return [f"turret_{p['_pid']}"]
        if t == "ball":
            return [f"ball_{p['_pid']}"]
        return []

    def input_for(link):
        p = ids.get(int(link)) if link not in (None, "", 0) else None
        if p and p.get("type") == "door":
            return ("Open", "Close")
        return ("Enable", "Disable")

    def add_door(p, pid, base_name, exit_mode=False):
        """Valve's door_01 pair: two sliding halves + crossed left/right models."""
        nonlocal ents
        col, row = int(p.get("col", 0)), int(p.get("row", 0))
        cx, cy = cell_center(col, row)
        rot = int(p.get("rot", 0)) % 360
        half = 60
        if rot in (0, 180):
            # thin in Y, split along X (Valve's door_right_a00 / door_left_a00)
            a_box = (cx - half, cy - 4, cx, cy + 4, "0 180 0")
            b_box = (cx, cy - 4, cx + half, cy + 4, "0 0 0")
            model_angles = "0 270 0"
        else:
            a_box = (cx - 4, cy - half, cx + 4, cy, "0 270 0")
            b_box = (cx - 4, cy, cx + 4, cy + half, "0 0 0")
            model_angles = "0 0 0"
        base = base_name
        left_name = base + "_left"
        right_name = base + "_right"
        half_names = (left_name, right_name)
        for idx, (ax, ay, bx, by, movedir) in enumerate((a_box, b_box)):
            name = half_names[idx]
            solid = box(100 + pid * 20 + idx * 2, ax, ay, 0, bx, by, 104, MAT_NODRAW)
            # EXACTLY like Valve's door_01: two halves, opposing movedir. Because
            # this VBSP keeps only ONE output per event per entity, ONE output
            # targets the LEFT half and the LEFT half chains to the RIGHT half.
            outs = []
            if name == left_name:
                outs = [("OnOpen", f"{right_name},Open,,0,-1"), ("OnClose", f"{right_name},Close,,0,-1")]
            ents += entity({
                "classname": "func_door", "targetname": name,
                "origin": f"{fmt((ax+bx)/2)} {fmt((ay+by)/2)} 52",
                "movedir": movedir, "speed": "250", "wait": "-1", "lip": "12",
                "noise2": "Doors.FullClose8", "spawnflags": "0",
            }, outs, solid)
        # Valve parents LEFT model to the RIGHT brush and vice versa,
        # both at doorway centre, bottom z=0. (unchanged, proven-correct)
        ents += entity({
            "classname": "prop_dynamic", "parentname": right_name,
            "model": "models/props/door_01_lftdoor_reference.mdl", "targetname": f"{base}_model_a",
            "origin": f"{fmt(cx)} {fmt(cy)} 0", "angles": model_angles,
            "skin": "0", "solid": "6",
        })
        ents += entity({
            "classname": "prop_dynamic", "parentname": left_name,
            "model": "models/props/door_01_rtdoor_reference.mdl", "targetname": f"{base}_model_b",
            "origin": f"{fmt(cx)} {fmt(cy)} 0", "angles": model_angles,
            "skin": "0", "solid": "6",
        })
        ents += entity({
            "classname": "prop_static", "model": "models/props/door_01_frame_reference.mdl",
            "origin": f"{fmt(cx)} {fmt(cy)} 0", "angles": model_angles, "solid": "6",
        })

    starts = [p for p in pieces if p.get("type") == "start"]
    if not starts:
        starts = [{"col": 2, "row": 9, "rot": 0}]
    sp = starts[0]
    sx, sy = cell_center(int(sp.get("col", 2)), int(sp.get("row", 9)))
    ents += entity({"classname": "info_player_start",
                    "origin": f"{fmt(sx)} {fmt(sy)} 16",
                    "angles": rot_angles(sp.get("rot", 0))})
    ents += entity({
        "classname": "weapon_portalgun", "targetname": "ppm_gun",
        "origin": f"{fmt(sx)} {fmt(sy)} 16", "angles": rot_angles(sp.get("rot", 0)),
        "CanFirePortal1": "1", "CanFirePortal2": "1",
    })
    ents += entity({"classname": "point_template", "targetname": "ppm_gun_template",
                    "Template01": "ppm_gun"})
    ents += entity({"classname": "logic_auto",
                    "OnNewGame": "ppm_gun_template,ForceSpawn,,0,-1"})

    for p in pieces:
        t = p.get("type")
        col, row = int(p.get("col", 0)), int(p.get("row", 0))
        pid = p["_pid"]
        x0, y0, x1, y1 = cell_bounds(col, row)
        cx, cy = cell_center(col, row)

        if t in ("wall", "metal", "panel"):
            mat = MAT_METAL if t == "metal" else MAT_PANEL
            body += box(100 + pid * 10, x0, y0, 0, x1, y1, CEIL_Z, mat)

        elif t == "goo":
            b = box(100 + pid * 10, x0 + 8, y0 + 8, 0, x1 - 8, y1 - 8, 96, MAT_NODRAW)
            ents += entity({"classname": "trigger_portal_cleanser",
                            "targetname": f"goo_{pid}", "StartDisabled": "0",
                            "spawnflags": "65"}, solid=b)

        elif t == "detector":
            b = box(100 + pid * 10, x0 + 8, y0 + 8, 0, x1 - 8, y1 - 8, CEIL_Z - 8, MAT_NODRAW)
            op, cl = input_for(p.get("link"))
            outs = []
            for tg in targets_for(p.get("link")):
                outs.append(("OnStartTouchPortal1", f"{tg},{op},,0,-1"))
                outs.append(("OnStartTouchPortal2", f"{tg},{op},,0,-1"))
            ents += entity({"classname": "func_portal_detector",
                            "targetname": f"det_{pid}"}, outs, b)

        elif t == "button":
            # Base + moving top + pad + trigger, matching Valve's pedestal button.
            ents += entity({
                "classname": "prop_static",
                "model": "models/props/button_base_reference.mdl",
                "origin": f"{fmt(cx)} {fmt(cy)} 0", "angles": "0 270 0", "solid": "0",
            })
            pad = box(100 + pid * 20, cx - 24, cy - 24, 0, cx + 24, cy + 24, 8, MAT_NODRAW)
            ents += entity({
                "classname": "prop_dynamic", "targetname": f"btn_{pid}_top",
                "parentname": f"btn_{pid}_pad", "model": "models/props/button_top_reference.mdl",
                "origin": f"{fmt(cx)} {fmt(cy)} 2", "angles": "0 270 0",
                "skin": "0", "solid": "6", "SetBodyGroup": "0",
                "MinAnimTime": "5", "MaxAnimTime": "10",
            })
            trig = box(100 + pid * 20 + 1, cx - 24, cy - 24, 8,
                       cx + 24, cy + 24, 24, MAT_NODRAW)
            op, cl = input_for(p.get("link"))
            origin = f"{fmt(cx)} {fmt(cy)} 16"
            # one output per event: pad mirrors press, pad chains to target
            outs = [("OnStartTouch", f"btn_{pid}_pad,Open,,0,-1"),
                    ("OnEndTouch", f"btn_{pid}_pad,Close,,0,-1"),
                    ("OnEndTouchAll", f"btn_{pid}_pad,Close,,0,-1")]
            ents += entity({
                "classname": "trigger_multiple", "targetname": f"btn_{pid}_trig",
                "origin": origin, "StartDisabled": "0", "spawnflags": "8", "wait": "0",
            }, outs, trig)
            tg = targets_for(p.get("link"))
            pad_outs = []
            if tg:
                primary = tg[0]
                pad_outs = [("OnOpen", f"{primary},{op},,0,-1"),
                            ("OnClose", f"{primary},{cl},,0,-1")]
            ents += entity({
                "classname": "func_door", "targetname": f"btn_{pid}_pad",
                "origin": origin, "movedir": "90 0 0", "speed": "25", "wait": "-1", "lip": "0",
            }, pad_outs, pad)

        elif t == "door":
            add_door(p, pid, f"door_{pid}")

        elif t == "exit":
            add_door(p, pid, "exit_door", exit_mode=True)
            rot = int(p.get("rot", 0)) % 360
            off = {0: (-1, 0), 90: (0, -1), 180: (1, 0), 270: (0, 1)}.get(rot, (-1, 0))
            tc, tr = col + off[0], row + off[1]
            if not (0 <= tc < COLS and 0 <= tr < ROWS):
                tc, tr = col, row
            tx0, ty0, tx1, ty1 = cell_bounds(tc, tr)
            tb = box(100 + pid * 20 + 2, tx0 + 8, ty0 + 8, 0, tx1 - 8, ty1 - 8, 96, MAT_NODRAW)
            ents += entity({"classname": "trigger_multiple", "targetname": "exit_trig",
                            "spawnflags": "1"},
                           [("OnTrigger", "exit_door,Open,,0,-1"),
                            ("OnTrigger", "exit_cmd,Command,disconnect,1,-1")], tb)
            ents += entity({"classname": "point_clientcommand", "targetname": "exit_cmd"})

        elif t == "fizzler":
            # Portal 1 "Material Emancipation Grill": invisible cleanser trigger
            # + 'portal_cleanser' particle field. Fuses portals, dissolves cubes.
            rot = int(p.get("rot", 0)) % 360
            # particles + models now inherit the piece's rotation (not a constant)
            field_angles = f"0 {(270 + rot) % 360} 0"
            if rot in (0, 180):
                tb = box(100 + pid * 10, x0 + 8, cy - 8, 8, x1 - 8, cy + 8, CEIL_Z - 8, MAT_NODRAW)
            else:
                tb = box(100 + pid * 10, cx - 8, y0 + 8, 8, cx + 8, y1 - 8, CEIL_Z - 8, MAT_NODRAW)
            ents += entity({"classname": "trigger_portal_cleanser",
                            "targetname": f"fizzler_{pid}", "StartDisabled": "0",
                            "spawnflags": "65", "origin": f"{fmt(cx)} {fmt(cy)} 64",
                            "lightingorigin": f"fizzler_light_{pid}"}, solid=tb)
            ents += entity({"classname": "info_lighting_relative",
                            "targetname": f"fizzler_light_{pid}",
                            "origin": f"{fmt(cx)} {fmt(cy)} 64"})
            # Valve's Emancipation Grid = TWO models, one at each end, facing each other.
            if rot in (0, 180):
                pa = f"{fmt(x0)} {fmt(cy)} 64"; pb = f"{fmt(x1)} {fmt(cy)} 64"
                a_ang = field_angles; b_ang = f"0 {(int(field_angles.split()[1]) + 180) % 360} 0"
            else:
                pa = f"{fmt(cx)} {fmt(y0)} 64"; pb = f"{fmt(cx)} {fmt(y1)} 64"
                a_ang = field_angles; b_ang = f"0 {(int(field_angles.split()[1]) + 180) % 360} 0"
            ents += entity({"classname": "prop_dynamic",
                            "model": "models/props/portal_cleanser_1.mdl",
                            "origin": pa, "angles": a_ang, "solid": "0", "targetname": f"fizzler_{pid}_a"})
            ents += entity({"classname": "prop_dynamic",
                            "model": "models/props/portal_cleanser_1.mdl",
                            "origin": pb, "angles": b_ang, "solid": "0", "targetname": f"fizzler_{pid}_b"})


        elif t == "cube":
            # spawnflags 256 = "Generate output on +USE" -> grabbable in Portal.
            ents += entity({
                "classname": "prop_physics", "targetname": "box",
                "model": "models/props/metal_box.mdl",
                "origin": f"{fmt(cx)} {fmt(cy)} 40", "angles": rot_angles(p.get("rot", 0)),
                "spawnflags": "256", "skin": "0", "physdamagescale": "0.1",
                "massScale": "0", "inertiaScale": "1.0", "fadescale": "1",
                "fademindist": "-1", "fademaxdist": "0", "damagetoenablemotion": "0",
                "forcetoenablemotion": "0", "pressuredelay": "0",
            })

        elif t == "turret":
            ents += entity({
                "classname": "npc_portal_turret_floor", "targetname": f"turret_{pid}",
                "origin": f"{fmt(cx)} {fmt(cy)} 8", "angles": rot_angles(p.get("rot", 0)),
            })

        elif t == "ball":
            ents += entity({
                "classname": "point_energy_ball_launcher", "targetname": f"ball_{pid}",
                "origin": f"{fmt(cx)} {fmt(cy)} 48", "angles": rot_angles(p.get("rot", 0)),
                "balltype": "Combine Energy Ball 1", "ballcount": "1",
                "ballrespawntime": "2", "ballradius": "12", "BallLifetime": "16",
                "minspeed": "200", "maxspeed": "200",
            })

        elif t == "light":
            ents += entity({
                "classname": "light", "origin": f"{fmt(cx)} {fmt(cy)} 220",
                "_light": "255 255 255 120", "_distance": "0",
            })

    return head + body + "}\n" + ents

class BuildResult:
    def __init__(self, ok, log="", error=""):
        self.ok, self.log, self.error = ok, log, error

def _run(cmd):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=180)
        return p.stdout + p.stderr
    except Exception as e:
        return f"ERROR: {e}\n"

def build(design, mapname="ppm_test", launch=True):
    MAPS.mkdir(parents=True, exist_ok=True)
    GAME_MAPS.mkdir(parents=True, exist_ok=True)
    vmf = MAPS / f"{mapname}.vmf"
    bsp = MAPS / f"{mapname}.bsp"
    for ext in (".bsp", ".prt", ".log", ".lin"):
        f = MAPS / f"{mapname}{ext}"
        if f.exists():
            f.unlink()
    vmf.write_text(generate_vmf(design), encoding="utf-8")
    logs = []
    for tool in ("vbsp.exe", "vvis.exe", "vrad.exe"):
        out = _run([str(BIN / tool), "-game", str(GAME), str(vmf)])
        logs.append(f"--- {tool} ---\n{out}")
        if tool == "vbsp.exe" and not bsp.exists():
            return BuildResult(False, "\n".join(logs), "VBSP did not produce a BSP")
    if not bsp.exists():
        return BuildResult(False, "\n".join(logs), "No compiled BSP")
    shutil.copy2(bsp, GAME_MAPS / f"{mapname}.bsp")
    if launch:
        subprocess.Popen([str(PORTAL / "hl2.exe"), "-game", "portal",
                          "+map", mapname, "-window", "-w", "1024", "-h", "768", "-novid"],
                         cwd=str(PORTAL))
        logs.append("--- launch ---\nLaunched Portal with +map " + mapname + "\n")
    return BuildResult(True, "\n".join(logs))



def compile_vmf(vmf_path, mapname="ppm_test", launch=True):
    """Run vbsp/vvis/vrad on an arbitrary VMF (e.g. a Hammer-edited file)."""
    MAPS.mkdir(parents=True, exist_ok=True); GAME_MAPS.mkdir(parents=True, exist_ok=True)
    vmf = MAPS / f"{mapname}.vmf"; bsp = MAPS / f"{mapname}.bsp"
    src = Path(vmf_path)
    if src.resolve() != vmf.resolve():
        shutil.copy2(src, vmf)
    for ext in (".bsp", ".prt", ".log", ".lin"):
        f = MAPS / f"{mapname}{ext}"
        if f.exists(): f.unlink()
    logs = []
    for tool in ("vbsp.exe", "vvis.exe", "vrad.exe"):
        out = _run([str(BIN / tool), "-game", str(GAME), str(vmf)])
        logs.append(f"--- {tool} ---\n{out}")
        if tool == "vbsp.exe" and not bsp.exists():
            return BuildResult(False, "\n".join(logs), "VBSP did not produce a BSP")
    if not bsp.exists():
        return BuildResult(False, "\n".join(logs), "No compiled BSP")
    shutil.copy2(bsp, GAME_MAPS / f"{mapname}.bsp")
    if launch:
        subprocess.Popen([str(PORTAL / "hl2.exe"), "-game", "portal",
                          "+map", mapname, "-window", "-w", "1024", "-h", "768", "-novid"],
                         cwd=str(PORTAL))
        logs.append("--- launch ---\nLaunched Portal with +map " + mapname + "\n")
    return BuildResult(True, "\n".join(logs))

def list_designs():
    DESIGNS.mkdir(parents=True, exist_ok=True)
    return sorted(p.stem for p in DESIGNS.glob("*.json"))

def save_design(name, design):
    DESIGNS.mkdir(parents=True, exist_ok=True)
    safe = "".join(c if c.isalnum() or c in " -_" else "_" for c in name).strip() or "untitled"
    (DESIGNS / f"{safe}.json").write_text(json.dumps(design, indent=2), encoding="utf-8")
    return safe

def load_design(name):
    safe = "".join(c if c.isalnum() or c in " -_" else "_" for c in name).strip()
    path = DESIGNS / f"{safe}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "build":
        src = sys.argv[2] if len(sys.argv) > 2 else None
        d = json.loads(Path(src).read_text(encoding="utf-8")) if src else default_design()
        r = build(d)
        print(r.log)
        print("OK" if r.ok else "FAILED: " + r.error)
    else:
        print(json.dumps(default_design(), indent=2))

# ---------------------------------------------------------------- VMF reader
def _vmf_parse_tokens(text):
    toks, i, n = [], 0, len(text)
    while i < n:
        ch = text[i]
        if ch.isspace(): i += 1; continue
        if ch == '/' and i + 1 < n and text[i + 1] == '/':
            while i < n and text[i] != '\n': i += 1
            continue
        if ch == '"':
            j = text.index('"', i + 1); toks.append(text[i + 1:j]); i = j + 1; continue
        if ch in '{}': toks.append(ch); i += 1; continue
        j = i
        while j < n and not text[j].isspace() and text[j] not in '{}"': j += 1
        toks.append(text[i:j]); i = j
    return toks

def _vmf_block(toks, pos):
    """toks[pos] == '{'; return (dict, next_pos). keyvalues + nested blocks."""
    obj = {}; pos += 1
    while pos < len(toks) and toks[pos] != '}':
        key = toks[pos]; nxt = toks[pos + 1] if pos + 1 < len(toks) else None
        if nxt == '{':
            block, pos = _vmf_block(toks, pos + 1)
            obj.setdefault(key, []).append(block)
        elif key == '{':
            block, pos = _vmf_block(toks, pos); obj.setdefault('_blocks', []).append(block)
        else:
            obj[key] = nxt; pos += 2
            continue
        pos += 0
    return obj, pos + 1

def parse_vmf(text):
    """Minimal VMF reader built on Hammer's CChunkFile engine (chunkfile.py).

    Returns {'world': {...}, 'entities': [...], 'raw': text}. Repeated keys
    and repeated chunk names are preserved as lists, exactly like CChunkFile.
    """
    from chunkfile import CChunkFile

    def parse_chunk(cf):
        obj = {}
        while True:
            result, name, value, ctype = cf.read_next()
            if result == "ok":
                if ctype == "chunk":
                    obj.setdefault(name, []).append(parse_chunk(cf))
                else:
                    obj[name] = value  # last wins (string); Hammer keeps dup keys
                    obj.setdefault("__" + name + "_all", []).append(value)
            elif result == "end_of_chunk":
                break
            else:
                break
        return obj

    cf = CChunkFile().open_text(text)
    root = {}
    while True:
        result, name, value, ctype = cf.read_next()
        if result == "ok":
            if ctype == "chunk":
                root.setdefault(name, []).append(parse_chunk(cf))
            else:
                root[name] = value
        elif result in ("eof", "unexpected_eof", "unexpected_symbol"):
            break
    world = (root.get("world") or [{}])[0]
    ents = root.get("entity", []) or []
    return {"world": world, "entities": ents, "raw": text}

def vmf_origin(s):
    try:
        return tuple(float(x) for x in str(s).split()) if s else (0.0, 0.0, 0.0)
    except ValueError:
        return (0.0, 0.0, 0.0)

def vmf_to_pieces(vmf_text):
    """Convert a Hammer VMF into our piece list (best-effort, grid-inferred)."""
    parsed = parse_vmf(vmf_text)
    pieces = []
    src = [s for s in (parsed['world'].get('solid', []) or []) if isinstance(s, dict)]
    src += [s for e in parsed['entities'] if isinstance(e, dict) for s in (e.get('solid', []) or []) if isinstance(s, dict)]
    for s in src:
        sides = s.get('side', []) or []
        if not sides: continue
        xs, ys, zs = [], [], []
        for side in sides:
            plane = side.get('plane', '')
            for trip in plane.replace('(', ' ').replace(')', ' ').split(') ('):
                pass
            nums = [float(v) for v in plane.replace('(', '').replace(')', '').replace('  ', ' ').split() if _isnum(v)]
            for k in range(0, len(nums) - 2, 3):
                xs.append(nums[k]); ys.append(nums[k + 1]); zs.append(nums[k + 2])
        if not xs: continue
        x0, x1 = min(xs), max(xs); y0, y1 = min(ys), max(ys); z1 = max(zs)
        col = int(round(((x0 + x1) / 2 + (COLS // 2) * CELL) / CELL)) - COLS // 2
        row = int(round(((y0 + y1) / 2 + (ROWS // 2) * CELL) / CELL)) - ROWS // 2
        col = max(0, min(COLS - 1, col)); row = max(0, min(ROWS - 1, row))
        # tall thin solid on a cell = wall/metal; full cell top = wall
        is_wall = (x1 - x0) <= CELL + 1 and (y1 - y0) <= CELL + 1 and z1 >= CEIL_Z - 1
        if is_wall:
            pieces.append({"type": "wall", "col": col, "row": row, "rot": 0})
    for e in parsed['entities']:
        cls = e.get('classname', '')
        ox, oy, oz = vmf_origin(e.get('origin', '0 0 0'))
        col = int(round((ox + (COLS // 2) * CELL) / CELL)) - COLS // 2
        row = int(round((oy + (ROWS // 2) * CELL) / CELL)) - ROWS // 2
        col = max(0, min(COLS - 1, col)); row = max(0, min(ROWS - 1, row))
        ang = e.get('angles', '0 0 0').split()
        yaw = float(ang[1]) if len(ang) >= 2 and _isnum(ang[1]) else 0.0
        rot = int(round(yaw / 90.0)) * 90 % 360
        tn = e.get('targetname', '')
        if cls in ('prop_dynamic', 'prop_static', 'prop_physics'):
            model = (e.get('model', '') or '').lower()
            typ = None
            if 'metal_box' in model or 'cube' in model: typ = 'cube'
            elif 'button' in model: typ = None  # button handled via func_door pad; skip dup
            elif 'door_01' in model: typ = None
            elif 'portal_cleanser' in model: typ = None
            if typ:
                pieces.append({"type": typ, "col": col, "row": row, "rot": rot})
        elif cls == 'func_door' and (e.get('targetname', '').endswith('_left') or e.get('targetname', '').endswith('_a')):
            if not tn.startswith('btn_') and not tn.startswith('exit') and not tn.startswith('door_') or tn.startswith('door_'):
                if not tn.startswith('btn_'):
                    pieces.append({"type": "door", "col": col, "row": row, "rot": rot, "id": tn})
        elif cls == 'trigger_portal_cleanser':
            pieces.append({"type": "fizzler", "col": col, "row": row, "rot": rot})
        elif cls == 'info_player_start':
            pieces.append({"type": "start", "col": col, "row": row, "rot": rot})
    return pieces

def _isnum(s):
    try: float(s); return True
    except (TypeError, ValueError): return False
