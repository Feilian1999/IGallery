"""The main hall's props, in three.js coordinates (y up, +z toward the viewer)."""
import math
import random

import bmesh
import bpy
from mathutils import Vector, noise

import materials as M
from lib import G, Nodes, add_quads, bake_set, bevel, box, lathe, link, plain_material, srgb, transform, tube


def join(name, objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.object.join()
    objects[0].name = name
    objects[0].data.name = name
    return objects[0]


# --- picture frame -------------------------------------------------------------------------
# A moulding in (u, v): u runs out from the edge of the opening, v toward the
# viewer; the painting's mat sits at v = 0.011. The beads and the torus are
# gilded and carry a tiling ornament; the rest takes the theme's color.

FRAME_WIDTH = 0.09
FRAME_BACK = -0.055
# one repeat of the gilded ornament along the moulding, in meters
FRAME_TILE = 0.06


def arc(cx, cy, r, a0, a1, steps):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * t / steps)),
             cy + r * math.sin(math.radians(a0 + (a1 - a0) * t / steps))) for t in range(steps + 1)]


def frame_runs():
    """The profile as runs: (part, points, v range in the gilt texture)."""
    bead = [(0.0, 0.02)] + arc(0.006, 0.020, 0.006, 180, 0, 10)[1:] + [(0.0135, 0.0105), (0.015, 0.008)]
    torus = arc(0.063, 0.030, 0.010, 180, 0, 14)
    return [
        ("body", [(0.0, FRAME_BACK), (0.0, 0.02)], None),
        ("gilt", bead, (0.56, 1.0)),
        ("body", [(0.015, 0.008), (0.031, 0.008)] + arc(0.031, 0.030, 0.022, -90, 0, 12)[1:], None),
        ("gilt", torus, (0.0, 0.5)),
        ("body", [(0.073, 0.030), (0.0745, 0.024)] + arc(0.077, 0.012, 0.010, 100, 0, 6) + [(0.0875, 0.006), (FRAME_WIDTH, 0.002), (FRAME_WIDTH, FRAME_BACK), (0.0, FRAME_BACK)], None),
    ]


def run_v(points, v_range):
    """Texture v for each point of a run, by arc length."""
    lengths = [0.0]
    for a, b in zip(points, points[1:]):
        lengths.append(lengths[-1] + math.dist(a, b))
    lo, hi = v_range
    return [lo + (hi - lo) * d / lengths[-1] for d in lengths]


def moulding(bm, uv_layer, points, vs, kind, length=1.0):
    """One run of the profile, either straight along x (kind="edge", from -0.5
    to 0.5) or mitred round the top right corner of the opening (kind="corner")."""
    if kind == "edge":
        rings = [[bm.verts.new(G(x, u, v)) for u, v in points] for x in (-0.5, 0.5)]
        for i in range(len(points) - 1):
            face = bm.faces.new([rings[0][i], rings[0][i + 1], rings[1][i + 1], rings[1][i]])
            if uv_layer is not None:
                for loop, (s, k) in zip(face.loops, ((0, i), (0, i + 1), (1, i + 1), (1, i))):
                    loop[uv_layer].uv = (s, vs[k])
        return
    # mitred corner: the top rail (u = y) and the side rail (u = x) meet on the diagonal
    top = [bm.verts.new(G(0, u, v)) for u, v in points]
    diagonal = [bm.verts.new(G(u, u, v)) for u, v in points]
    side = [bm.verts.new(G(u, 0, v)) for u, v in points]
    for a, b in ((top, diagonal), (diagonal, side)):
        for i in range(len(points) - 1):
            quad = [a[i], a[i + 1], b[i + 1], b[i]]
            unique = [v for k, v in enumerate(quad) if v not in quad[:k]]
            if len(unique) < 3:
                continue
            face = bm.faces.new(unique)
            if uv_layer is not None:
                for loop in face.loops:
                    co = loop.vert.co
                    x, y = co.x, co.z
                    along = x if a is top else y
                    loop[uv_layer].uv = (along / FRAME_TILE, 0.0)


def build_frame():
    runs = frame_runs()
    results = {}
    for kind in ("edge", "corner"):
        body, gilt = bmesh.new(), bmesh.new()
        gilt_uv = gilt.loops.layers.uv.new("UVMap")
        for part, points, v_range in runs:
            if part == "body":
                moulding(body, None, points, None, kind)
            else:
                vs = run_v(points, v_range)
                start = len(gilt.faces)
                moulding(gilt, gilt_uv, points, vs, kind)
                if kind == "corner":
                    # the corner's v comes from the profile point each vertex was made from
                    lookup = {(round(u, 9), round(v, 9)): vv for (u, v), vv in zip(points, vs)}
                    gilt.faces.ensure_lookup_table()
                    for face in list(gilt.faces)[start:]:
                        for loop in face.loops:
                            co = loop.vert.co
                            x, y, depth = co.x, co.z, -co.y
                            u = max(x, y)
                            loop[gilt_uv].uv = (loop[gilt_uv].uv.x, lookup.get((round(u, 9), round(depth, 9)), 0.75))
        if kind == "corner":
            corner_ornament(gilt, gilt_uv)
        results[kind] = (body, gilt)
    body_mat = plain_material("FrameBodyMat", srgb("#ffffff"), 0.4, 0.1)
    edge_body = link("FrameEdgeBody", results["edge"][0], body_mat, smooth_angle=50, recalc=False)
    corner_body = link("FrameCornerBody", results["corner"][0], body_mat, smooth_angle=50, recalc=False)
    orient([edge_body, corner_body])
    gilt_mat = gilt_tile_material()
    edge_gilt = link("FrameEdgeGilt", results["edge"][1], gilt_mat, smooth_angle=50, recalc=False, merge=False)
    corner_gilt = link("FrameCornerGilt", results["corner"][1], gilt_mat, smooth_angle=50, recalc=False, merge=False)
    orient([edge_gilt, corner_gilt])
    bake_gilt_tile(gilt_mat, [edge_gilt, corner_gilt])
    return [edge_body, corner_body, edge_gilt, corner_gilt]


def orient(objects):
    """Points each piece's faces toward the viewer side of its profile (the
    open moulding shells are wound consistently; flip the lot if needed)."""
    for obj in objects:
        mesh = obj.data
        mesh.update()
        facing = sum(p.normal.dot(Vector((0, -1, 0))) * p.area for p in mesh.polygons)
        outward = sum((p.center - Vector((0, 0.02, 0))).dot(p.normal) * p.area for p in mesh.polygons)
        if outward < 0:
            bm = bmesh.new()
            bm.from_mesh(mesh)
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
            bm.to_mesh(mesh)
            bm.free()


def corner_ornament(bm, uv_layer):
    """A small carved palmette sitting on the torus at the mitre."""
    base = Vector((0.063, 0.063, 0.036))
    diagonal = Vector((1, 1, 0)).normalized()
    across = Vector((-1, 1, 0)).normalized()
    start = len(bm.verts)
    for k, spread in enumerate((-0.9, -0.45, 0.0, 0.45, 0.9)):
        direction = (diagonal * math.cos(spread) + across * math.sin(spread)).normalized()
        length = 0.026 if k == 2 else 0.02 - 0.003 * abs(k - 2)
        points = []
        for t in [i / 6 for i in range(7)]:
            p = base + direction * length * t
            p.z += 0.008 * math.sin(math.pi * t) + 0.004 * t * t
            points.append(p)
        radii = [0.0035 + 0.003 * math.sin(math.pi * min(1, t * 1.2)) for t in [i / 6 for i in range(7)]]
        tube(bm, [(p.x, p.y, p.z) for p in points], radii, sides=6)
    lathe(bm, [(0.0, 0.05), (0.007, 0.049), (0.009, 0.044), (0.008, 0.036)], 12, axis="z", center=(0.063, 0.063, 0))
    for vert in list(bm.verts)[start:]:
        for loop in vert.link_loops:
            loop[uv_layer].uv = (0.5, 0.78)


def gilt_tile_material():
    """Gold leaf with the ornament as relief: a ribbon twisted round the torus
    (v 0..0.5) and a row of pearls on the sight-edge bead (v 0.56..1), both in
    the texture's own (u, v) so they tile along the moulding."""
    n = Nodes("GiltSrc")
    uv = n.coords(1.0, uv=True)
    sep = n.new("ShaderNodeSeparateXYZ")
    n.tree.links.new(uv, sep.inputs[0])
    u, v = sep.outputs["X"], sep.outputs["Y"]
    torus = n.ramp(v, 0.52, 0.48)
    # ribbon: diagonal ridges, two per tile, with a groove between turns
    twist = n.math("FRACT", n.math("ADD", n.math("MULTIPLY", u, 2.0), n.math("MULTIPLY", v, 1.6)))
    ribbon = n.math("SINE", n.math("MULTIPLY", twist, math.pi))
    ribbon = n.math("POWER", ribbon, 0.6)
    # pearls: three per tile, each a dome
    cell = n.math("SUBTRACT", n.math("FRACT", n.math("MULTIPLY", u, 3.0)), 0.5)
    across = n.math("SUBTRACT", n.math("DIVIDE", n.math("SUBTRACT", v, 0.56), 0.44), 0.5)
    dist = n.math("ADD", n.math("MULTIPLY", cell, cell), n.math("MULTIPLY", n.math("MULTIPLY", across, across), 0.35))
    pearl = n.math("SQRT", n.math("MAXIMUM", 0.0, n.math("SUBTRACT", 0.2, dist)))
    pearl = n.math("MULTIPLY", pearl, 2.2)
    height = n.mixf(pearl, ribbon, torus)
    # antiqued gilding: brown in the recesses, bright on the high points
    leaf = n.mix(srgb("#b08a3a"), srgb("#f0cf78"), n.noise(n.coords(40.0, uv=True), 6.0, 4.0))
    color = n.mix(srgb("#4a3418"), leaf, n.ramp(height, 0.05, 0.45))
    rough = n.mixf(0.7, 0.25, n.ramp(height, 0.05, 0.5))
    metal = n.ramp(height, 0.02, 0.3)
    return n.finish(color, rough, metal, n.bump(height, 1.0, 0.0025))


def bake_gilt_tile(material, users):
    """Bakes one tile of the ornament on a flat strip, then gives the strip's
    textures to the frame pieces."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    rows = 64
    grid = [[bm.verts.new(G(FRAME_TILE * i / rows, 0.0, 0.0) + Vector((0, 0, 0.03 * j / rows))) for j in range(rows + 1)] for i in range(rows + 1)]
    for i in range(rows):
        for j in range(rows):
            face = bm.faces.new([grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]])
            for loop, (a, b) in zip(face.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                loop[uv_layer].uv = (a / rows, b / rows)
    strip = link("_gilt_tile", bm, material, recalc=False)
    baked = bake_set("FrameGilt", [strip], (512, 512), ao_strength=0.0, ground=False, unwrap_first=False)
    for obj in users:
        obj.data.materials.clear()
        obj.data.materials.append(baked)
    bpy.data.objects.remove(strip)


# --- museum bench --------------------------------------------------------------------------

BENCH = {"length": 2.2, "depth": 0.55, "height": 0.46, "seat": 0.34}


def rounded_box(bm, half, radius, step):
    """A box with rounded edges, finely gridded so its top can be shaped."""
    hx, hy, hz = half
    verts = {}
    nx, ny, nz = (max(2, int(2 * h / step)) for h in half)
    inner = (hx - radius, hy - radius, hz - radius)

    def point(x, y, z):
        q = (max(-inner[0], min(inner[0], x)), max(-inner[1], min(inner[1], y)), max(-inner[2], min(inner[2], z)))
        d = Vector((x - q[0], y - q[1], z - q[2]))
        if d.length < 1e-9:
            return Vector(q)
        return Vector(q) + d.normalized() * radius

    faces = []
    # six faces as grids on the cube of half sizes, then rounded
    for axis in range(3):
        for sign in (-1, 1):
            a, b = [i for i in range(3) if i != axis]
            na, nb = (nx, ny, nz)[a], (nx, ny, nz)[b]
            grid = []
            for i in range(na + 1):
                row = []
                for j in range(nb + 1):
                    c = [0.0, 0.0, 0.0]
                    c[axis] = sign * half[axis]
                    c[a] = -half[a] + 2 * half[a] * i / na
                    c[b] = -half[b] + 2 * half[b] * j / nb
                    key = tuple(round(x, 6) for x in c)
                    if key not in verts:
                        p = point(*c)
                        verts[key] = bm.verts.new(G(p.x, p.y, p.z))
                    row.append(verts[key])
                grid.append(row)
            for i in range(na):
                for j in range(nb):
                    quad = [grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]]
                    if sign < 0:
                        quad.reverse()
                    faces.append(bm.faces.new(quad) if axis != 1 else bm.faces.new(quad[::-1]))
    return faces


def build_museum_bench():
    L, D, H, S = BENCH["length"], BENCH["depth"], BENCH["height"], BENCH["seat"]
    cushion_h = H - S
    bm = bmesh.new()
    rounded_box(bm, (L / 2 - 0.01, cushion_h / 2, D / 2 - 0.01), 0.035, 0.018)
    # diamond tufting: buttons in two staggered rows, creases between them
    buttons = []
    for row, z in enumerate((-0.11, 0.11)):
        count = 10 if row == 0 else 9
        for k in range(count):
            x = -L / 2 + 0.17 + k * (L - 0.34) / 9 + (0 if row == 0 else (L - 0.34) / 18)
            buttons.append((x, z))
    for vert in bm.verts:
        x, y, z = vert.co.x, vert.co.z, -vert.co.y
        top = y - (cushion_h / 2 - 0.035)
        if top <= 0:
            continue
        weight = min(1.0, top / 0.035)
        dent = 0.0
        for bx, bz in buttons:
            d2 = (x - bx) ** 2 + (z - bz) ** 2
            dent += 0.028 * math.exp(-d2 / (2 * 0.028 ** 2))
        crease = 0.0
        for bx, bz in buttons:
            for ox, oz in ((0.0944, 0.22), (-0.0944, 0.22)):
                # distance to the diagonal crease from this button to its neighbour
                ax, az = ox, oz
                t = max(0.0, min(1.0, ((x - bx) * ax + (z - bz) * az) / (ax * ax + az * az)))
                px, pz = bx + ax * t, bz + az * t
                crease = max(crease, math.exp(-((x - px) ** 2 + (z - pz) ** 2) / (2 * 0.008 ** 2)))
        pillow = 0.012 * (1 - min(1, (abs(z) / (D / 2)) ** 4)) * (1 - min(1, (abs(x) / (L / 2)) ** 8))
        vert.co = G(x, y + weight * (pillow - dent - 0.005 * crease), z)
    for x, z in buttons:
        dent_y = cushion_h / 2 + 0.012 - 0.028
        lathe(bm, [(0.0, dent_y + 0.009), (0.007, dent_y + 0.007), (0.0105, dent_y + 0.002), (0.009, dent_y - 0.004), (0.0, dent_y - 0.004)], 12, center=(x, 0, z))
    # welting along the top edge
    path = []
    hx, hz, r = L / 2 - 0.01 - 0.035, D / 2 - 0.01 - 0.035, 0.035
    for cx, cz, a0 in ((hx, hz, 0), (-hx, hz, 90), (-hx, -hz, 180), (hx, -hz, 270)):
        for i in range(7):
            a = math.radians(a0 + 90 * i / 6)
            px, pz = cx + math.cos(a) * r * 0.75, cz + math.sin(a) * r * 0.75
            path.append((px, cushion_h / 2 - 0.035 + r * 0.7, pz))
    path.append(path[0])
    tube(bm, path, [0.0055] * len(path), sides=8, cap=False)
    transform(bm.verts, lambda x, y, z: (x, y + S + cushion_h / 2, z))
    cushion = link("BenchCushion", bm, M.leather("BenchLeatherSrc"), smooth_angle=70)
    bpy.context.view_layer.objects.active = cushion
    bake_set("BenchCushion", [cushion], 1024, ao_distance=0.05, ao_strength=0.85, ground=False)

    walnut, brass = M.walnut("BenchWalnutSrc"), M.brass("BenchBrassSrc")
    wood, metal = bmesh.new(), bmesh.new()
    # a shallow tray under the cushion, on four tapered, splayed legs with brass shoes
    verts = box(wood, (0, S - 0.02, 0), (L - 0.04, 0.04, D - 0.04))
    bevel(wood, verts, 0.008, 3)
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * (L / 2 - 0.12), sz * (D / 2 - 0.09)
            verts = box(wood, (x, (S - 0.04) / 2, z), (0.05, S - 0.04, 0.05))
            transform(verts, lambda px, py, pz, x=x, z=z, sx=sx, sz=sz: (
                x + (px - x) * (0.65 + 0.35 * py / (S - 0.04)) + sx * 0.035 * (1 - py / (S - 0.04)),
                py,
                z + (pz - z) * (0.65 + 0.35 * py / (S - 0.04)) + sz * 0.02 * (1 - py / (S - 0.04))))
            bevel(wood, verts, 0.004, 2)
            lx, lz = x + sx * 0.035, z + sz * 0.02
            lathe(metal, [(0.0, 0.0), (0.02, 0.0), (0.021, 0.004), (0.019, 0.05), (0.0, 0.05)], 16, center=(lx, 0, lz))
    for sz in (-1, 1):
        verts = box(wood, (0, S - 0.07, sz * (D / 2 - 0.09)), (L - 0.3, 0.05, 0.022))
        bevel(wood, verts, 0.004, 2)
    base = link("BenchWalnut", wood, walnut, smooth_angle=40)
    shoes = link("BenchBrass", metal, brass, smooth_angle=40)
    bake_set("BenchBase", [base, shoes], 1024, ao_distance=0.25)
    return [cushion, join("BenchBase", [base, shoes])]


# --- track light ---------------------------------------------------------------------------

def powder_coat(name):
    """Neutral powder-coated aluminium (tinted per theme in the scene)."""
    n = Nodes(name)
    p = n.coords(1.0)
    grain = n.noise(p, 400.0, 2.0)
    color = n.mix(srgb("#d8d8d6"), srgb("#c4c4c2"), n.noise(p, 30.0, 3.0))
    return n.finish(color, n.math("ADD", 0.35, n.math("MULTIPLY", grain, 0.15)), 0.35, n.bump(grain, 0.15, 0.0005))


def build_track_light():
    body = powder_coat("TrackBodySrc")
    bm = bmesh.new()
    lathe(bm, [(0.0, 0.0), (0.06, 0.0), (0.06, -0.016), (0.056, -0.022), (0.03, -0.026), (0.012, -0.03), (0.012, -0.045), (0.0, -0.045)], 32)
    canopy = link("TrackCanopy", bm, body, smooth_angle=30)

    profile = [(0.0, -0.105), (0.028, -0.105), (0.04, -0.1), (0.045, -0.09)]
    for k in range(6):
        z = -0.084 + k * 0.012
        profile += [(0.045, z), (0.055, z + 0.0015), (0.055, z + 0.0045), (0.045, z + 0.006)]
    profile += [(0.045, -0.006), (0.048, -0.002), (0.048, 0.055), (0.051, 0.058), (0.052, 0.128),
                (0.0505, 0.132), (0.047, 0.131), (0.045, 0.106), (0.0, 0.106)]
    bm = bmesh.new()
    lathe(bm, profile, 40, axis="z")
    for side in (-1, 1):
        verts = box(bm, (side * 0.058, 0.035, 0), (0.005, 0.085, 0.022))
        bevel(bm, verts, 0.0018, 2)
        knob = [(0.0, 0.0), (0.013, 0.0), (0.013, 0.006), (0.009, 0.01), (0.0, 0.01)]
        lathe(bm, [(r, h * side) for r, h in knob], 20, axis="x", center=(side * 0.0605, 0, 0))
    verts = box(bm, (0, 0.0775, 0), (0.121, 0.005, 0.022))
    bevel(bm, verts, 0.0018, 2)
    lathe(bm, [(0.0, 0.08), (0.012, 0.081), (0.014, 0.09), (0.008, 0.1), (0.0, 0.102)], 20)
    head = link("TrackHead", bm, body, smooth_angle=35)
    bake_set("Track", [canopy, head], 512, ao_distance=0.04, ground=False)

    bm = bmesh.new()
    ring = [bm.verts.new(G(0.045 * math.cos(a), 0.045 * math.sin(a), 0.1065)) for a in (2 * math.pi * k / 40 for k in range(40))]
    bm.faces.new(ring)
    lens = link("TrackLens", bm, plain_material("TrackLensMat", srgb("#fff2d6")), recalc=False)
    return [canopy, head, lens]


# --- trees outside the window --------------------------------------------------------------
# Reference size: trunk about 4 m to the crown, crown radius about 2 m.

TREE_SHAPES = {
    "TreeA": {"seed": 3, "branches": 5, "elevation": (35, 55), "reach": (1.5, 2.1), "blob": (0.85, 1.2), "squash": 0.85},
    "TreeB": {"seed": 11, "branches": 6, "elevation": (18, 32), "reach": (1.9, 2.5), "blob": (0.8, 1.05), "squash": 0.65},
    "TreeC": {"seed": 29, "branches": 4, "elevation": (62, 74), "reach": (1.9, 2.4), "blob": (0.7, 0.95), "squash": 1.25},
}


def bend(start, direction, length, lift, steps, rnd):
    points = [Vector(start)]
    d = Vector(direction).normalized()
    step = length / steps
    for _ in range(steps):
        d = (d + Vector((rnd.uniform(-0.15, 0.15), lift, rnd.uniform(-0.15, 0.15)))).normalized()
        points.append(points[-1] + d * step)
    return points


def blob(bm, center, radius, squash, rnd):
    geom = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    offset = Vector((rnd.random() * 50, rnd.random() * 50, rnd.random() * 50))
    for vert in geom["verts"]:
        direction = vert.co.normalized()
        bump = 1 + 0.22 * noise.noise(direction * 1.8 + offset) + 0.06 * noise.noise(direction * 5 + offset)
        local = direction * radius * bump
        vert.co = G(center[0] + local.x, center[1] + local.z * squash, center[2] - local.y)


def bark(name):
    n = Nodes(name)
    skin = n.polyhaven("bark_brown_02", 1.2)
    return n.finish(n.hsv(skin["color"], 0.5, 0.8, 1.1), skin["rough"], 0.0, n.bump(skin["height"], 0.7, 0.02))


def foliage(name):
    """Light neutral leaf mass (the scene tints it per season): clumps of leaves
    lighter on top, darker in the gaps."""
    n = Nodes(name)
    p = n.coords(1.0)
    clumps = n.voronoi(n.coords(1.0), 9.0)
    leaves = n.noise(p, 40.0, 4.0, 0.6)
    value = n.ramp(n.math("ADD", n.math("MULTIPLY", clumps, 0.6), n.math("MULTIPLY", leaves, 0.6)), 0.15, 0.9)
    color = n.mix(srgb("#8a8a8a"), srgb("#ffffff"), value)
    color = n.mix(color, srgb("#a0a0a0"), n.math("MULTIPLY", n.ramp(n.up(), 0.6, -0.4), 0.5))
    return n.finish(color, 0.85, 0.0, n.bump(n.math("ADD", clumps, n.math("MULTIPLY", leaves, 0.5)), 0.6, 0.05))


def build_tree(name, shape, bark_mat, leaf_mat):
    rnd = random.Random(shape["seed"])
    bm = bmesh.new()
    lean = Vector((rnd.uniform(-0.2, 0.2), 1, rnd.uniform(-0.2, 0.2)))
    trunk = bend((0, 0, 0), lean, 3.2, 1.2, 5, rnd)
    tube(bm, [trunk[0] - Vector((0, 0.1, 0))] + trunk, [0.34, 0.3, 0.22, 0.19, 0.17, 0.15, 0.13], sides=9)
    for k in range(5):
        angle = k * 2 * math.pi / 5 + rnd.uniform(-0.3, 0.3)
        out = Vector((math.cos(angle), 0, math.sin(angle)))
        tube(bm, [Vector((0, 0.45, 0)), out * 0.3 + Vector((0, 0.12, 0)), out * 0.6 + Vector((0, -0.05, 0))], [0.12, 0.08, 0.03], sides=6)
    tips = []
    leader = bend(trunk[-1], (0, 1, 0), 1.6, 1.5, 4, rnd)
    tube(bm, leader, [0.13, 0.1, 0.07, 0.05, 0.03], sides=7)
    tips.append((leader[-1], 1.15))
    for k in range(shape["branches"]):
        angle = k * 2 * math.pi / shape["branches"] + rnd.uniform(-0.35, 0.35)
        elevation = math.radians(rnd.uniform(*shape["elevation"]))
        start = trunk[2 + k % 3].lerp(trunk[3 + k % 3], rnd.random())
        direction = Vector((math.cos(angle) * math.cos(elevation), math.sin(elevation), math.sin(angle) * math.cos(elevation)))
        branch = bend(start, direction, rnd.uniform(*shape["reach"]), 0.25, 4, rnd)
        tube(bm, branch, [0.11, 0.085, 0.06, 0.04, 0.02], sides=6)
        tips.append((branch[-1], 1.0))
        for t in (0.45, 0.7):
            base = branch[int(t * 4)].lerp(branch[int(t * 4) + 1], 0.5)
            twig_dir = (branch[-1] - branch[0]).normalized() + Vector((rnd.uniform(-0.7, 0.7), 0.5, rnd.uniform(-0.7, 0.7)))
            twig = bend(base, twig_dir, rnd.uniform(0.6, 1.0), 0.3, 3, rnd)
            tube(bm, twig, [0.035, 0.025, 0.015, 0.006], sides=5)
            tips.append((twig[-1], 0.7))
    trunk_obj = link(name + "Trunk", bm, bark_mat, smooth_angle=70)
    bm = bmesh.new()
    lo, hi = shape["blob"]
    for tip, weight in tips:
        blob(bm, tip, rnd.uniform(lo, hi) * weight * 1.15, shape["squash"], rnd)
    middle = sum((tip for tip, _ in tips), Vector()) / len(tips)
    blob(bm, middle + Vector((0, -0.2, 0)), hi * 1.35, shape["squash"], rnd)
    crown_obj = link(name + "Crown", bm, leaf_mat, flat=True)
    return trunk_obj, crown_obj


def build_trees():
    bark_mat, leaf_mat = bark("BarkSrc"), foliage("FoliageSrc")
    trunks, crowns = [], []
    for name, shape in TREE_SHAPES.items():
        trunk, crown = build_tree(name, shape, bark_mat, leaf_mat)
        trunks.append(trunk)
        crowns.append(crown)
        # keep each tree's bake to itself
        trunk.location.x = crown.location.x = 12 * len(trunks)
    bake_set("TreeBark", trunks, 512, ao_distance=1.5)
    bake_set("TreeLeaves", crowns, 512, ao_distance=1.5, ao_strength=0.6)
    for obj in trunks + crowns:
        obj.location.x = 0
    return trunks + crowns


def build_all():
    objects = build_frame()
    objects += build_museum_bench()
    objects += build_trees()
    return objects
