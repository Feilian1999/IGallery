"""The summer festival's props, in three.js coordinates (y up, +z front)."""
import math
import random

import bmesh
import bpy
from mathutils import Vector, noise

import materials as M
from lib import G, add_quads, bake_set, bevel, box, lathe, link, plain_material, srgb, transform, tube


def join(name, objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.object.join()
    objects[0].name = name
    objects[0].data.name = name
    return objects[0]


# --- torii (明神鳥居) ------------------------------------------------------------------------

TORII = {"width": 4.2, "height": 4.6}


def beam(bm, half_length, y_of, height, depth, z=0.0, steps=24, end_slope=0.0, depth_of=None):
    """A rectangular beam along x whose bottom follows y_of(x); ends cut with a slope."""
    rings = []
    for i in range(steps + 1):
        x = -half_length + 2 * half_length * i / steps
        y = y_of(x)
        d = depth_of(x) if depth_of else depth
        slope = end_slope * (abs(x) / half_length) ** 6 * (1 if x > 0 else -1)
        rings.append([bm.verts.new(G(x + dx * slope, y + dy, z + dz)) for dx, dy, dz in
                      ((0, 0, -d / 2), (0, 0, d / 2), (1, height, d / 2), (1, height, -d / 2))])
    add_quads(bm, rings)
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    return [v for ring in rings for v in ring]


def build_torii():
    red, black, copper, gold = M.vermilion("ToriiRed"), M.lacquer("ToriiBlack"), M.copper("ToriiCopper"), M.gold_leaf("ToriiGold")
    half, H, lean = TORII["width"] / 2, TORII["height"], 0.07
    sori = lambda reach, rise: (lambda x: rise * (abs(x) / reach) ** 2.4)
    parts = {key: bmesh.new() for key in ("red", "black", "copper", "gold")}
    for side in (-1, 1):
        # 柱: tapered, leaning inward (転び), on a stone plinth hidden in the black sleeve
        steps = 14
        points = [(side * half - side * lean * t / steps, H * 0.97 * t / steps, 0) for t in range(steps + 1)]
        tube(parts["red"], points, [0.27 - 0.05 * t / steps for t in range(steps + 1)], sides=28)
        # 根巻: black sleeve with a raised rim and a copper band
        lathe(parts["black"], [(0.0, 0.0), (0.34, 0.0), (0.34, 0.06), (0.32, 0.08), (0.32, 0.5), (0.335, 0.52), (0.335, 0.58), (0.3, 0.62), (0.0, 0.62)], 28, center=(side * half, 0, 0))
        lathe(parts["copper"], [(0.0, 0.2), (0.33, 0.2), (0.33, 0.27), (0.0, 0.27)], 28, center=(side * half, 0, 0))
        # 台輪 where the pillar meets the beams
        x_top = side * (half - lean)
        lathe(parts["black"], [(0.0, H - 0.18), (0.28, H - 0.18), (0.31, H - 0.14), (0.31, H - 0.04), (0.28, H), (0.0, H)], 28, center=(x_top, 0, 0))
        # 楔 wedges through the 貫 just outside each pillar
        verts = box(parts["red"], (side * (half - lean * 0.8 + 0.36), H - 0.88, 0), (0.1, 0.32, 0.27))
        bevel(parts["red"], verts, 0.012, 2)
    # 貫: the tie beam, through the pillars and out past them, ends cut on a slope
    verts = beam(parts["red"], half + 0.7, lambda x: H - 1.02, 0.25, 0.18, steps=24, end_slope=0.08)
    bevel(parts["red"], verts[:4] + verts[-4:], 0.01, 1)
    # 額束 and the plaque (扁額) with a gold border and a gold boss at each corner
    verts = box(parts["red"], (0, H - 0.43, 0), (0.26, 0.72, 0.17))
    bevel(parts["red"], verts, 0.012, 2)
    verts = box(parts["black"], (0, H - 0.48, 0.11), (0.64, 0.86, 0.07))
    bevel(parts["black"], verts, 0.01, 2)
    for (x, y, w, h) in ((0, H - 0.06, 0.72, 0.06), (0, H - 0.9, 0.72, 0.06), (-0.34, H - 0.48, 0.06, 0.86), (0.34, H - 0.48, 0.06, 0.86)):
        verts = box(parts["gold"], (x, y, 0.15), (w, h, 0.035))
        bevel(parts["gold"], verts, 0.008, 2)
    for x in (-0.34, 0.34):
        for y in (H - 0.06, H - 0.9):
            lathe(parts["gold"], [(0.0, 0.19), (0.035, 0.17), (0.04, 0.15), (0.0, 0.15)], 12, axis="z", center=(x, y, 0))
    # 島木 (red), 笠木 (black) and its copper cap, all swept up at the ends (反り増し)
    beam(parts["red"], half + 1.0, lambda x: H + sori(half + 1.0, 0.22)(x), 0.3, 0.4, steps=40, end_slope=0.12)
    beam(parts["black"], half + 1.35, lambda x: H + 0.3 + sori(half + 1.35, 0.42)(x), 0.2, 0.58, steps=48, end_slope=0.22)
    cap_reach = half + 1.42
    beam(parts["copper"], cap_reach, lambda x: H + 0.49 + sori(half + 1.35, 0.42)(x * (half + 1.35) / cap_reach), 0.07, 0.64,
         steps=48, end_slope=0.25, depth_of=lambda x: 0.64 + 0.04 * (abs(x) / cap_reach) ** 4)
    objects = [link("Torii" + key, bm, mat, smooth_angle=35) for (key, bm), mat in zip(parts.items(), (red, black, copper, gold))]
    bake_set("Torii", objects, 2048, ao_distance=1.0)
    return join("Torii", objects)


# --- stone lantern (春日燈籠) -----------------------------------------------------------------

def build_stone_lantern():
    stone = M.granite("LanternStoneSrc", moss=0.9)
    bm = bmesh.new()
    hexagon = {"segments": 6, "phase": math.pi / 6}
    lathe(bm, [(0.0, 0.0), (0.42, 0.0), (0.42, 0.1), (0.39, 0.12), (0.31, 0.135), (0.0, 0.135)], **hexagon)
    lotus = [(0.0, 0.13), (0.3, 0.13)] + [(0.18 + 0.12 * math.cos(math.radians(a)), 0.13 + 0.07 * math.sin(math.radians(a))) for a in range(0, 100, 15)] + [(0.15, 0.21), (0.0, 0.21)]
    lathe(bm, lotus, 12)
    # carved lotus petals around the 基壇
    for k in range(12):
        angle = k * math.pi / 6
        out = Vector((math.cos(angle), 0, math.sin(angle)))
        petal = [out * (0.2 + 0.1 * t) + Vector((0, 0.2 - 0.06 * t * t, 0)) for t in (0, 0.33, 0.66, 1.0)]
        tube(bm, petal, [0.025, 0.04, 0.035, 0.01], sides=6)
    pillar = [(0.0, 0.2), (0.115, 0.2), (0.1, 0.24), (0.095, 0.5), (0.105, 0.505), (0.118, 0.52), (0.118, 0.54), (0.105, 0.555),
              (0.095, 0.56), (0.09, 0.84), (0.0, 0.84)]
    lathe(bm, pillar, 24)
    lathe(bm, [(0.0, 0.82), (0.11, 0.82), (0.17, 0.86), (0.26, 0.93), (0.3, 0.96), (0.3, 1.0), (0.27, 1.015), (0.2, 1.02), (0.0, 1.02)], **hexagon)
    for k in range(6):
        angle = math.pi / 6 + k * math.pi / 3
        verts = box(bm, (0.2 * math.cos(angle), 1.2, 0.2 * math.sin(angle)), (0.06, 0.36, 0.06))
        bevel(bm, verts, 0.008, 2)
    lathe(bm, [(0.0, 1.02), (0.22, 1.02), (0.22, 1.07), (0.0, 1.07)], **hexagon)
    lathe(bm, [(0.0, 1.33), (0.23, 1.33), (0.23, 1.38), (0.0, 1.38)], **hexagon)
    for k in range(6):
        if k in (0, 3):
            continue
        angle = k * math.pi / 3
        apothem = 0.2 * math.cos(math.pi / 6) - 0.01
        x, z = apothem * math.cos(angle), apothem * math.sin(angle)
        panel = bmesh.ops.create_cube(bm, size=1.0)["verts"]
        ca, sa = math.cos(angle), math.sin(angle)
        for vert in panel:
            lx, ly, lz = vert.co.x * 0.03, vert.co.z * 0.26, vert.co.y * 0.17
            vert.co = G(x + lx * ca - lz * sa, 1.2 + ly, z + lx * sa + lz * ca)
    roof = [(0.0, 1.37), (0.22, 1.37), (0.5, 1.47), (0.53, 1.5), (0.51, 1.54)]
    roof += [(0.51 - 0.39 * t, 1.54 + 0.26 * t ** 1.8) for t in (0.15, 0.3, 0.5, 0.7, 0.85, 1.0)]
    roof += [(0.11, 1.8), (0.0, 1.8)]
    lathe(bm, roof, **hexagon)
    for k in range(6):
        angle = math.pi / 6 + k * math.pi / 3
        out = Vector((math.cos(angle), 0, math.sin(angle)))
        curl = [out * (0.58 - 0.06 * math.sin(t * 1.6 * math.pi)) + Vector((0, 1.53 + 0.07 * (1 - math.cos(t * 1.6 * math.pi)), 0)) for t in [i / 8 for i in range(9)]]
        tube(bm, [out * 0.5 + Vector((0, 1.52, 0))] + curl, [0.03, 0.035, 0.035, 0.032, 0.03, 0.027, 0.024, 0.021, 0.018, 0.012], sides=7)
    lathe(bm, [(0.0, 1.79), (0.09, 1.79), (0.11, 1.83), (0.09, 1.85), (0.0, 1.85)], 12)
    lathe(bm, [(0.0, 1.85), (0.06, 1.86), (0.095, 1.9), (0.09, 1.95), (0.06, 1.99), (0.03, 2.02), (0.012, 2.05), (0.0, 2.07)], 24)
    lantern = link("Lantern", bm, stone, smooth_angle=40)
    bake_set("Lantern", [lantern], 1024, ao_distance=0.3)

    bm = bmesh.new()
    for k in (0, 3):
        angle = k * math.pi / 3
        apothem = 0.2 * math.cos(math.pi / 6) - 0.015
        ca, sa = math.cos(angle), math.sin(angle)
        verts = [bm.verts.new(G(apothem * ca - w * sa, h, apothem * sa + w * ca)) for w, h in ((-0.15, 1.07), (0.15, 1.07), (0.15, 1.33), (-0.15, 1.33))]
        bm.faces.new(verts)
    glow = link("LanternGlow", bm, plain_material("LanternGlowMat", srgb("#ffcf7a")), recalc=False)
    return [lantern, glow]


# --- garden rocks and moss -------------------------------------------------------------------

ROCKS = {
    # name: (scale x, y, z, roughness of the outline, seed)
    "RockBoulder": ((0.9, 0.62, 0.75), 0.35, 4),
    "RockStanding": ((0.45, 1.05, 0.4), 0.3, 9),
    "RockFlat": ((0.85, 0.28, 0.7), 0.25, 17),
}


def rock(bm, scale, roughness, seed):
    geom = bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)
    offset = Vector((seed * 3.1, seed * 1.7, seed * 2.3))
    for vert in geom["verts"]:
        d = vert.co.normalized()
        # broad lumps, then planar facets (as split stone), then fine noise
        lumps = noise.fractal(d * 1.3 + offset, 0.6, 2.0, 4)
        cells = noise.cell(d * 2.2 + offset)
        r = 1 + roughness * lumps * 0.5 - 0.06 * cells + 0.015 * noise.noise(d * 7 + offset)
        local = d * r
        x, y, z = local.x * scale[0], local.z * scale[1], -local.y * scale[2]
        y = max(y, -0.15 * scale[1])
        vert.co = G(x, y + 0.15 * scale[1], z)


def build_garden():
    stone = M.granite("RockSrc", moss=1.0, asset="rock_face", scale=0.9, value=1.7)
    moss_mat = M.moss("MossSrc")
    objects = []
    for name, (scale, roughness, seed) in ROCKS.items():
        bm = bmesh.new()
        rock(bm, scale, roughness, seed)
        objects.append(link(name, bm, stone, smooth_angle=60))
    # a moss mound: a low irregular cushion
    bm = bmesh.new()
    rings = []
    for i in range(9):
        t = i / 8
        ring = []
        for k in range(40):
            angle = 2 * math.pi * k / 40
            edge = 1 + 0.18 * noise.noise(Vector((math.cos(angle) * 1.5, math.sin(angle) * 1.5, 0.3)))
            r = edge * math.sin(t * math.pi / 2)
            h = 0.14 * math.cos(t * math.pi / 2) ** 0.7 + 0.015 * noise.noise(Vector((math.cos(angle) * r * 4, math.sin(angle) * r * 4, 1.0)))
            ring.append(bm.verts.new(G(math.cos(angle) * r, h - 0.02 * t, math.sin(angle) * r)))
        rings.append(ring)
    add_quads(bm, rings)
    bm.faces.new(rings[-1])
    objects.append(link("MossMound", bm, moss_mat, smooth_angle=80))
    bake_set("Garden", objects, 1024, ao_distance=0.4)
    return objects


# --- paper lanterns (提灯) --------------------------------------------------------------------

CHOCHIN = {"half": 0.3, "radius": 0.21, "opening": 0.1, "ribs": 20}


def build_chochin():
    half, radius, opening, ribs = CHOCHIN["half"], CHOCHIN["radius"], CHOCHIN["opening"], CHOCHIN["ribs"]
    reach = half / math.sqrt(1 - (opening / radius) ** 2)
    segments = 32
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    rows = ribs * 4
    grid = []
    for i in range(rows + 1):
        v = i / rows
        y = -half + 2 * half * v
        base = radius * math.sqrt(max(0.0, 1 - (y / reach) ** 2))
        rib = abs(math.sin(math.pi * v * ribs))
        r = base * (0.985 + 0.02 * rib ** 3)
        grid.append([(bm.verts.new(G(r * math.cos(2 * math.pi * k / segments), y, r * math.sin(2 * math.pi * k / segments))), k / segments, v)
                     for k in range(segments + 1)])
    for i in range(rows):
        for k in range(segments):
            quad = [grid[i][k], grid[i][k + 1], grid[i + 1][k + 1], grid[i + 1][k]]
            face = bm.faces.new([q[0] for q in quad])
            for loop, (_, u, v) in zip(face.loops, quad):
                loop[uv_layer].uv = (u, v)
    paper = link("ChochinPaper", bm, plain_material("ChochinPaperMat", srgb("#ffe2b0"), 0.9), merge=False)

    bm = bmesh.new()
    for sign in (1, -1):
        y0 = sign * half
        profile = [(opening - 0.012, y0 - sign * 0.01), (opening + 0.012, y0 - sign * 0.01), (opening + 0.016, y0 + sign * 0.008),
                   (opening + 0.012, y0 + sign * 0.045), (opening - 0.02, y0 + sign * 0.05), (opening - 0.02, y0 + sign * 0.03)]
        lathe(bm, profile if sign > 0 else profile[::-1], 32, cap=False)
    # the hanging loop
    loop_pts = [(0.03 * math.sin(a), half + 0.05 + 0.04 * (1 - math.cos(a)) / 2 + 0.03 * (1 - math.cos(a)), 0)
                for a in [math.pi * 2 * i / 16 for i in range(17)]]
    tube(bm, loop_pts, [0.006] * len(loop_pts), sides=6, cap=False)
    frame = link("ChochinFrame", bm, M.lacquer("ChochinFrameSrc"), smooth_angle=50)
    bake_set("Chochin", [frame], 512, ao_distance=0.05, ground=False)
    return [paper, frame]


# --- paper umbrellas (和傘) -------------------------------------------------------------------

WAGASA = {"ribs": 32, "radius": 1.0}


def canopy_height(r):
    return -0.3 * r ** 1.5


def build_wagasa():
    ribs = WAGASA["ribs"]
    per_panel = 4
    columns = ribs * per_panel
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    radii = [0.07 + 0.93 * (i / 14) for i in range(15)]
    grid = []
    for r in radii:
        row = []
        for k in range(columns + 1):
            angle = 2 * math.pi * k / columns
            t = (k % per_panel) / per_panel
            # paper sags between ribs, more toward the rim (the pleats of a closed umbrella)
            sag = 0.035 * r * math.sin(math.pi * t)
            pr = r - 0.01 * r * math.sin(math.pi * t)
            row.append((bm.verts.new(G(pr * math.cos(angle), canopy_height(r) - sag, pr * math.sin(angle))), k / columns, r))
        grid.append(row)
    for i in range(len(radii) - 1):
        for k in range(columns):
            quad = [grid[i][k], grid[i + 1][k], grid[i + 1][k + 1], grid[i][k + 1]]
            face = bm.faces.new([q[0] for q in quad])
            for loop, (_, u, v) in zip(face.loops, quad):
                loop[uv_layer].uv = (u, v)
    # the top cap (頭紙) closes the middle
    center = bm.verts.new(G(0, 0.03, 0))
    for k in range(columns):
        quad = [grid[0][k], grid[0][k + 1]]
        face = bm.faces.new([center, quad[1][0], quad[0][0]])
        for loop, (u, v) in zip(face.loops, ((quad[0][1], 0.0), (quad[1][1], quad[1][2]), (quad[0][1], quad[0][2]))):
            loop[uv_layer].uv = (u, v)
    canopy = link("WagasaCanopy", bm, plain_material("WagasaPaperMat", srgb("#c8323c"), 0.8), merge=False, recalc=False)

    wood, string = M.natural_bamboo("WagasaWoodSrc"), M.thread("WagasaThreadSrc")
    bm = bmesh.new()
    runner_y = -0.42
    for k in range(ribs):
        angle = 2 * math.pi * (k + 0.5) / ribs
        out = Vector((math.cos(angle), 0, math.sin(angle)))
        # 親骨 under the paper, then 小骨 from the runner to the middle of each rib
        main = [out * r + Vector((0, canopy_height(r) - 0.008, 0)) for r in (0.06, 0.3, 0.6, 0.85, 1.0)]
        tube(bm, main, [0.006, 0.006, 0.005, 0.0045, 0.004], sides=4)
        mid = out * 0.5 + Vector((0, canopy_height(0.5) - 0.012, 0))
        tube(bm, [out * 0.03 + Vector((0, runner_y, 0)), mid], [0.004, 0.0035], sides=4)
    # shaft, runner (下ろくろ), top knob and a rattan-wrapped grip
    lathe(bm, [(0.0, -1.05), (0.014, -1.05), (0.014, 0.05), (0.0, 0.05)], 10)
    lathe(bm, [(0.0, runner_y - 0.06), (0.032, runner_y - 0.05), (0.034, runner_y), (0.028, runner_y + 0.02), (0.0, runner_y + 0.02)], 16)
    lathe(bm, [(0.0, 0.03), (0.05, 0.03), (0.045, 0.06), (0.02, 0.09), (0.0, 0.1)], 16)
    for i in range(6):
        y = -1.0 + i * 0.045
        lathe(bm, [(0.0, y), (0.019, y), (0.02, y + 0.012), (0.019, y + 0.024), (0.0, y + 0.024)], 10)
    wood_obj = link("WagasaWood", bm, wood, smooth_angle=50)
    # the stitched thread ring (かがり糸) where the small ribs meet the paper
    bm = bmesh.new()
    ring = [(0.5 * math.cos(a), canopy_height(0.5) - 0.02, 0.5 * math.sin(a)) for a in [2 * math.pi * i / 96 for i in range(97)]]
    tube(bm, ring, [0.009] * len(ring), sides=6, cap=False)
    thread = link("WagasaThread", bm, string, smooth_angle=60)
    bake_set("Wagasa", [wood_obj, thread], 512, ao_distance=0.1, ground=False)
    return [canopy, join("WagasaFrame", [wood_obj, thread])]


# --- bench with a felt cloth (縁台と毛氈) ------------------------------------------------------

BENCH = {"length": 2.4, "depth": 0.5, "height": 0.45}


def build_engidai():
    L, D, H = BENCH["length"], BENCH["depth"], BENCH["height"]
    wood = M.cedar("EngidaiWoodSrc")
    cloth = M.felt("EngidaiFeltSrc")
    bm = bmesh.new()
    top = H - 0.012
    # boards, legs (slightly splayed), aprons and through-tenon rails (貫)
    for k in range(3):
        z = -D / 2 + D / 6 + k * D / 3
        verts = box(bm, (0, top - 0.02, z), (L, 0.04, D / 3 - 0.006))
        bevel(bm, verts, 0.005, 2)
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * (L / 2 - 0.16), sz * (D / 2 - 0.07)
            verts = box(bm, (x, (top - 0.04) / 2, z), (0.065, top - 0.04, 0.065))
            transform(verts, lambda px, py, pz, sx=sx, sz=sz: (px + sx * 0.03 * (1 - py / 0.4), py, pz + sz * 0.02 * (1 - py / 0.4)))
            bevel(bm, verts, 0.006, 2)
    for sz in (-1, 1):
        verts = box(bm, (0, top - 0.08, sz * (D / 2 - 0.07)), (L - 0.3, 0.07, 0.03))
        bevel(bm, verts, 0.004, 1)
        verts = box(bm, (0, 0.13, sz * (D / 2 - 0.06)), (L - 0.16, 0.05, 0.035))
        bevel(bm, verts, 0.004, 1)
    for sx in (-1, 1):
        verts = box(bm, (sx * (L / 2 - 0.16), 0.24, 0), (0.035, 0.05, D - 0.06))
        bevel(bm, verts, 0.004, 1)
    frame = link("EngidaiWood", bm, wood, smooth_angle=40)

    # the felt: one cloth folded over the long sides, hanging in soft folds
    bm = bmesh.new()
    rng = random.Random(3)
    phases = [rng.uniform(0, 6) for _ in range(4)]
    section = []
    hang = 0.09
    for z, y in ((-D / 2 - 0.012, top - hang), (-D / 2 - 0.012, top - 0.01), (-D / 2 + 0.004, top + 0.006)):
        section.append((z, y, 1 if y < top - 0.02 else 0))
    for i in range(1, 12):
        z = -D / 2 + 0.01 + (D - 0.02) * i / 12
        section.append((z, top + 0.008, 0))
    for z, y, h in reversed(section[:3]):
        section.append((-z, y, h))
    steps = 120
    rings = []
    for i in range(steps + 1):
        x = -L / 2 + 0.06 + (L - 0.12) * i / steps
        ring = []
        for z, y, hanging in section:
            fold = 0.0
            if hanging or abs(z) > D / 2:
                fold = 0.008 * math.sin(x * 9 + phases[0]) + 0.005 * math.sin(x * 23 + phases[1])
            sag = 0.004 * noise.noise(Vector((x * 3, z * 3, 0.5)))
            ring.append(bm.verts.new(G(x, y + sag - (0.012 * math.sin(x * 7 + phases[2]) if hanging else 0), z + math.copysign(fold, z))))
        rings.append(ring)
    add_quads(bm, rings, closed_ring=False)
    # give the cloth thickness so its hem reads from below
    bm.normal_update()
    bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=0.004)
    felt = link("EngidaiFelt", bm, cloth, smooth_angle=60)
    bake_set("Engidai", [frame, felt], 1024, ao_distance=0.3)
    return join("Engidai", [frame, felt])


# --- walkway post ---------------------------------------------------------------------------

POST = {"height": 4.8, "radius": 0.14}


def build_post():
    red, stone, metal = M.vermilion("PostRedSrc"), M.granite("PostStoneSrc", moss=1.0), M.iron("PostIronSrc")
    H, R = POST["height"], POST["radius"]
    parts = {"red": bmesh.new(), "stone": bmesh.new(), "iron": bmesh.new()}
    # 礎石: a rough stone footing
    geom = bmesh.ops.create_icosphere(parts["stone"], subdivisions=3, radius=1.0)
    for vert in geom["verts"]:
        d = vert.co.normalized()
        r = 1 + 0.12 * noise.fractal(d * 1.6, 0.6, 2.0, 3)
        x, y, z = d.x * r * 0.36, max(-0.1, d.z * r * 0.2), -d.y * r * 0.36
        vert.co = G(x, min(y, 0.12) + 0.1, z)
    # the post: a slight entasis, on top of the footing
    profile = [(0.0, 0.2), (R + 0.004, 0.2)] + [(R + 0.006 * math.sin(math.pi * t), 0.2 + (H - 0.42) * t) for t in [i / 10 for i in range(11)]] + [(0.0, H - 0.22)]
    lathe(parts["red"], profile, 28)
    # 根巻金物: an iron sleeve with a rolled rim
    lathe(parts["iron"], [(0.0, 0.2), (R + 0.012, 0.2), (R + 0.012, 0.42), (R + 0.02, 0.43), (R + 0.02, 0.45), (R + 0.008, 0.46), (0.0, 0.46)], 28)
    # 大斗 and a boat-shaped bracket (舟肘木) along the walkway
    verts = box(parts["red"], (0, H - 0.31, 0), (0.34, 0.18, 0.34))
    transform(verts, lambda x, y, z: (x * (0.8 if y < H - 0.33 else 1), y, z * (0.8 if y < H - 0.33 else 1)))
    bevel(parts["red"], verts, 0.01, 2)
    span, steps = 0.55, 16
    rings = []
    for i in range(steps + 1):
        x = -span + 2 * span * i / steps
        lift = 0.07 * (abs(x) / span) ** 2.2
        rings.append([parts["red"].verts.new(G(x, H - 0.22 + lift + dy, dz)) for dy, dz in ((0, -0.08), (0, 0.08), (0.18 - lift, 0.08), (0.18 - lift, -0.08))])
    add_quads(parts["red"], rings)
    parts["red"].faces.new(rings[0])
    parts["red"].faces.new(rings[-1])
    objects = [link("Post" + key, bm, mat, smooth_angle=40) for (key, bm), mat in zip(parts.items(), (red, stone, metal))]
    bake_set("Post", objects, 1024, ao_distance=0.3)
    return join("WalkwayPost", objects)


# --- bamboo ---------------------------------------------------------------------------------

BAMBOO_HEIGHT = 10.0


def build_bamboo():
    culm_mat, leaf_mat = M.bamboo_culm("BambooCulmSrc"), M.bamboo_leaf("BambooLeafSrc")
    rng = random.Random(8)
    bm = bmesh.new()
    nodes = []
    y, gap = 0.0, 0.22
    while y < BAMBOO_HEIGHT - 0.3:
        nodes.append(y)
        y += gap
        gap = min(0.48, gap * 1.12) if y < 6 else max(0.3, gap * 0.95)
    radius = lambda y: 0.08 - 0.028 * (y / BAMBOO_HEIGHT) ** 1.4
    profile = [(0.0, 0.0)]
    for a, b in zip(nodes, nodes[1:] + [BAMBOO_HEIGHT]):
        r = radius(a)
        profile += [(r * 1.0, a + 0.004), (r * 1.06, a + 0.012), (r * 1.045, a + 0.022), (r * 0.995, a + 0.04),
                    (radius((a + b) / 2) * 0.985, (a + b) / 2), (radius(b) * 0.99, b - 0.02)]
    profile += [(radius(BAMBOO_HEIGHT) * 0.9, BAMBOO_HEIGHT), (0.0, BAMBOO_HEIGHT)]
    lathe(bm, profile, 12)
    culm = link("BambooCulm", bm, culm_mat, smooth_angle=60)

    bm = bmesh.new()
    leaves = bmesh.new()
    for i, node in enumerate(n for n in nodes if n > 6.2):
        side = 1 if i % 2 else -1
        angle = rng.uniform(0, 2 * math.pi) if i % 3 == 0 else (math.pi / 2 * side + rng.uniform(-0.4, 0.4))
        out = Vector((math.cos(angle), 0, math.sin(angle)))
        length = rng.uniform(0.6, 1.1)
        branch = [out * radius(node) + Vector((0, node + 0.02, 0))]
        for t in (0.33, 0.66, 1.0):
            branch.append(out * (radius(node) + length * t) + Vector((0, node + 0.02 + 0.25 * t - 0.25 * t * t, 0)))
        tube(bm, branch, [0.008, 0.007, 0.005, 0.003], sides=5)
        for j in range(rng.randint(4, 7)):
            base = branch[1 + j % 3]
            leaf_angle = angle + rng.uniform(-1.2, 1.2)
            direction = Vector((math.cos(leaf_angle), -rng.uniform(0.2, 0.9), math.sin(leaf_angle))).normalized()
            across = direction.cross(Vector((0, 1, 0))).normalized()
            size = rng.uniform(0.16, 0.24)
            rows = []
            for s in range(6):
                t = s / 5
                width = 0.03 * math.sin(math.pi * min(1, t * 1.15)) ** 0.8 * (size / 0.2)
                center = base + direction * size * t + Vector((0, -0.06 * t * t, 0))
                rows.append([leaves.verts.new(G(*(center + across * w * width + Vector((0, 0.004 * (1 - abs(w)), 0))))) for w in (-1, 0, 1)])
            add_quads(leaves, rows, closed_ring=False)
    twigs = link("BambooTwigs", bm, culm_mat, smooth_angle=60)
    foliage = link("BambooLeaves", leaves, leaf_mat, smooth_angle=80, recalc=False)
    bake_set("Bamboo", [culm, twigs, foliage], 1024, ao_distance=0.15, ground=False)
    return join("Bamboo", [culm, twigs, foliage])


# --- cherry tree (櫻) -------------------------------------------------------------------------

def blossom_card_image(size=512, seed=11):
    """A sprig of cherry blossom on a transparent ground: five notched petals per
    flower, pale at the rim, deeper pink toward a crimson eye with stamens, and a
    few bronze-green young leaves. Drawn with numpy, packed into the file."""
    import numpy as np
    rng = np.random.default_rng(seed)
    rgba = np.zeros((size, size, 4), dtype=np.float32)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)

    def paint(mask, color, alpha=1.0):
        a = np.clip(mask, 0, 1)[..., None] * alpha
        rgba[..., :3] = rgba[..., :3] * (1 - a) + np.asarray(color, dtype=np.float32) * a
        rgba[..., 3:] = np.maximum(rgba[..., 3:], a)

    def srgb_lin(hex_color):
        return np.array(srgb(hex_color), dtype=np.float32)

    # young leaves first, so flowers sit over them
    for _ in range(7):
        cx, cy = rng.uniform(0.2, 0.8, 2) * size
        angle = rng.uniform(0, np.pi * 2)
        length, width = rng.uniform(0.1, 0.16) * size, rng.uniform(0.035, 0.05) * size
        u = (xx - cx) * np.cos(angle) + (yy - cy) * np.sin(angle)
        v = -(xx - cx) * np.sin(angle) + (yy - cy) * np.cos(angle)
        t = np.clip(u / length, 0, 1)
        inside = (np.abs(v) < width * np.sin(np.pi * t) ** 0.8) & (u > 0) & (u < length)
        leaf = srgb_lin("#6d8a3a") * 0.6 + srgb_lin("#a0602e") * 0.4
        paint(inside.astype(np.float32), leaf * 0.9)
    # flowers, back to front, in a loose dome
    count = 46
    for i in range(count):
        r = size * 0.38 * np.sqrt(rng.uniform(0, 1))
        theta = rng.uniform(0, np.pi * 2)
        cx, cy = size / 2 + r * np.cos(theta), size / 2 + r * np.sin(theta)
        radius = rng.uniform(0.07, 0.1) * size
        spin = rng.uniform(0, np.pi * 2)
        dx, dy = xx - cx, yy - cy
        dist = np.hypot(dx, dy) / radius
        phi = (np.arctan2(dy, dx) - spin) % (2 * np.pi / 5) - np.pi / 5
        # a rounded petal with a small notch at its tip
        edge = np.cos(phi * 1.35) ** 0.55 - 0.16 * np.exp(-(phi / 0.09) ** 2)
        petal = np.clip((edge - dist) * radius / 1.5, 0, 1)
        depth = 0.78 + 0.22 * (i / count)
        rim, heart = srgb_lin("#ffe6ef"), srgb_lin("#ee86ad")
        mix = np.clip(dist / np.maximum(edge, 1e-3), 0, 1)[..., None]
        color = (heart * (1 - mix) + rim * mix) * depth
        # veins toward the center
        vein = 1 - 0.08 * (np.abs(np.sin(phi * 9)) < 0.25) * (dist < 0.8)
        color = color * vein[..., None]
        a = petal[..., None]
        rgba[..., :3] = rgba[..., :3] * (1 - a) + color * a
        rgba[..., 3:] = np.maximum(rgba[..., 3:], a)
        paint(np.clip((0.26 - dist) * radius / 1.5, 0, 1), srgb_lin("#c23a64") * depth)
        for k in range(6):
            angle = spin + k * np.pi / 3 + 0.3
            sx, sy = cx + np.cos(angle) * radius * 0.33, cy + np.sin(angle) * radius * 0.33
            paint(np.clip((radius * 0.06 - np.hypot(xx - sx, yy - sy)) / 1.2, 0, 1), srgb_lin("#f4d36b"))
    image = bpy.data.images.new("BlossomCard", size, size, alpha=True)
    image.colorspace_settings.name = "sRGB"
    # numpy rows run top-down; Blender's run bottom-up. Store sRGB-encoded color.
    out = rgba[::-1].copy()
    out[..., :3] = np.where(out[..., :3] <= 0.0031308, out[..., :3] * 12.92, 1.055 * np.power(np.clip(out[..., :3], 0, 1), 1 / 2.4) - 0.055)
    image.pixels.foreach_set(out.ravel())
    image.pack()
    return image


def build_cherry_tree():
    """A wide, spreading cherry: a short trunk splitting into arching limbs whose
    tips droop under clouds of blossom. The clouds are lumpy volumes with the
    blossom material, wrapped in cards of flowers that break their outline."""
    rng = random.Random(23)
    bark, flowers = M.cherry_bark("CherryBarkSrc"), M.blossom("BlossomSrc")
    wood = bmesh.new()
    tips = []

    def grow(start, direction, length, radius, depth):
        points = [Vector(start)]
        d = Vector(direction).normalized()
        steps = 7
        for i in range(steps):
            # limbs reach outward and, further out, bow down under their own weight
            d = (d + Vector((rng.uniform(-0.2, 0.2), 0.12 - 0.09 * depth, rng.uniform(-0.2, 0.2)))).normalized()
            points.append(points[-1] + d * length / steps)
        radii = [radius * (1 - 0.5 * i / steps) for i in range(steps + 1)]
        tube(wood, points, radii, sides=12 if depth == 0 else 8 if depth == 1 else 6)
        if depth == 3:
            tips.append((points[-1], d))
            return
        if depth >= 1:
            tips.append((points[len(points) // 2], d))
        for k in range(3 if depth == 0 else 2):
            angle = rng.uniform(0, 2 * math.pi)
            spread = Vector((math.cos(angle), 0, math.sin(angle))) * rng.uniform(0.5, 1.0)
            grow(points[-1] - d * 0.04, d + spread, length * rng.uniform(0.6, 0.8), radii[-1] * 0.9, depth + 1)

    # a flared root and a short trunk that splits into limbs
    lathe(wood, [(0.0, -0.05), (0.55, -0.05), (0.42, 0.04), (0.33, 0.14), (0.28, 0.4), (0.0, 0.5)], 16)
    tube(wood, [Vector((0, 0.2, 0)), Vector((0.05, 0.9, 0.02)), Vector((0.0, 1.5, -0.04))], [0.3, 0.26, 0.24], sides=14)
    for k in range(4):
        angle = k * math.pi / 2 + rng.uniform(-0.35, 0.35)
        lean = Vector((math.cos(angle) * 0.85, 1.0, math.sin(angle) * 0.85))
        grow((math.cos(angle) * 0.06, 1.4, math.sin(angle) * 0.06), lean, rng.uniform(2.0, 2.4), 0.17, 0)
    trunk = link("CherryWood", wood, bark, smooth_angle=70)

    # blossom clouds around the tips, flattened so the crown reads as a broad canopy
    bm = bmesh.new()
    clouds = []
    for tip, d in tips:
        for j in range(2):
            center = tip + Vector((rng.uniform(-0.4, 0.4), rng.uniform(-0.15, 0.3), rng.uniform(-0.4, 0.4)))
            size = rng.uniform(0.5, 0.78)
            clouds.append((center, size))
            geom = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
            offset = Vector((rng.random() * 40, rng.random() * 40, rng.random() * 40))
            for vert in geom["verts"]:
                n = vert.co.normalized()
                lumps = 1 + 0.2 * noise.noise(n * 2.5 + offset) + 0.1 * noise.noise(n * 6 + offset)
                r = size * lumps
                vert.co = G(center.x + n.x * r * 1.15, center.y + n.z * r * 0.72, center.z - n.y * r * 1.15)
    crown = link("CherryCrown", bm, flowers, smooth_angle=80)
    bake_set("Cherry", [trunk, crown], 1024, ao_distance=0.8, ao_strength=0.35)
    tree = join("CherryTree", [trunk, crown])

    # cards of flowers over every cloud, facing outward, lit as if they were the cloud's surface
    cards = bmesh.new()
    uv = cards.loops.layers.uv.new("UVMap")
    normals = []
    for center, size in clouds:
        for k in range(40):
            n = Vector((rng.gauss(0, 1), rng.gauss(0, 1) + 0.35, rng.gauss(0, 1))).normalized()
            spot = center + Vector((n.x * size * 1.15, n.y * size * 0.72, n.z * size * 1.15)) * rng.uniform(0.85, 1.12)
            half = rng.uniform(0.32, 0.5)
            facing = (n + Vector((rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35)))).normalized()
            side = facing.cross(Vector((0, 1, 0)))
            if side.length < 1e-3:
                side = Vector((1, 0, 0))
            side.normalize()
            up = side.cross(facing).normalized()
            roll = rng.uniform(0, 2 * math.pi)
            side, up = side * math.cos(roll) + up * math.sin(roll), up * math.cos(roll) - side * math.sin(roll)
            # wound so the card's front faces out, the same way as its normals
            square = ((-1, -1), (-1, 1), (1, 1), (1, -1))
            corners = [spot + (side * sx + up * sy) * half for sx, sy in square]
            face = cards.faces.new([cards.verts.new(G(c.x, c.y, c.z)) for c in corners])
            for loop, (sx, sy) in zip(face.loops, square):
                u, v = (sx + 1) / 2, (sy + 1) / 2
                loop[uv].uv = (u, v)
                normals.append(G(n.x, n.y, n.z).normalized())
    mesh = bpy.data.meshes.new("CherryBlossoms")
    cards.to_mesh(mesh)
    cards.free()
    mesh.normals_split_custom_set(normals)
    material = bpy.data.materials.new("BlossomCards")
    material.use_nodes = True
    tree_nodes = material.node_tree
    bsdf = next(n for n in tree_nodes.nodes if n.type == "BSDF_PRINCIPLED")
    texture = tree_nodes.nodes.new("ShaderNodeTexImage")
    texture.image = blossom_card_image()
    tree_nodes.links.new(texture.outputs["Color"], bsdf.inputs["Base Color"])
    tree_nodes.links.new(texture.outputs["Alpha"], bsdf.inputs["Alpha"])
    bsdf.inputs["Roughness"].default_value = 0.8
    mesh.materials.append(material)
    blossoms = bpy.data.objects.new("CherryBlossoms", mesh)
    bpy.context.scene.collection.objects.link(blossoms)
    return [tree, blossoms]


def build_all():
    objects = [build_torii()]
    objects += build_stone_lantern()
    objects += build_garden()
    objects += build_chochin()
    objects += build_wagasa()
    objects.append(build_engidai())
    objects.append(build_post())
    objects.append(build_bamboo())
    objects += build_cherry_tree()
    return objects
