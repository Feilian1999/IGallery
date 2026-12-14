"""The formal garden outside the main hall's door, in three.js coordinates (y up,
+z away from the hall): a terrace with a balustrade and urns, a gravel avenue
between clipped hedges and lanterns, a tiered fountain, and the tiling ground
textures (terrace paving, gravel, lawn). Laid out by src/gallery/scene/Outdoors.js.
"""
import math
import random

import bmesh
import bpy
from mathutils import Vector, noise

import gallery
import materials as M
from lib import G, Nodes, bake_set, bevel, box, link, plain_material, srgb, tube

TAU = 2 * math.pi


# --- geometry ------------------------------------------------------------------------------

def lathe(bm, profile, segments, lobes=0, depth=0.0, phase=0.0, y0=0.0):
    """Revolves (radius, height[, lobed]) rows around y. Rows marked lobed swell and
    shrink `lobes` times around, by `depth` of their radius (scallops, gadroons).
    Faces point to the right of the profile's direction in (radius, height): a profile
    that climbs faces out, one that comes back down on the inside faces in."""
    rings = []
    for row in profile:
        radius, height = row[0], row[1] + y0
        lobed = row[2] if len(row) > 2 else bool(lobes)
        ring = []
        for k in range(segments):
            angle = phase + TAU * k / segments
            r = radius * (1 + depth * math.cos(lobes * angle)) if lobed else radius
            ring.append(bm.verts.new(G(r * math.cos(angle), height, r * math.sin(angle))))
        rings.append(ring)
    for row, (a, b) in enumerate(zip(rings, rings[1:])):
        dr = profile[row + 1][0] - profile[row][0]
        dy = profile[row + 1][1] - profile[row][1]
        for i in range(segments):
            j = (i + 1) % segments
            quad = []
            for vert in (a[i], a[j], b[j], b[i]):
                if all((vert.co - other.co).length > 1e-7 for other in quad):
                    quad.append(vert)
            if len(quad) >= 3:
                try:
                    face = bm.faces.new(quad)
                except ValueError:
                    continue
                middle = TAU * (i + 0.5) / segments + phase
                want = G(dy * math.cos(middle), -dr, dy * math.sin(middle))
                face.normal_update()
                if face.normal.dot(want) < 0:
                    face.normal_flip()
    return rings


def rounded_mass(bm, half, power, cuts, base=0.0):
    """A superellipsoid of the given half sizes (three.js x, y, z) standing on y = base:
    power 2 is an ellipsoid, higher powers square it off like a clipped hedge."""
    geom = bmesh.ops.create_cube(bm, size=2.0)
    verts = geom["verts"]
    bmesh.ops.subdivide_edges(bm, edges=list({e for v in verts for e in v.link_edges}), cuts=cuts, use_grid_fill=True)
    hx, hy, hz = half
    scale = Vector((hx, hz, hy))  # Blender axes
    for vert in bm.verts:
        d = vert.co.normalized()
        s = (abs(d.x) ** power + abs(d.y) ** power + abs(d.z) ** power) ** (1 / power)
        vert.co = Vector((d.x / s * scale.x, d.y / s * scale.y, d.z / s * scale.z + hy + base))


def leafy(bm, amplitude, frequency, seed):
    """Pushes the surface in and out along its normals in soft clumps of leaves."""
    bm.normal_update()
    offset = Vector((seed * 7.1, seed * 3.3, seed * 5.7))
    for vert in bm.verts:
        p = vert.co * frequency + offset
        bump = 0.65 * noise.noise(p) + 0.35 * noise.noise(p * 2.7)
        vert.co += vert.normal * amplitude * bump


def spread(objects, step=6.0):
    """Moves objects apart for a bake so they don't shadow each other; returns an undo."""
    for i, obj in enumerate(objects):
        obj.location.x = i * step
    return lambda: [setattr(obj.location, "x", 0.0) for obj in objects]


# --- materials -----------------------------------------------------------------------------

def stone(name="GardenStone"):
    """Pale weathered limestone: mottled, pitted, streaked dark where rain runs down,
    a little moss at the foot, edges worn lighter."""
    n = Nodes(name)
    p = n.coords(1.0)
    mottle = n.ramp(n.noise(p, 2.2, 6.0, 0.6), 0.32, 0.68)
    grain = n.noise(p, 34.0, 4.0, 0.6)
    pits = n.ramp(n.voronoi(p, 48.0), 0.0, 0.06)
    streaks = n.ramp(n.noise(n.coords((4.0, 4.0, 0.5)), 2.5, 4.0, 0.6), 0.5, 0.75)
    low = n.ramp(n.height(), 1.4, 0.0)
    color = n.mix(srgb("#c9bca2"), srgb("#ebe2cf"), mottle)
    color = n.mix(color, srgb("#9d907a"), n.math("MULTIPLY", n.math("MULTIPLY", streaks, low), 0.55))
    moss = n.math("MULTIPLY", n.ramp(n.height(), 0.18, 0.0), n.ramp(n.noise(p, 6.0, 4.0), 0.4, 0.6))
    color = n.mix(color, srgb("#6c7550"), n.math("MULTIPLY", moss, 0.8))
    color = n.mix(color, srgb("#f4eee2"), n.math("MULTIPLY", n.edges(0.012), 0.45))
    color = n.mix(srgb("#7f7564"), color, n.math("ADD", 0.45, n.math("MULTIPLY", pits, 0.55)))
    height = n.math("ADD", n.math("MULTIPLY", grain, 0.5), n.math("MULTIPLY", pits, 0.5))
    return n.finish(color, 0.82, 0.0, n.bump(height, 0.35, 0.004))


def painted_iron(name="LampIron"):
    """Dark green-black paint over cast iron, worn back to metal on the edges."""
    n = Nodes(name)
    p = n.coords(1.0)
    color = n.mix(srgb("#18201c"), srgb("#2d3a32"), n.noise(p, 9.0, 4.0))
    worn = n.math("MULTIPLY", n.edges(0.006), n.ramp(n.noise(p, 18.0, 6.0), 0.45, 0.7))
    color = n.mix(color, srgb("#6b675c"), worn)
    return n.finish(color, n.mixf(0.42, 0.3, worn), n.mixf(0.3, 0.9, worn), n.bump(n.noise(p, 60.0, 4.0), 0.15, 0.002))


def voronoi_cells(n, vector, scale, feature="F1", w=None):
    node = n.new("ShaderNodeTexVoronoi", Scale=scale)
    node.feature = feature
    if w is not None:
        node.voronoi_dimensions = "4D"
        n.put(node.inputs["W"], w)
    n.tree.links.new(vector, node.inputs["Vector"])
    color = node.outputs.get("Color") if feature != "DISTANCE_TO_EDGE" else None
    return node.outputs["Distance"], color


def boxwood(name="Boxwood"):
    """Clipped box leaves: small leaves of slightly different greens with dark gaps
    between them, in clumps, catching light on top."""
    n = Nodes(name)
    p = n.coords(1.0)
    distance, cell = voronoi_cells(n, p, 34.0)
    edge, _ = voronoi_cells(n, p, 34.0, "DISTANCE_TO_EDGE")
    clumps = n.noise(p, 3.2, 4.0, 0.6)
    tone = n.math("ADD", n.math("MULTIPLY", n.bw(cell), 0.55), n.math("MULTIPLY", clumps, 0.45))
    color = n.mix(srgb("#2b4a24"), srgb("#73a04c"), n.ramp(tone, 0.25, 0.8))
    color = n.mix(color, srgb("#9cbf63"), n.math("MULTIPLY", n.ramp(n.up(), 0.2, 1.0), 0.3))
    color = n.mix(srgb("#132310"), color, n.ramp(edge, 0.0, 0.05))
    color = n.mix(srgb("#18291a"), color, n.ramp(clumps, 0.22, 0.48))
    height = n.math("ADD", n.ramp(edge, 0.0, 0.06), n.math("MULTIPLY", clumps, 0.8))
    return n.finish(color, 0.72, 0.0, n.bump(height, 0.6, 0.02))


# Ground textures tile: their noise is sampled on a torus in 4D (x and y each wound
# into a circle one tile around), so a repeat has no seam.

def torus(n, period, stretch=(1.0, 1.0)):
    texcoord = n.new("ShaderNodeTexCoord")
    split = n.new("ShaderNodeSeparateXYZ")
    n.tree.links.new(texcoord.outputs["Object"], split.inputs[0])
    radius = period / TAU
    parts = []
    for axis, s in (("X", stretch[0]), ("Y", stretch[1])):
        angle = n.math("MULTIPLY", split.outputs[axis], TAU / period)
        parts.append(n.math("MULTIPLY", n.math("COSINE", angle), radius * s))
        parts.append(n.math("MULTIPLY", n.math("SINE", angle), radius * s))
    combine = n.new("ShaderNodeCombineXYZ")
    for socket, value in zip(("X", "Y", "Z"), parts[:3]):
        n.put(combine.inputs[socket], value)
    return combine.outputs[0], parts[3], split


def tnoise(n, vector, w, scale, detail=4.0, roughness=0.55, distortion=0.0):
    node = n.new("ShaderNodeTexNoise", Scale=scale, Detail=detail, Roughness=roughness, Distortion=distortion)
    node.noise_dimensions = "4D"
    n.tree.links.new(vector, node.inputs["Vector"])
    n.put(node.inputs["W"], w)
    return node.outputs["Fac"]


TERRACE_TILE = 2.4
SLAB = (1.2, 0.6)


def terrace_paving(name="TerracePaving"):
    """Travertine slabs in half bond, each a little different, with fine streaks and
    pits and narrow joints."""
    n = Nodes(name)
    vector, w, split = torus(n, TERRACE_TILE, (1.0, 4.0))
    x, y = split.outputs["X"], split.outputs["Y"]
    row = n.math("FLOOR", n.math("DIVIDE", y, SLAB[1]))
    shifted = n.math("ADD", x, n.math("MULTIPLY", n.math("FRACT", n.math("MULTIPLY", row, 0.5)), SLAB[0]))
    column = n.math("FLOOR", n.math("DIVIDE", shifted, SLAB[0]))

    def to_joint(value, size):
        f = n.math("MULTIPLY", n.math("FRACT", n.math("DIVIDE", value, size)), size)
        return n.math("MINIMUM", f, n.math("SUBTRACT", size, f))

    joint = n.math("MINIMUM", to_joint(shifted, SLAB[0]), to_joint(y, SLAB[1]))
    solid = n.ramp(joint, 0.003, 0.01)
    slab_id = n.new("ShaderNodeCombineXYZ")
    n.put(slab_id.inputs["X"], n.math("FLOORED_MODULO", column, 2.0))
    n.put(slab_id.inputs["Y"], n.math("FLOORED_MODULO", row, 4.0))
    white = n.new("ShaderNodeTexWhiteNoise")
    white.noise_dimensions = "3D"
    n.tree.links.new(slab_id.outputs[0], white.inputs["Vector"])
    streak = tnoise(n, vector, w, 2.6, 6.0, 0.6)
    pits_vector, pits_w, _ = torus(n, TERRACE_TILE)
    pits, _ = voronoi_cells(n, pits_vector, 70.0, "F1", pits_w)
    pits = n.ramp(pits, 0.0, 0.07)
    tone = n.math("ADD", n.math("MULTIPLY", white.outputs["Value"], 0.5), n.math("MULTIPLY", streak, 0.6))
    color = n.mix(srgb("#c8b998"), srgb("#eee4cf"), n.ramp(tone, 0.25, 0.85))
    color = n.mix(srgb("#9a8d74"), color, n.math("ADD", 0.5, n.math("MULTIPLY", pits, 0.5)))
    color = n.mix(srgb("#8b8272"), color, solid)
    height = n.math("ADD", n.math("MULTIPLY", solid, 1.0), n.math("MULTIPLY", pits, 0.3))
    return n.finish(color, n.mixf(0.9, 0.62, solid), 0.0, n.bump(height, 0.5, 0.004))


GRAVEL_TILE = 2.0


def gravel(name="Gravel"):
    """Raked pea gravel: rounded stones of mixed buff and grey, dark between them."""
    n = Nodes(name)
    vector, w, _ = torus(n, GRAVEL_TILE)
    _, cell = voronoi_cells(n, vector, 30.0, "F1", w)
    edge, _ = voronoi_cells(n, vector, 30.0, "DISTANCE_TO_EDGE", w)
    _, small = voronoi_cells(n, vector, 62.0, "F1", w)
    small_edge, _ = voronoi_cells(n, vector, 62.0, "DISTANCE_TO_EDGE", w)
    tone = n.bw(cell)
    color = n.mix(srgb("#b6aa95"), srgb("#e6ddcb"), n.ramp(tone, 0.1, 0.9))
    color = n.mix(color, srgb("#8e8a84"), n.math("MULTIPLY", n.ramp(n.bw(small), 0.7, 0.9), 0.6))
    stones = n.math("MAXIMUM", n.ramp(edge, 0.0, 0.11), n.math("MULTIPLY", n.ramp(small_edge, 0.0, 0.12), 0.8))
    color = n.mix(srgb("#5f574c"), color, stones)
    patches = tnoise(n, vector, w, 0.9, 3.0)
    color = n.mix(color, srgb("#cfc4ae"), n.math("MULTIPLY", n.ramp(patches, 0.45, 0.7), 0.35))
    return n.finish(color, 0.92, 0.0, n.bump(stones, 0.8, 0.01))


LAWN_TILE = 4.8
STRIPE = 1.2


def lawn(name="Lawn"):
    """Mown lawn, neutral in hue (the scene tints it by season): fine blades, clumps,
    patches, and the light and dark stripes of the mower."""
    n = Nodes(name)
    vector, w, split = torus(n, LAWN_TILE)
    blades_vector, blades_w, _ = torus(n, LAWN_TILE, (1.0, 0.35))
    blades = tnoise(n, blades_vector, blades_w, 110.0, 2.0, 0.6)
    clumps = tnoise(n, vector, w, 7.0, 4.0, 0.6)
    patches = tnoise(n, vector, w, 0.8, 3.0, 0.55)
    stripe = n.math("FLOORED_MODULO", n.math("FLOOR", n.math("DIVIDE", split.outputs["X"], STRIPE)), 2.0)
    value = n.math("ADD", n.math("MULTIPLY", blades, 0.55), n.math("MULTIPLY", clumps, 0.3))
    value = n.math("ADD", value, n.math("MULTIPLY", patches, 0.25))
    value = n.math("ADD", value, n.math("MULTIPLY", stripe, 0.09))
    color = n.mix(srgb("#a9ae9f"), srgb("#ffffff"), n.ramp(value, 0.35, 1.05))
    return n.finish(color, 0.95, 0.0, n.bump(blades, 0.7, 0.01))


# --- pieces --------------------------------------------------------------------------------

FOUNTAIN_SEGMENTS = 72


def build_fountain(stone_mat, water_mat):
    """Two tiers over a scalloped basin, ending in a pine cone finial."""
    bm = bmesh.new()
    s = FOUNTAIN_SEGMENTS
    # basin: a step, the scalloped wall with its rim, and the floor
    lathe(bm, [(2.6, 0.0, False), (2.6, 0.08, False), (2.2, 0.08, False), (2.15, 0.1), (2.08, 0.14), (2.05, 0.18),
               (2.05, 0.4), (2.1, 0.44), (2.14, 0.5), (2.11, 0.54), (2.13, 0.57), (1.86, 0.57), (1.84, 0.54),
               (1.84, 0.16), (1.5, 0.14, False), (0.0, 0.14, False)], s, lobes=8, depth=0.035)
    # pedestal and the lower bowl
    lathe(bm, [(0.52, 0.14), (0.52, 0.22), (0.44, 0.26), (0.37, 0.34), (0.3, 0.42), (0.26, 0.56), (0.24, 0.9),
               (0.25, 1.0), (0.31, 1.04), (0.31, 1.1), (0.25, 1.14), (0.22, 1.22), (0.28, 1.3), (0.42, 1.37)], s)
    lathe(bm, [(0.42, 1.37), (0.72, 1.43), (1.0, 1.52), (1.2, 1.62), (1.32, 1.72), (1.37, 1.78), (1.35, 1.83),
               (1.25, 1.83), (1.21, 1.79), (0.9, 1.67), (0.5, 1.61, False), (0.0, 1.6, False)], s, lobes=16, depth=0.03)
    # the upper shaft and bowl
    lathe(bm, [(0.21, 1.6), (0.21, 1.66), (0.15, 1.72), (0.12, 1.86), (0.11, 2.1), (0.15, 2.15), (0.15, 2.2),
               (0.11, 2.25), (0.17, 2.31)], s)
    lathe(bm, [(0.17, 2.31), (0.32, 2.37), (0.5, 2.45), (0.62, 2.53), (0.67, 2.59), (0.65, 2.62), (0.57, 2.62),
               (0.53, 2.58), (0.3, 2.51, False), (0.0, 2.49, False)], s, lobes=12, depth=0.04)
    # pine cone
    lathe(bm, [(0.09, 2.49, False), (0.12, 2.55, False), (0.08, 2.6, False), (0.11, 2.66), (0.145, 2.74),
               (0.14, 2.82), (0.11, 2.89), (0.07, 2.95), (0.035, 2.99, False), (0.0, 3.01, False)], 40, lobes=10, depth=0.12)
    fountain = link("Fountain", bm, stone_mat, smooth_angle=50, recalc=False)

    water = bmesh.new()
    lathe(water, [(1.87, 0.5), (0.0, 0.5, False)], s, lobes=8, depth=0.035)
    lathe(water, [(1.24, 1.77), (0.0, 1.77, False)], s, lobes=16, depth=0.03)
    lathe(water, [(0.56, 2.57), (0.0, 2.57, False)], s, lobes=12, depth=0.04)
    water_obj = link("FountainWater", water, water_mat, recalc=False)
    return fountain, water_obj


BALUSTRADE = {"length": 2.0, "height": 0.95, "balusters": 6}


def build_balustrade(stone_mat):
    """One 2 m run of balustrade starting at x = 0: plinth, vase balusters, rail."""
    bm = bmesh.new()
    length = BALUSTRADE["length"]
    bevel(bm, box(bm, (length / 2, 0.08, 0), (length, 0.16, 0.42)), 0.012)
    bevel(bm, box(bm, (length / 2, 0.19, 0), (length, 0.06, 0.34)), 0.01)
    bevel(bm, box(bm, (length / 2, 0.82, 0), (length, 0.05, 0.32)), 0.01)
    bevel(bm, box(bm, (length / 2, 0.9, 0), (length, 0.11, 0.42)), 0.02)
    count = BALUSTRADE["balusters"]
    for i in range(count):
        x = length * (i + 0.5) / count
        rings = lathe(bm, [(0.075, 0.22), (0.075, 0.25), (0.055, 0.28), (0.065, 0.33), (0.105, 0.42), (0.115, 0.48),
                           (0.095, 0.56), (0.06, 0.65), (0.048, 0.7), (0.062, 0.73), (0.062, 0.76), (0.08, 0.79),
                           (0.08, 0.8)], 20)
        for ring in rings:
            for vert in ring:
                vert.co.x += x
    return link("Balustrade", bm, stone_mat, smooth_angle=40)


def build_pier(stone_mat):
    """A square pier that ends a balustrade or carries an urn."""
    bm = bmesh.new()
    lathe(bm, [(0.34, 0.0), (0.34, 0.18), (0.3, 0.22), (0.3, 0.88), (0.35, 0.92), (0.37, 0.95), (0.37, 1.02),
               (0.0, 1.02)], 4, phase=math.pi / 4)
    return link("Pier", bm, stone_mat, smooth_angle=40, recalc=False)


def build_urn(stone_mat):
    """A gadrooned campana urn, standing on y = 0."""
    bm = bmesh.new()
    lathe(bm, [(0.17, 0.0, False), (0.17, 0.05, False), (0.11, 0.09, False), (0.085, 0.16, False),
               (0.13, 0.21, False), (0.2, 0.27), (0.26, 0.36), (0.285, 0.46, False), (0.3, 0.56, False),
               (0.35, 0.62, False), (0.34, 0.67, False), (0.28, 0.67, False), (0.26, 0.62, False), (0.0, 0.58, False)],
          48, lobes=18, depth=0.07)
    return link("Urn", bm, stone_mat, smooth_angle=50, recalc=False)


def build_planter(stone_mat):
    """A square stone box for a topiary."""
    bm = bmesh.new()
    lathe(bm, [(0.62, 0.0), (0.62, 0.06), (0.58, 0.09), (0.58, 0.5), (0.66, 0.54), (0.66, 0.6), (0.56, 0.6),
               (0.56, 0.52), (0.0, 0.5)], 4, phase=math.pi / 4)
    return link("Planter", bm, stone_mat, smooth_angle=40, recalc=False)


def build_lamp(iron_mat, glass_mat):
    """A cast iron lantern on a fluted column, 3.7 m tall."""
    bm = bmesh.new()
    lathe(bm, [(0.26, 0.0), (0.26, 0.1), (0.21, 0.14), (0.18, 0.5), (0.21, 0.55), (0.21, 0.62), (0.13, 0.7),
               (0.09, 0.8), (0.0, 0.8)], 8, phase=math.pi / 8)
    lathe(bm, [(0.088, 0.8), (0.084, 1.6), (0.078, 2.4), (0.074, 2.6)], 24, lobes=12, depth=0.12)
    lathe(bm, [(0.074, 2.6), (0.105, 2.63), (0.105, 2.69), (0.08, 2.72), (0.12, 2.77), (0.17, 2.8), (0.17, 2.84),
               (0.0, 2.84)], 24)
    # four scrolls from the column up to the lantern's seat
    for k in range(4):
        angle = k * math.pi / 2 + math.pi / 4
        out = Vector((math.cos(angle), 0, math.sin(angle)))
        points = []
        for i in range(13):
            t = i / 12
            reach = 0.07 + 0.15 * math.sin(t * math.pi * 0.75)
            curl = 0.04 * math.sin(t * math.pi * 2) * (1 - t)
            points.append(out * (reach + curl) + Vector((0, 2.38 + 0.42 * t, 0)))
        tube(bm, points, [0.012] * len(points), sides=6)
    # lantern: frame, roof and finial (square, so four-sided lathes turned 45 degrees)
    for k in range(4):
        angle = k * math.pi / 2 + math.pi / 4
        c, s = math.cos(angle), math.sin(angle)
        tube(bm, [(0.165 * c, 2.84, 0.165 * s), (0.25 * c, 3.3, 0.25 * s)], [0.014, 0.014], sides=6)
    lathe(bm, [(0.26, 3.28), (0.3, 3.3), (0.31, 3.35), (0.24, 3.38), (0.12, 3.5), (0.06, 3.53), (0.0, 3.53)], 4,
          phase=math.pi / 4)
    lathe(bm, [(0.05, 3.53), (0.065, 3.58), (0.035, 3.63), (0.05, 3.67), (0.03, 3.72), (0.0, 3.74)], 12)
    lamp = link("LampPost", bm, iron_mat, smooth_angle=45)

    glass = bmesh.new()
    lathe(glass, [(0.16, 2.84), (0.25, 3.29)], 4, phase=math.pi / 4)
    glass_obj = link("LampGlass", glass, glass_mat, recalc=False)
    return lamp, glass_obj


def build_hedge(leaf_mat):
    """A 2 m length of clipped hedge, squared off with soft corners."""
    bm = bmesh.new()
    rounded_mass(bm, (1.02, 0.42, 0.33), 5.0, 18)
    leafy(bm, 0.035, 2.6, 1)
    return link("Hedge", bm, leaf_mat)


def build_topiary(leaf_mat):
    """A clipped cone, standing on y = 0."""
    bm = bmesh.new()
    lathe(bm, [(0.3, 0.0), (0.52, 0.1), (0.56, 0.3), (0.5, 0.6), (0.42, 0.95), (0.33, 1.3), (0.24, 1.6),
               (0.15, 1.85), (0.07, 2.02), (0.0, 2.1)], 28)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True)
    leafy(bm, 0.03, 3.0, 2)
    return link("Topiary", bm, leaf_mat)


def build_flowers(flower_mat):
    """The planting in the urns, and a round flowering shrub; both neutral, tinted by season."""
    rnd = random.Random(8)
    bm = bmesh.new()
    gallery.blob(bm, (0, 0.62, 0), 0.32, 0.75, rnd)
    for k in range(7):
        angle = k * TAU / 7 + rnd.uniform(-0.2, 0.2)
        reach = rnd.uniform(0.2, 0.3)
        gallery.blob(bm, (reach * math.cos(angle), rnd.uniform(0.6, 0.72), reach * math.sin(angle)), rnd.uniform(0.12, 0.17), 0.85, rnd)
    for k in range(4):
        angle = k * TAU / 4 + 0.5
        gallery.blob(bm, (0.33 * math.cos(angle), 0.5, 0.33 * math.sin(angle)), 0.1, 1.4, rnd)
    plants = link("UrnPlants", bm, flower_mat, flat=True)

    bm = bmesh.new()
    rounded_mass(bm, (0.62, 0.5, 0.62), 2.3, 10, base=-0.06)
    leafy(bm, 0.07, 2.4, 3)
    shrub = link("Shrub", bm, flower_mat)
    return plants, shrub


# --- the chest that holds the garden key ------------------------------------------------------

CHEST = {"width": 0.72, "height": 0.3, "depth": 0.46, "dome": 0.17}
# the lid turns on its back edge; the lid object's origin sits there
CHEST_HINGE = (0.0, CHEST["height"], -CHEST["depth"] / 2)


def _box(bm, center, size, index, round_by=0.0):
    before = set(bm.faces)
    verts = box(bm, center, size)
    if round_by:
        bevel(bm, verts, round_by)
    for face in set(bm.faces) - before:
        face.material_index = index


def _dome(bm, x0, x1, radius, squash, base, index, thickness=0.0):
    """Half a barrel along x over the chest, flattened by squash, standing on y = base."""
    rings = []
    for x in (x0, x1):
        ring = []
        for k in range(17):
            a = math.pi * k / 16
            r = radius + thickness
            ring.append(bm.verts.new(G(x, base + r * math.sin(a) * squash, r * math.cos(a))))
        rings.append(ring)
    faces = []
    for i in range(16):
        faces.append(bm.faces.new([rings[0][i], rings[0][i + 1], rings[1][i + 1], rings[1][i]]))
    faces.append(bm.faces.new(rings[0][::-1]))
    faces.append(bm.faces.new(rings[1]))
    for face in faces:
        face.material_index = index


def build_chest():
    """A small strapped chest of cedar boards: the body, and the domed lid apart so the
    scene can lift it."""
    wood, iron, brass = M.cedar("ChestWood", tint="#b4622e"), M.iron("ChestIron"), M.brass("ChestBrass")
    w, h, d, dome = CHEST["width"], CHEST["height"], CHEST["depth"], CHEST["dome"]
    bm = bmesh.new()
    _box(bm, (0, h / 2, 0), (w, h, d), 0, 0.008)
    _box(bm, (0, 0.02, 0), (w + 0.03, 0.04, d + 0.03), 1, 0.006)
    _box(bm, (0, h - 0.015, 0), (w + 0.02, 0.03, d + 0.02), 1, 0.005)
    for x in (-w * 0.33, w * 0.33):
        _box(bm, (x, h / 2, 0), (0.05, h + 0.004, d + 0.014), 1, 0.004)
    for sx in (-1, 1):
        for sz in (-1, 1):
            _box(bm, (sx * (w / 2 - 0.02), h / 2, sz * (d / 2 - 0.02)), (0.06, h + 0.01, 0.06), 1, 0.006)
    _box(bm, (0, h - 0.07, d / 2 + 0.008), (0.11, 0.12, 0.02), 2, 0.005)
    _box(bm, (0, h - 0.09, d / 2 + 0.02), (0.03, 0.04, 0.012), 1, 0.003)
    # a carrying handle at each end
    for sx in (-1, 1):
        before = set(bm.faces)
        tube(bm, [(sx * (w / 2 + 0.012), h * 0.55, -0.06), (sx * (w / 2 + 0.05), h * 0.62, 0.0), (sx * (w / 2 + 0.012), h * 0.55, 0.06)],
             [0.008, 0.008, 0.008], sides=6)
        for face in set(bm.faces) - before:
            face.material_index = 2
    body = link("Chest", bm, [wood, iron, brass], smooth_angle=40)

    bm = bmesh.new()
    _dome(bm, -w / 2, w / 2, d / 2, dome / (d / 2), h, 0)
    for x in (-w * 0.33, w * 0.33):
        _dome(bm, x - 0.025, x + 0.025, d / 2, dome / (d / 2), h, 1, 0.006)
    _dome(bm, -w / 2 - 0.01, -w / 2 + 0.03, d / 2, dome / (d / 2), h, 1, 0.006)
    _dome(bm, w / 2 - 0.03, w / 2 + 0.01, d / 2, dome / (d / 2), h, 1, 0.006)
    _box(bm, (0, h + 0.02, d / 2 + 0.008), (0.07, 0.09, 0.016), 2, 0.004)
    hx, hy, hz = CHEST_HINGE
    for vert in bm.verts:
        vert.co -= G(hx, hy, hz)
    lid = link("ChestLid", bm, [wood, iron, brass], smooth_angle=40)
    lid.location = G(hx, hy, hz)
    return body, lid


def tile(name, size, material):
    """A ground texture's repeat: a square of `size` meters with UVs 0..1 (Blender xy)."""
    bm = bmesh.new()
    corners = [Vector((0, 0, 0)), Vector((size, 0, 0)), Vector((size, size, 0)), Vector((0, size, 0))]
    face = bm.faces.new([bm.verts.new(c) for c in corners])
    uv = bm.loops.layers.uv.new("UVMap")
    for loop in face.loops:
        loop[uv].uv = (loop.vert.co.x / size, loop.vert.co.y / size)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build_all():
    stone_mat = stone()
    water_mat = plain_material("FountainWater", srgb("#5d8790"), 0.05)
    glass_mat = plain_material("LampGlass", srgb("#ffe2a6"), 0.1)

    fountain, water = build_fountain(stone_mat, water_mat)
    bake_set("Fountain", [fountain], 1024, ao_distance=0.8, ao_strength=0.65)

    stonework = [build_balustrade(stone_mat), build_pier(stone_mat), build_urn(stone_mat), build_planter(stone_mat)]
    undo = spread(stonework)
    bake_set("Stonework", stonework, 1024, ao_distance=0.6, ao_strength=0.8)
    undo()

    lamp, glass = build_lamp(painted_iron(), glass_mat)
    bake_set("Lamp", [lamp], 512, ao_distance=0.3, ao_strength=0.6)

    greens = [build_hedge(boxwood()), build_topiary(bpy.data.materials["Boxwood"])]
    undo = spread(greens)
    bake_set("Greens", greens, 1024, ao_distance=0.5, ao_strength=0.7)
    undo()

    flowers = list(build_flowers(gallery.foliage("GardenFlowersSrc")))
    undo = spread(flowers)
    bake_set("Flowers", flowers, 512, ao_distance=0.4, ao_strength=0.6)
    undo()

    chest = list(build_chest())
    bake_set("Chest", chest, 512, ao_distance=0.25, ao_strength=0.7)
    for obj in chest:
        obj.location = (0, 0, 0)

    tiles = []
    for name, size, material, resolution in (("TerraceTile", TERRACE_TILE, terrace_paving(), 1024),
                                             ("GravelTile", GRAVEL_TILE, gravel(), 512),
                                             ("LawnTile", LAWN_TILE, lawn(), 1024)):
        obj = tile(name, size, material)
        bake_set(name.replace("Tile", ""), [obj], resolution, ao_strength=0.0, ground=False, unwrap_first=False)
        tiles.append(obj)
    return [fountain, water] + stonework + [lamp, glass] + greens + flowers + chest + tiles
