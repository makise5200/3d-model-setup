#!/usr/bin/env python3
"""Bake the walkable grid (src/game/sim/roomGrid.json) from the room model.

A cell is blocked when the model has geometry between ankle and head height
above it, or when it cannot be reached from the spawn point.

    python3 scripts/bake_room_grid.py <room.glb> --spawn 0.4,-0.5
    python3 scripts/bake_room_grid.py store.glb --spawn=-3.7,3.35 --floor 0.103 --out src/game/sim/storeGrid.json

The grid is in the model's own units (ROOM_SCALE = 1); needs numpy.
"""
import argparse, json, struct, sys
from collections import deque
import numpy as np

CELL = 0.05
MARGIN = 0.15
ANKLE, HEAD = 0.1, 1.7
CTYPE = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def load(path):
    b = open(path, "rb").read()
    assert b[:4] == b"glTF", "not a GLB"
    jl = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20 : 20 + jl])
    assert "KHR_draco_mesh_compression" not in j.get("extensionsUsed", []) and \
        "EXT_meshopt_compression" not in j.get("extensionsUsed", []), "bake from the uncompressed model"
    bl = struct.unpack("<I", b[20 + jl : 24 + jl])[0]
    return j, b[28 + jl : 28 + jl + bl]


def accessor(j, bin_, i):
    a = j["accessors"][i]
    bv = j["bufferViews"][a["bufferView"]]
    n = NCOMP[a["type"]]
    dt = np.dtype(CTYPE[a["componentType"]])
    off = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    stride = bv.get("byteStride") or dt.itemsize * n
    raw = np.frombuffer(bin_, np.uint8, count=stride * (a["count"] - 1) + dt.itemsize * n, offset=off)
    idx = np.arange(a["count"])[:, None] * stride + np.arange(dt.itemsize * n)[None, :]
    return raw[idx].copy().view(dt).reshape(a["count"], n)


def local_matrix(n):
    if "matrix" in n:
        return np.array(n["matrix"], float).reshape(4, 4).T
    m = np.eye(4)
    x, y, z, w = n.get("rotation", [0, 0, 0, 1])
    r = np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])
    m[:3, :3] = r * np.array(n.get("scale", [1, 1, 1]), float)[None, :]
    m[:3, 3] = n.get("translation", [0, 0, 0])
    return m


def triangles(j, bin_):
    out = []

    def walk(i, parent):
        n = j["nodes"][i]
        m = parent @ local_matrix(n)
        if "mesh" in n:
            for pr in j["meshes"][n["mesh"]]["primitives"]:
                if pr.get("mode", 4) != 4:
                    continue
                pos = accessor(j, bin_, pr["attributes"]["POSITION"]).astype(float)
                pos = pos @ m[:3, :3].T + m[:3, 3]
                idx = accessor(j, bin_, pr["indices"]).ravel() if "indices" in pr else np.arange(len(pos))
                out.append(pos[idx].reshape(-1, 3, 3))
        for c in n.get("children", []):
            walk(c, m)

    for root in j["scenes"][j.get("scene", 0)]["nodes"]:
        walk(root, np.eye(4))
    return np.concatenate(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("glb")
    ap.add_argument("--spawn", required=True, help="x,z of the spawn point")
    ap.add_argument("--out", default="src/game/sim/roomGrid.json")
    ap.add_argument("--inside", help="x0,x1,z0,z1: block everything outside this box, for a room with open doorways")
    ap.add_argument("--floor", type=float, default=0.0, help="height of the room's floor in the model, when it is not at 0")
    a = ap.parse_args()
    ankle, head = ANKLE + a.floor, HEAD + a.floor
    sx, sz = (float(v) for v in a.spawn.split(","))

    tris = triangles(*load(a.glb))
    lo, hi = tris.reshape(-1, 3).min(0), tris.reshape(-1, 3).max(0)
    min_x = round(lo[0] - MARGIN, 2)
    min_z = round(lo[2] - MARGIN, 2)
    w = int(np.ceil((hi[0] + MARGIN - min_x) / CELL))
    h = int(np.ceil((hi[2] + MARGIN - min_z) / CELL))
    grid = np.zeros((h, w), bool)

    step = CELL / 3
    for t in tris:
        if t[:, 1].max() < ankle or t[:, 1].min() > head:
            continue
        e = max(np.linalg.norm(t[1] - t[0]), np.linalg.norm(t[2] - t[0]), np.linalg.norm(t[2] - t[1]))
        n = int(np.ceil(e / step)) + 1
        u, v = np.meshgrid(np.linspace(0, 1, n + 1), np.linspace(0, 1, n + 1))
        keep = u + v <= 1 + 1e-9
        u, v = u[keep], v[keep]
        p = t[0] + u[:, None] * (t[1] - t[0]) + v[:, None] * (t[2] - t[0])
        p = p[(p[:, 1] >= ankle) & (p[:, 1] <= head)]
        cx = np.floor((p[:, 0] - min_x) / CELL).astype(int).clip(0, w - 1)
        cz = np.floor((p[:, 2] - min_z) / CELL).astype(int).clip(0, h - 1)
        grid[cz, cx] = True

    if a.inside:
        x0, x1, z0, z1 = (float(v) for v in a.inside.split(","))
        xs = min_x + (np.arange(w) + 0.5) * CELL
        zs = min_z + (np.arange(h) + 0.5) * CELL
        grid[:, (xs < x0) | (xs > x1)] = True
        grid[(zs < z0) | (zs > z1), :] = True

    # Anything the player cannot reach from the spawn point is blocked too.
    start = (int((sz - min_z) // CELL), int((sx - min_x) // CELL))
    if grid[start]:
        sys.exit("the spawn point is inside something")
    seen = np.zeros_like(grid)
    seen[start] = True
    q = deque([start])
    while q:
        z, x = q.popleft()
        for dz, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nz, nx = z + dz, x + dx
            if 0 <= nz < h and 0 <= nx < w and not grid[nz, nx] and not seen[nz, nx]:
                seen[nz, nx] = True
                q.append((nz, nx))
    if seen[0].any() or seen[-1].any() or seen[:, 0].any() or seen[:, -1].any():
        sys.exit("the room leaks: the walkable area reaches the edge of the grid")
    grid = ~seen

    rows = ["".join("1" if c else "0" for c in r) for r in grid]
    json.dump({"cell": CELL, "minX": float(min_x), "minZ": float(min_z), "w": w, "h": h, "rows": rows},
              open(a.out, "w"), separators=(",", ":"))
    print(f"{w}x{h} cells, {int(seen.sum())} walkable, bounds x {lo[0]:.2f}..{hi[0]:.2f} y {lo[1]:.2f}..{hi[1]:.2f} z {lo[2]:.2f}..{hi[2]:.2f}")
    for r in rows[::2]:
        print(r[::2].replace("1", "#").replace("0", "."))


main()
