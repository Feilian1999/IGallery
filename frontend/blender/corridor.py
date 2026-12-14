"""藝術走廊 Art corridor, for Blender 4.0 or later.

A barrel-vaulted gallery of identical bays. Each bay has:
  - fluted pilasters with a moulded base and a layered capital
  - a dentilled entablature, with a transverse rib and coffered vault above
  - niches with segmental heads and moulded surrounds, holding framed paintings
  - a stepped baseboard

The plaster is ivory, with a procedural relief: a diamond lattice with rosettes
on the walls, and interlaced rings on the niche backs. The floor is a cabochon
pattern in light and dark marble, and the trim is brushed champagne gold.

Run it in Blender (Text Editor > Run Script, or `blender --python corridor.py`),
then press F12. The script clears the open scene first.

To adjust the result:
  RELIEF_DENSITY             how many relief motifs per meter (1.0 is one lattice
                             cell every 0.6 m; 2.0 is twice as fine)
  RELIEF_STRENGTH            how deep the relief reads, from 0.15 to 0.25
  BAY_COUNT and BAY_LENGTH   the corridor's length is BAY_COUNT x BAY_LENGTH
                             (5 x 6.6 m = 33 m)
  HALF_WIDTH, SPRING, RISE   the half width, the height of the cornice, and
                             the rise of the vault above it

The website builds its corridor from the same code: build_models.py calls
build_web_kit(), which bakes one bay, the end walls, the stairs and a marble
tile into glTF.

Coordinates are Blender's: x runs across the corridor (east is +x), y runs
along it (north is +y, away from the entrance) and z is up.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

# --- parameters ----------------------------------------------------------------------------

BAY_COUNT = 5
BAY_LENGTH = 6.6
HALF_WIDTH = 4.0        # from the axis to the wall face
SPRING = 4.8            # top of the cornice, where the vault begins
RISE = 2.2              # vault crown above SPRING
RELIEF_DENSITY = 1.0
RELIEF_STRENGTH = 0.2
BEVEL_SEGMENTS = 3

PILASTER_WIDTH = 0.6
PILASTER_DEPTH = 0.2
NICHE_WIDTH = 5.0
NICHE_DEPTH = 0.4
NICHE_BOTTOM = 0.3
NICHE_TOP = 3.9         # at the niche's sides; the head rises NICHE_ARCH in the middle
NICHE_ARCH = 0.22
ENTABLATURE = 4.25      # underside of the architrave
END_THICKNESS = 0.4
DOOR = {"half": 1.5, "top": 3.4}
LUNETTE = {"half": 3.4, "bottom": 5.0, "rise": 1.75}
PORTAL_ARCH = {"half": 1.6, "bottom": 1.8, "spring": 4.1}
STAIRS = {"steps": 9, "rise": 0.2, "tread": 0.35, "half": 1.3, "landing": 1.7}
PLATFORM = {"radius": 1.7, "height": 0.22}
FLOOR_TILE = 0.8        # one light square; dark diamonds sit at its corners
WARM_3200K = (1.0, 0.56, 0.25)

HALF_BAY = BAY_LENGTH / 2
LENGTH = BAY_COUNT * BAY_LENGTH
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))


# --- geometry helpers ----------------------------------------------------------------------

def arc(cx, cy, r, a0, a1, n):
    """Points on a circle from a0 to a1 degrees."""
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def face(bm, points, expect):
    """A face through the points, turned so its normal agrees with `expect`."""
    verts = [p if isinstance(p, bmesh.types.BMVert) else bm.verts.new(p) for p in points]
    unique = list(dict.fromkeys(verts))
    if len(unique) < 3:
        return None
    try:
        f = bm.faces.new(unique)
    except ValueError:
        return None
    f.normal_update()
    if f.normal.dot(expect) < 0:
        f.normal_flip()
    return f


def sweep(bm, path, us, vs, profile, closed_profile=False, caps=False, closed_path=False):
    """Sweeps a profile of (u, v) points along a path. At each path point, u runs
    along us[i] and v along vs[i]. Profiles go counter-clockwise around their
    body (u right, v up), so a face's outside is (dv, -du). caps: "start",
    "end" or True for both."""
    rings = [[bm.verts.new(p + u_ * u + v_ * v) for u, v in profile] for p, u_, v_ in zip(path, us, vs)]
    count = len(profile)
    segments = range(count if closed_profile else count - 1)
    steps = [(k, k + 1) for k in range(len(rings) - 1)] + ([(len(rings) - 1, 0)] if closed_path else [])
    for k, n in steps:
        for i in segments:
            j = (i + 1) % count
            (u0, v0), (u1, v1) = profile[i], profile[j]
            expect = (us[k] + us[n]) * (v1 - v0) - (vs[k] + vs[n]) * (u1 - u0)
            face(bm, [rings[k][i], rings[k][j], rings[n][j], rings[n][i]], expect)
    if caps in (True, "start"):
        face(bm, rings[0], path[0] - path[1])
    if caps in (True, "end"):
        face(bm, rings[-1], path[-1] - path[-2])
    return rings


def mitred(path, up, closed=False):
    """For a path in a plane, the in-plane direction away from the swept body,
    cross(up, tangent), lengthened at corners so the offset stays even."""
    outs = []
    count = len(path)
    for i in range(count):
        normals = []
        if i > 0 or closed:
            normals.append(up.cross((path[i] - path[i - 1]).normalized()).normalized())
        if i < count - 1 or closed:
            normals.append(up.cross((path[(i + 1) % count] - path[i]).normalized()).normalized())
        m = sum(normals, Vector()).normalized()
        outs.append(m / max(0.3, m.dot(normals[0])))
    return outs


def lathe(bm, center, axis, profile, segments=32, lobes=0, lobe_depth=0.0):
    """Revolves a counter-clockwise (radius, height) profile around an axis."""
    axis = axis.normalized()
    t1 = axis.orthogonal().normalized()
    t2 = axis.cross(t1)
    rings = []
    for s in range(segments):
        phi = 2 * math.pi * s / segments
        radial = t1 * math.cos(phi) + t2 * math.sin(phi)
        bulge = 1 + lobe_depth * math.cos(lobes * phi) if lobes else 1
        rings.append((radial, [center + radial * r * bulge + axis * h for r, h in profile]))
    verts = [[bm.verts.new(p) for p in ring] for _, ring in rings]
    for s in range(segments):
        t = (s + 1) % segments
        for i in range(len(profile) - 1):
            (r0, h0), (r1, h1) = profile[i], profile[i + 1]
            radial = rings[s][0] + rings[t][0]
            face(bm, [verts[s][i], verts[s][i + 1], verts[t][i + 1], verts[t][i]], radial * (h1 - h0) - axis * (r1 - r0))


def box(bm, lo, hi):
    """An axis-aligned box from corner lo to corner hi."""
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    c = [Vector((x, y, z)) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    for idx, n in (((0, 1, 3, 2), -Z), ((4, 5, 7, 6), Z), ((0, 1, 5, 4), -Y), ((2, 3, 7, 6), Y), ((0, 2, 6, 4), -X), ((1, 3, 7, 5), X)):
        face(bm, [c[i] for i in idx], n)


def wall_face(bm, plane, columns, top, holes, expect):
    """A flat wall in its own (a, z) coordinates, with holes in it. `plane` maps
    (a, z) to 3D, `columns` are the a values to cut at, `top(a)` is the wall's
    upper edge, and each hole is (a0, a1, bottom(a), top(a))."""
    for a0, a1 in zip(columns, columns[1:]):
        mid = (a0 + a1) / 2
        cuts = sorted((h for h in holes if h[0] <= mid <= h[1]), key=lambda h: h[2](mid))
        lower = lambda a: 0.0  # noqa: E731
        for hole in cuts + [None]:
            upper = hole[2] if hole else top
            if upper(mid) - lower(mid) > 1e-4:
                face(bm, [plane(a0, lower(a0)), plane(a1, lower(a1)), plane(a1, upper(a1)), plane(a0, upper(a0))], expect)
            if hole:
                lower = hole[3]


def spaced(a, b, step):
    n = max(1, math.ceil(abs(b - a) / step))
    return [a + (b - a) * i / n for i in range(n + 1)]


# --- the vault -------------------------------------------------------------------------------

def vault_point(theta):
    """The vault surface at angle theta, from 0 at the east springing to pi/2 at the crown."""
    return Vector((HALF_WIDTH * math.cos(theta), 0, SPRING + RISE * math.sin(theta)))


def vault_inward(theta):
    """Unit normal of the vault surface, pointing down into the corridor."""
    return -Vector((math.cos(theta) / HALF_WIDTH, 0, math.sin(theta) / RISE)).normalized()


def _arc_table(steps=600):
    table = [(0.0, 0.0)]
    for i in range(1, steps + 1):
        a, b = math.pi / 2 * (i - 1) / steps, math.pi / 2 * i / steps
        table.append((b, table[-1][1] + (vault_point(b) - vault_point(a)).length))
    return table


ARC = _arc_table()
ARC_LENGTH = ARC[-1][1]


def theta_at(s):
    """The angle at arc length s from the springing."""
    for (t0, s0), (t1, s1) in zip(ARC, ARC[1:]):
        if s <= s1:
            return t0 + (t1 - t0) * (s - s0) / max(1e-9, s1 - s0)
    return math.pi / 2


# --- one bay, east half, north quarter (mirrored to make the rest) ----------------------------

def niche_top(a):
    """Height of the niche's segmental head at distance a from its center."""
    half = NICHE_WIDTH / 2
    radius = (half ** 2 + NICHE_ARCH ** 2) / (2 * NICHE_ARCH)
    return NICHE_TOP + NICHE_ARCH - radius + math.sqrt(max(0.0, radius ** 2 - a ** 2))


BASEBOARD = [(0, 0), (0.045, 0), (0.045, 0.12), (0.038, 0.125), (0.038, 0.15), (0.03, 0.16),
             (0.024, 0.18), (0.018, 0.195), (0.01, 0.21), (0.006, 0.22), (0, 0.22)]
PILASTER_BASE = [(0, 0), (0.075, 0), (0.075, 0.15), (0.065, 0.16)] + arc(0.03, 0.205, 0.045, -90, 90, 10)[1:] + [
    (0.02, 0.25), (0.02, 0.27), (0.012, 0.28), (0.01, 0.29)] + arc(0.012, 0.31, 0.016, -90, 90, 6) + [(0, 0.34)]
CAPITAL = [(0, 3.83), (0, 3.95)] + arc(0, 4.03, 0.07, -90, 0, 8)[1:] + [
    (0.075, 4.035), (0.075, 4.05), (0.095, 4.06), (0.095, 4.2), (0.085, 4.21), (0.085, 4.25), (0, 4.25)]
ASTRAGAL = [(0, 3.80), (0.012, 3.80)] + arc(0.012, 3.815, 0.015, -90, 90, 6)[1:] + [(0, 3.83)]
ENTABLATURE_PROFILE = [
    (0, ENTABLATURE), (0.215, ENTABLATURE), (0.215, 4.33), (0.225, 4.335), (0.225, 4.42),
    (0.24, 4.43), (0.24, 4.445), (0.205, 4.455), (0.205, 4.60)] + arc(0.205, 4.66, 0.06, -90, 0, 6)[1:] + [
    (0.265, 4.70), (0.37, 4.70), (0.37, 4.755), (0.378, 4.76), (0.388, 4.765), (0.396, 4.775),
    (0.401, 4.79), (0.405, SPRING), (0, SPRING)]
SURROUND = [(0.16, 0), (0.16, 0.02), (0.13, 0.032), (0.1, 0.038), (0.085, 0.05), (0.06, 0.055),
            (0.045, 0.068), (0.0, 0.07), (0.0, 0)]
SILL = [(-NICHE_DEPTH, 0.22), (0.05, 0.22), (0.05, 0.24), (0.062, 0.25), (0.07, 0.265), (0.068, 0.285), (0.06, NICHE_BOTTOM),
        (-NICHE_DEPTH, NICHE_BOTTOM)]
RIB = [(0.3, 0.0), (0.29, 0.03), (0.275, 0.05), (0.275, 0.11), (0.262, 0.125), (0.255, 0.15), (0.245, 0.165),
       (0.24, 0.17), (0.0, 0.17)]
ROSETTE = [(0.2, 0), (0.19, 0.022), (0.16, 0.032), (0.13, 0.03), (0.1, 0.042), (0.065, 0.055), (0.035, 0.066), (0.0, 0.07)]


def half_round(center, radius, n=6):
    """A bead standing out along +u."""
    return arc(center[0], center[1], radius, -90, 90, n)


def bead(center, radius, n=8):
    """A bead standing out along +v."""
    return arc(center[0], center[1], radius, 0, 180, n)


def build_quarter(parts):
    """The north quarter of one bay's east half (x > 0, 0 < y < HALF_BAY), into
    the bmeshes in `parts`: wall, trim, niche, gold, lamp."""
    W = HALF_WIDTH
    half = NICHE_WIDTH / 2
    edge = HALF_BAY - PILASTER_WIDTH / 2
    into = -X  # toward the corridor
    wall, trim, niche, gold, lamp = (parts[k] for k in ("wall", "trim", "niche", "gold", "lamp"))

    # wall face, cut by the niche
    columns = spaced(0, half, 0.2) + [HALF_BAY]
    wall_face(wall, lambda a, z: Vector((W, a, z)), columns, lambda a: ENTABLATURE,
              [(-half, half, lambda a: NICHE_BOTTOM, niche_top)], into)

    # niche: reveals, soffit and back
    arch = [(a, niche_top(a)) for a in spaced(half, 0, 0.2)]
    outline = [(half, NICHE_BOTTOM)] + arch
    for (a0, z0), (a1, z1) in zip(outline, outline[1:]):
        middle = Vector((0, (a0 + a1) / 2, (z0 + z1) / 2))
        toward = Vector((0, -middle.y, 2.0 - middle.z))
        face(trim, [Vector((W, a0, z0)), Vector((W, a1, z1)), Vector((W + NICHE_DEPTH, a1, z1)), Vector((W + NICHE_DEPTH, a0, z0))], toward)
    face(niche, [Vector((W + NICHE_DEPTH, a, z)) for a, z in [(0, NICHE_BOTTOM)] + outline], into)

    # moulded surround and its gilded inner bead, then the sill
    path = [Vector((W, a, z)) for a, z in outline]
    path[0] = Vector((W, half, NICHE_BOTTOM))
    outs = mitred(path, into)
    sweep(trim, path, outs, [into] * len(path), SURROUND)
    sweep(gold, path, outs, [into] * len(path), bead((0.012, 0.066), 0.011))
    sweep(trim, [Vector((W, 0, 0)), Vector((W, half + 0.17, 0))], [into] * 2, [Z] * 2, SILL, caps="end")

    # a concealed picture light along the head of the niche
    bar = NICHE_TOP - 0.03
    box(gold, (W + 0.035, 0, bar - 0.035), (W + 0.085, half - 0.3, bar))
    box(lamp, (W + 0.04, 0, bar - 0.037), (W + 0.08, half - 0.31, bar - 0.035))

    # baseboard up to the pilaster
    sweep(trim, [Vector((W, 0, 0)), Vector((W, edge, 0))], [into] * 2, [Z] * 2, BASEBOARD)

    # half a pilaster at the bay's end: base, fluted shaft, gilded astragal, capital
    plan = [Vector((W, edge, 0)), Vector((W - PILASTER_DEPTH, edge, 0)), Vector((W - PILASTER_DEPTH, HALF_BAY, 0))]
    outs = mitred(plan, Z)
    sweep(trim, plan, outs, [Z] * 3, PILASTER_BASE)
    sweep(trim, plan, outs, [Z] * 3, CAPITAL)
    sweep(gold, plan, outs, [Z] * 3, ASTRAGAL)
    shaft = (PILASTER_BASE[-1][1], ASTRAGAL[0][1])
    face(trim, [Vector((W, edge, shaft[0])), Vector((W - PILASTER_DEPTH, edge, shaft[0])),
                Vector((W - PILASTER_DEPTH, edge, shaft[1])), Vector((W, edge, shaft[1]))], -Y)
    flute_radius = 0.045
    centers = [HALF_BAY - 0.23, HALF_BAY - 0.115, HALF_BAY]

    def depth(y):
        return max([0.0] + [math.sqrt(max(0.0, flute_radius ** 2 - (y - c) ** 2)) * 0.8 for c in centers])

    ys = spaced(edge, HALF_BAY, 0.006)
    rows = [(shaft[0], 0), (shaft[0] + 0.09, 1), (shaft[1] - 0.09, 1), (shaft[1], 0)]
    grid = [[Vector((W - PILASTER_DEPTH + depth(y) * k, y, z)) for y in ys] for z, k in rows]
    for r in range(len(rows) - 1):
        for i in range(len(ys) - 1):
            face(trim, [grid[r][i], grid[r][i + 1], grid[r + 1][i + 1], grid[r + 1][i]], into)

    # entablature with dentils and a gilded bead under the bed moulding
    run = [Vector((W, 0, 0)), Vector((W, HALF_BAY, 0))]
    sweep(trim, run, [into] * 2, [Z] * 2, ENTABLATURE_PROFILE)
    sweep(gold, run, [into] * 2, [Z] * 2, half_round((0.205, 4.6), 0.012))
    y = 0.05
    while y + 0.03 < HALF_BAY:
        box(trim, (W - 0.31, y - 0.03, 4.66), (W - 0.265, y + 0.03, 4.70))
        y += 0.1

    # vault with coffers, from the springing to the crown
    band, rows_count, frame = 0.4, 3, 0.07
    pitch = (ARC_LENGTH - band) / rows_count
    row_spans = [(band + k * pitch + frame, band + (k + 1) * pitch - frame) for k in range(rows_count)]
    col_spans = [(frame, 1.5 - frame), (1.5 + frame, 3.0 - frame)]
    s_lines = sorted(set([0.0, band, ARC_LENGTH] + [s for span in row_spans for s in span]))
    s_values = []
    for a, b in zip(s_lines, s_lines[1:]):
        s_values += spaced(a, b, 0.18)[:-1]
    s_values.append(ARC_LENGTH)
    y_values = sorted(set([0.0, HALF_BAY, 3.0] + [y for span in col_spans for y in span]))
    verts = [[trim.verts.new(vault_point(theta_at(s)) + Y * y) for y in y_values] for s in s_values]
    coffers = {}
    for i in range(len(s_values) - 1):
        for j in range(len(y_values) - 1):
            s_mid, y_mid = (s_values[i] + s_values[i + 1]) / 2, (y_values[j] + y_values[j + 1]) / 2
            f = face(trim, [verts[i][j], verts[i][j + 1], verts[i + 1][j + 1], verts[i + 1][j]], vault_inward(theta_at(s_mid)))
            for r, (s0, s1) in enumerate(row_spans):
                for c, (y0, y1) in enumerate(col_spans):
                    if s0 < s_mid < s1 and y0 < y_mid < y1:
                        coffers.setdefault((r, c), []).append(f)
    for group in coffers.values():
        merged = bmesh.ops.dissolve_faces(trim, faces=group)["region"][0]
        bmesh.ops.inset_individual(trim, faces=[merged], thickness=0.06, depth=-0.045, use_even_offset=True)
        bmesh.ops.inset_individual(trim, faces=[merged], thickness=0.07, depth=-0.06, use_even_offset=True)
        merged.normal_update()
        lathe(gold, merged.calc_center_median(), merged.normal, ROSETTE, segments=32, lobes=8, lobe_depth=0.16)

    # half of the transverse rib over the pilaster
    thetas = [theta_at(s) for s in spaced(0, ARC_LENGTH, 0.12)]
    sweep(trim, [vault_point(t) + Y * HALF_BAY for t in thetas], [-Y] * len(thetas), [vault_inward(t) for t in thetas], RIB)


def mirror(bm, axis):
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.mirror(bm, geom=geom, axis=axis, merge_dist=0.0005)


def build_bay():
    """One bay's east half, centered on y = 0. Returns {part: bmesh}."""
    parts = {k: bmesh.new() for k in ("wall", "trim", "niche", "gold", "lamp")}
    build_quarter(parts)
    for bm in parts.values():
        mirror(bm, "Y")
    return parts


# --- end walls ---------------------------------------------------------------------------------

def vault_height(x):
    return SPRING + RISE * math.sqrt(max(0.0, 1 - (x / HALF_WIDTH) ** 2))


def build_south_end(parts):
    """The entrance wall at y = -LENGTH/2: a door with a hooded surround, a
    lunette window in the vault's end, and a pedimented front outside."""
    trim, gold, wall, glass = (parts[k] for k in ("trim", "gold", "wall", "glass"))
    y0 = -LENGTH / 2
    inner, outer = (lambda a, z: Vector((a, y0, z))), (lambda a, z: Vector((a, y0 - END_THICKNESS, z)))
    W, d, lun = HALF_WIDTH, DOOR, LUNETTE

    def lunette_top(a):
        return lun["bottom"] + lun["rise"] * math.sqrt(max(0.0, 1 - (a / lun["half"]) ** 2))

    holes = [(-d["half"], d["half"], lambda a: 0.0, lambda a: d["top"]),
             (-lun["half"], lun["half"], lambda a: lun["bottom"], lunette_top)]
    columns = sorted(set(spaced(-W, W, 0.2) + [-d["half"], d["half"], -lun["half"], lun["half"]]))
    wall_face(wall, inner, columns, vault_height, holes, Y)

    # outside: a front a little wider than the corridor, with a pediment
    front = 4.6

    def gable(a):
        return 7.3 + 1.5 * (1 - abs(a) / front)

    columns = sorted(set(spaced(-front, front, 0.2) + [-d["half"], d["half"], -lun["half"], lun["half"]]))
    wall_face(wall, outer, columns, gable, holes, -Y)
    for sign in (-1, 1):
        face(wall, [Vector((sign * front, y0 - END_THICKNESS, 0)), Vector((sign * front, y0, 0)),
                    Vector((sign * front, y0, gable(sign * front))), Vector((sign * front, y0 - END_THICKNESS, gable(sign * front)))], X * sign)
    # reveals through the wall's thickness
    door_path = [(-d["half"], 0), (-d["half"], d["top"]), (d["half"], d["top"]), (d["half"], 0)]
    for (a0, z0), (a1, z1) in zip(door_path, door_path[1:]):
        face(trim, [inner(a0, z0), inner(a1, z1), outer(a1, z1), outer(a0, z0)], Vector((-(a0 + a1) / 2, 0, 1.5 - (z0 + z1) / 2)))
    rim = [(a, lunette_top(a)) for a in spaced(lun["half"], -lun["half"], 0.15)]
    for (a0, z0), (a1, z1) in zip(rim, rim[1:] + rim[:1]):
        face(trim, [inner(a0, z0), inner(a1, z1), outer(a1, z1), outer(a0, z0)], Vector((-(a0 + a1) / 2, 0, lun["bottom"] + 0.6 - (z0 + z1) / 2)))

    # door surround and hood, inside
    path = [inner(a, z) for a, z in door_path[::-1]]
    outs = mitred(path, Y)
    sweep(trim, path, outs, [Y] * 4, [(u * 1.4, v * 1.3) for u, v in SURROUND])
    sweep(gold, path, outs, [Y] * 4, bead((0.016, 0.087), 0.012))
    hood = [(0, 0), (0.06, 0), (0.06, 0.16), (0.075, 0.17)] + arc(0.075, 0.2, 0.03, -90, 0, 5)[1:] + [
        (0.17, 0.23), (0.17, 0.27), (0.19, 0.29), (0.2, 0.31), (0, 0.31)]
    run = [inner(-d["half"] - 0.4, 0) + Z * (d["top"] + 0.24), inner(d["half"] + 0.4, 0) + Z * (d["top"] + 0.24)]
    sweep(trim, run, [Y] * 2, [Z] * 2, hood, caps=True)

    # lunette: moulded archivolt, sill, bronze glazing bars and glass
    path = [inner(a, z) for a, z in rim]
    sweep(trim, path, mitred(path, Y), [Y] * len(path), SURROUND)
    sill = [(0, -0.12), (0.1, -0.12), (0.1, -0.06), (0.12, -0.04), (0.12, 0), (0, 0)]
    sweep(trim, [inner(-lun["half"] - 0.2, lun["bottom"]), inner(lun["half"] + 0.2, lun["bottom"])], [Y] * 2, [Z] * 2, sill, caps=True)
    bar = [(-0.02, -0.02), (0.02, -0.02), (0.02, 0.02), (-0.02, 0.02)]
    pane = y0 - END_THICKNESS / 2
    hub = Vector((0, pane, lun["bottom"]))
    for k in range(1, 6):
        angle = math.pi * k / 6
        a, z = lun["half"] * math.cos(angle), lun["rise"] * math.sin(angle)
        tip = Vector((a, pane, lun["bottom"] + z))
        direction = (tip - hub).normalized()
        side = direction.cross(Y).normalized()
        sweep(gold, [hub, tip], [side] * 2, [Y] * 2, bar, closed_profile=True)
    ring = [Vector((lun["half"] * 0.42 * math.cos(t), pane, lun["bottom"] + lun["rise"] * 0.42 * math.sin(t)))
            for t in [math.pi * i / 24 for i in range(25)]]
    sweep(gold, ring, mitred(ring, Y), [Y] * len(ring), bar, closed_profile=True)
    face(glass, [Vector((a, pane, z)) for a, z in rim], Y)

    # entablature and baseboard carried across the wall, outside the door
    for a0, a1 in ((-W, -d["half"] - 0.25), (d["half"] + 0.25, W)):
        sweep(trim, [inner(a0, 0), inner(a1, 0)], [Y] * 2, [Z] * 2, BASEBOARD)
    sweep(trim, [inner(-W, 0), inner(W, 0)], [Y] * 2, [Z] * 2, ENTABLATURE_PROFILE)

    # outside: cornice under the pediment and a plinth
    cornice = [(0, 0), (0.12, 0), (0.12, 0.08), (0.2, 0.12), (0.26, 0.2), (0.3, 0.3), (0, 0.3)]
    sweep(trim, [outer(front + 0.3, 7.0), outer(-front - 0.3, 7.0)], [-Y] * 2, [Z] * 2, cornice, caps=True)
    for sign in (-1, 1):
        rake = [outer(0, gable(0)), outer(sign * (front + 0.3), gable(sign * front) - 0.15)]
        if sign > 0:
            rake.reverse()
        sweep(trim, rake, [-Y] * 2, [mitred(rake, -Y)[0].cross(Y).normalized() * -1] * 2, [(0, 0), (0.2, 0), (0.2, 0.18), (0, 0.18)], caps=True)
    sweep(trim, [outer(front, 0), outer(-front, 0)], [-Y] * 2, [Z] * 2, [(0, 0), (0.1, 0), (0.1, 0.45), (0.06, 0.5), (0, 0.5)], caps=True)


def build_north_end(parts):
    """The far wall at y = LENGTH/2: an arched recess for the portal at the
    top of the stairs, with the entablature broken around it."""
    trim, wall, gold, niche = (parts[k] for k in ("trim", "wall", "gold", "niche"))
    y0 = LENGTH / 2
    plane = lambda a, z: Vector((a, y0, z))  # noqa: E731
    W, p = HALF_WIDTH, PORTAL_ARCH
    depth = 0.3

    def recess_top(a):
        return p["spring"] + math.sqrt(max(0.0, p["half"] ** 2 - a ** 2))

    columns = sorted(set(spaced(-W, W, 0.2) + spaced(-p["half"], p["half"], 0.1)))
    wall_face(wall, plane, columns, vault_height, [(-p["half"], p["half"], lambda a: p["bottom"], recess_top)], -Y)
    outline = [(-p["half"], p["bottom"])] + [(a, recess_top(a)) for a in spaced(-p["half"], p["half"], 0.1)] + [(p["half"], p["bottom"])]
    for (a0, z0), (a1, z1) in zip(outline, outline[1:]):
        face(trim, [plane(a0, z0), plane(a1, z1), plane(a1, z1) + Y * depth, plane(a0, z0) + Y * depth],
             Vector((-(a0 + a1) / 2, 0, 3.4 - (z0 + z1) / 2)))
    face(niche, [plane(a, z) + Y * depth for a, z in outline], -Y)
    path = [plane(a, z) for a, z in outline]
    outs = mitred(path, -Y)
    sweep(trim, path, outs, [-Y] * len(path), [(u * 1.5, v * 1.5) for u, v in SURROUND])
    sweep(gold, path, outs, [-Y] * len(path), bead((0.018, 0.1), 0.014))
    key = recess_top(0)
    box(trim, (-0.18, y0 - 0.16, key - 0.05), (0.18, y0, key + 0.42))
    for a0, a1 in ((-W, -p["half"] - 0.3), (p["half"] + 0.3, W)):
        sweep(trim, [plane(a1, 0), plane(a0, 0)], [-Y] * 2, [Z] * 2, ENTABLATURE_PROFILE, caps=True)
    for a0, a1 in ((-W, -STAIRS["half"] - 0.2), (STAIRS["half"] + 0.2, W)):
        sweep(trim, [plane(a1, 0), plane(a0, 0)], [-Y] * 2, [Z] * 2, BASEBOARD)


# --- stairs and the platform ---------------------------------------------------------------------

def build_stairs(parts):
    """A marble flight rising north to a landing against the north wall, between
    parapets with gilded handrails."""
    marble, trim, gold = parts["marble"], parts["trim"], parts["gold"]
    s = STAIRS
    wall = LENGTH / 2
    landing = wall - s["landing"]
    foot = landing - s["steps"] * s["tread"]
    top = s["steps"] * s["rise"]
    # the flight's side silhouette in (u = distance north from the foot, v = height), counter-clockwise
    profile = [(wall - foot, 0), (wall - foot, top), (landing - foot, top)]
    for i in reversed(range(s["steps"])):
        front = i * s["tread"]
        z = (i + 1) * s["rise"]
        profile += [(front - 0.03, z), (front - 0.035, z - 0.01), (front - 0.035, z - 0.03), (front - 0.02, z - 0.045), (front, z - 0.05),
                    (front, i * s["rise"])]
    flight = [Vector((s["half"], foot, 0)), Vector((-s["half"], foot, 0))]
    sweep(marble, flight, [Y] * 2, [Z] * 2, profile, closed_profile=True, caps=True)
    # parapets
    outline = [(-0.25, 0), (wall - foot, 0), (wall - foot, top + 0.95), (landing - foot, top + 0.95), (0, 0.95), (-0.25, 0.95)]
    circle = [(0.035 * math.cos(t), 0.035 * math.sin(t)) for t in [2 * math.pi * k / 12 for k in range(12)]]
    for sign in (-1, 1):
        run = [Vector((sign * (s["half"] + 0.2), foot, 0)), Vector((sign * s["half"], foot, 0))]
        sweep(trim, run, [Y] * 2, [Z] * 2, outline, closed_profile=True, caps=True)
        x = sign * (s["half"] + 0.1)
        rail = [Vector((x, foot - 0.25, 1.0)), Vector((x, foot, 1.0)), Vector((x, landing, top + 1.0)), Vector((x, wall, top + 1.0))]
        sweep(gold, rail, [X] * len(rail), [Z] * len(rail), circle, closed_profile=True)


def build_platform(parts):
    """The round plinth under the floating centerpiece, in dark marble."""
    r, h = PLATFORM["radius"], PLATFORM["height"]
    profile = [(0, 0), (r + 0.06, 0), (r + 0.06, 0.04), (r + 0.05, 0.05)] + arc(r + 0.03, 0.08, 0.03, -90, 90, 8)[1:] + [
        (r + 0.02, 0.12), (r + 0.01, 0.15), (r + 0.01, h - 0.02)] + arc(r - 0.01, h - 0.02, 0.02, 0, 90, 4)[1:] + [(0, h)]
    lathe(parts["dark"], Vector((0, 0, 0)), Z, profile, segments=96)


# --- materials -----------------------------------------------------------------------------------

SOCKETS = {}


class Shader:
    """A small builder over one material's node tree that ends in a Principled BSDF."""

    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.bsdf = next(n for n in self.tree.nodes if n.type == "BSDF_PRINCIPLED")
        self.out = next(n for n in self.tree.nodes if n.type == "OUTPUT_MATERIAL")

    def node(self, kind, **inputs):
        node = self.tree.nodes.new(kind)
        for key, value in inputs.items():
            self.put(node.inputs[key], value)
        return node

    def put(self, socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, socket)
        elif isinstance(value, (tuple, list)) and len(value) == 3 and socket.type == "RGBA":
            socket.default_value = (*value, 1.0)
        else:
            socket.default_value = value

    def xyz(self):
        coord = self.node("ShaderNodeTexCoord")
        split = self.node("ShaderNodeSeparateXYZ")
        self.tree.links.new(coord.outputs["Object"], split.inputs[0])
        return split.outputs

    def vec(self, x, y, z=0.0):
        node = self.node("ShaderNodeCombineXYZ", X=x, Y=y, Z=z)
        return node.outputs[0]

    def math(self, op, a, b=0.0):
        node = self.tree.nodes.new("ShaderNodeMath")
        node.operation = op
        self.put(node.inputs[0], a)
        self.put(node.inputs[1], b)
        return node.outputs[0]

    def smooth(self, value, lo, hi):
        """0 at lo, 1 at hi, smoothly (lo may be above hi)."""
        node = self.node("ShaderNodeMapRange", **{"From Min": lo, "From Max": hi})
        node.interpolation_type = "SMOOTHSTEP"
        self.put(node.inputs["Value"], value)
        return node.outputs["Result"]

    def line_distance(self, value):
        """Distance from value to the nearest whole number, 0..0.5."""
        return self.math("SUBTRACT", 0.5, self.math("ABSOLUTE", self.math("SUBTRACT", self.math("FRACT", value), 0.5)))

    def voronoi_grid(self, vector):
        """Distance to the nearest whole-number lattice point: a Voronoi texture with no randomness."""
        node = self.node("ShaderNodeTexVoronoi", Scale=1.0, Randomness=0.0)
        self.put(node.inputs["Vector"], vector)
        return node.outputs["Distance"]

    def wave(self, vector, scale, distortion, detail=6.0, direction="DIAGONAL"):
        node = self.node("ShaderNodeTexWave", Scale=scale, Distortion=distortion, Detail=detail)
        node.wave_type = "BANDS"
        node.bands_direction = direction
        node.wave_profile = "SIN"
        self.put(node.inputs["Vector"], vector)
        return node.outputs["Fac"]

    def noise(self, vector, scale, detail=4.0, distortion=0.0):
        node = self.node("ShaderNodeTexNoise", Scale=scale, Detail=detail, Distortion=distortion)
        self.put(node.inputs["Vector"], vector)
        return node.outputs["Fac"]

    def veins(self, vector, scale, width):
        """Branching veins: where a distorted noise crosses its midpoint."""
        ridge = self.math("ABSOLUTE", self.math("SUBTRACT", self.noise(vector, scale, 8.0, 1.2), 0.5))
        return self.smooth(ridge, width, 0.0)

    def mix(self, a, b, factor):
        node = self.tree.nodes.new("ShaderNodeMix")
        node.data_type = "RGBA"
        sockets = {s.identifier: s for s in node.inputs}
        self.put(sockets["Factor_Float"], factor)
        self.put(sockets["A_Color"], a)
        self.put(sockets["B_Color"], b)
        return next(s for s in node.outputs if s.identifier == "Result_Color")

    def bump(self, height, strength, distance):
        node = self.node("ShaderNodeBump", Strength=strength, Distance=distance)
        self.put(node.inputs["Height"], height)
        return node.outputs["Normal"]

    def finish(self, color, rough, metal=0.0, normal=None, **extra):
        self.put(self.bsdf.inputs["Base Color"], color)
        self.put(self.bsdf.inputs["Roughness"], rough)
        self.put(self.bsdf.inputs["Metallic"], metal)
        if normal is not None:
            self.put(self.bsdf.inputs["Normal"], normal)
        for key, value in extra.items():
            for name in (key, key + " Weight"):
                if name in self.bsdf.inputs:
                    self.put(self.bsdf.inputs[name], value)
                    break
        SOCKETS[self.mat.name] = (self, {"color": color, "rough": rough, "metal": metal})
        return self.mat


def srgb(hex_color):
    def channel(value):
        value /= 255
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
    hex_color = hex_color.lstrip("#")
    return tuple(channel(int(hex_color[i:i + 2], 16)) for i in (0, 2, 4))


IVORY = srgb("#ece5d8")


def relief_plaster(name, axes, motif):
    """Ivory plaster with a cast relief in the plane of `axes` (e.g. "YZ").

    motif "lattice": a diamond lattice with a rosette at every crossing.
    motif "rings": interlaced rings, finer, for the niche backs.
    """
    s = Shader(name)
    p = s.xyz()
    density = RELIEF_DENSITY / 0.6
    a = s.math("MULTIPLY", p[axes[0]], density)
    b = s.math("MULTIPLY", p[axes[1]], density)
    if motif == "lattice":
        d1 = s.math("ADD", a, b)
        d2 = s.math("SUBTRACT", a, b)
        lines = s.math("MAXIMUM", s.smooth(s.line_distance(d1), 0.05, 0.0), s.smooth(s.line_distance(d2), 0.05, 0.0))
        # crossings of the diagonals are the whole-number points of (d1, d2)
        dist = s.voronoi_grid(s.vec(d1, d2))
        lines = s.math("MULTIPLY", lines, s.smooth(dist, 0.2, 0.3))
        ring = s.smooth(s.math("ABSOLUTE", s.math("SUBTRACT", dist, 0.17)), 0.03, 0.0)
        dome = s.smooth(dist, 0.1, 0.0)
        # four small petals between the ring and the dome, along the lattice
        petals = s.math("MULTIPLY", s.smooth(s.math("ABSOLUTE", s.math("SUBTRACT", dist, 0.12)), 0.03, 0.0),
                        s.smooth(s.math("MINIMUM", s.line_distance(s.math("MULTIPLY", d1, 1.0)), s.line_distance(d2)), 0.06, 0.0))
        height = s.math("MAXIMUM", s.math("MAXIMUM", s.math("MULTIPLY", lines, 0.7), ring), s.math("MAXIMUM", dome, petals))
    else:
        a2, b2 = s.math("MULTIPLY", a, 1.8), s.math("MULTIPLY", b, 1.8)
        dist = s.voronoi_grid(s.vec(a2, b2))
        half = s.voronoi_grid(s.vec(s.math("ADD", a2, 0.5), s.math("ADD", b2, 0.5)))
        ring1 = s.smooth(s.math("ABSOLUTE", s.math("SUBTRACT", dist, 0.5)), 0.04, 0.0)
        ring2 = s.smooth(s.math("ABSOLUTE", s.math("SUBTRACT", half, 0.5)), 0.04, 0.0)
        bead = s.smooth(dist, 0.09, 0.0)
        height = s.math("MAXIMUM", s.math("MAXIMUM", ring1, s.math("MULTIPLY", ring2, 0.75)), bead)
    grain = s.noise(s.node("ShaderNodeTexCoord").outputs["Object"], 40.0)
    height = s.math("ADD", height, s.math("MULTIPLY", grain, 0.08))
    color = s.mix(tuple(c * 0.86 for c in IVORY), IVORY, s.smooth(height, 0.0, 0.6))
    return s.finish(color, 0.35, 0.0, s.bump(height, RELIEF_STRENGTH, 0.012))


def plain_plaster(name):
    s = Shader(name)
    grain = s.noise(s.node("ShaderNodeTexCoord").outputs["Object"], 18.0)
    color = s.mix(tuple(c * 0.95 for c in IVORY), IVORY, grain)
    return s.finish(color, 0.38, 0.0, s.bump(grain, 0.05, 0.01))


def champagne_gold(name="ChampagneGold"):
    """Brushed metal: roughness streaks stretched along one direction."""
    s = Shader(name)
    coord = s.node("ShaderNodeTexCoord")
    mapping = s.node("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (2.0, 2.0, 160.0)
    s.tree.links.new(coord.outputs["Object"], mapping.inputs["Vector"])
    streaks = s.noise(mapping.outputs["Vector"], 8.0, 2.0)
    rough = s.math("ADD", 0.2, s.math("MULTIPLY", streaks, 0.1))
    color = s.mix(srgb("#c9ac76"), srgb("#e2cc9c"), streaks)
    return s.finish(color, rough, 1.0, Anisotropic=0.6)


def marble(name, kind):
    """Polished marble. kind "carrara": white with grey veins; "nero": black with white veins."""
    s = Shader(name)
    coord = s.node("ShaderNodeTexCoord").outputs["Object"]
    vein = s.math("MAXIMUM", s.veins(coord, 1.4, 0.022), s.math("MULTIPLY", s.veins(coord, 4.0, 0.012), 0.55))
    cloud = s.noise(coord, 3.0, 6.0)
    if kind == "carrara":
        base = s.mix(srgb("#d9d6d0"), srgb("#f0eee9"), cloud)
        color = s.mix(base, srgb("#8d8f93"), s.math("MULTIPLY", vein, 0.8))
    else:
        base = s.mix(srgb("#0d0d0f"), srgb("#1c1b1e"), cloud)
        color = s.mix(base, srgb("#d8d4cc"), s.math("MULTIPLY", vein, 0.85))
    return s.finish(color, 0.15, 0.0, s.bump(vein, 0.03, 0.002))


def cabochon_floor(name="CabochonFloor"):
    """Light marble squares with small dark diamonds at their corners, 2 mm joints."""
    s = Shader(name)
    p = s.xyz()
    coord = s.node("ShaderNodeTexCoord").outputs["Object"]
    a = s.line_distance(s.math("DIVIDE", p["X"], FLOOR_TILE))
    b = s.line_distance(s.math("DIVIDE", p["Y"], FLOOR_TILE))
    diamond_size = 0.17
    corner = s.smooth(s.math("ADD", a, b), diamond_size + 0.001, diamond_size - 0.001)
    joint = s.math("MAXIMUM", s.smooth(s.math("MINIMUM", a, b), 0.0035, 0.001),
                   s.smooth(s.math("ABSOLUTE", s.math("SUBTRACT", s.math("ADD", a, b), diamond_size)), 0.004, 0.0015))
    # each square gets its own cut of stone
    tile = s.node("ShaderNodeVectorMath")
    tile.operation = "FLOOR"
    scale = s.node("ShaderNodeVectorMath")
    scale.operation = "DIVIDE"
    s.tree.links.new(coord, scale.inputs[0])
    scale.inputs[1].default_value = (FLOOR_TILE, FLOOR_TILE, 1.0)
    s.tree.links.new(scale.outputs[0], tile.inputs[0])
    hashed = s.node("ShaderNodeTexWhiteNoise")
    hashed.noise_dimensions = "3D"
    s.tree.links.new(tile.outputs[0], hashed.inputs["Vector"])
    offset = s.node("ShaderNodeVectorMath")
    offset.operation = "MULTIPLY_ADD"
    s.tree.links.new(hashed.outputs["Color"], offset.inputs[0])
    offset.inputs[1].default_value = (9.0, 9.0, 9.0)
    s.tree.links.new(coord, offset.inputs[2])
    stone = offset.outputs[0]
    vein = s.math("MAXIMUM", s.veins(stone, 1.2, 0.02), s.math("MULTIPLY", s.veins(stone, 3.5, 0.012), 0.5))
    cloud = s.noise(stone, 2.5, 6.0)
    light = s.mix(s.mix(srgb("#d6d2ca"), srgb("#efece6"), cloud), srgb("#8f9094"), s.math("MULTIPLY", vein, 0.75))
    dark = s.mix(s.mix(srgb("#0c0c0e"), srgb("#1d1c1f"), cloud), srgb("#cfc9bf"), s.math("MULTIPLY", vein, 0.8))
    color = s.mix(s.mix(light, dark, corner), srgb("#5d5953"), joint)
    rough = s.math("ADD", 0.15, s.math("MULTIPLY", joint, 0.5))
    height = s.math("SUBTRACT", s.math("MULTIPLY", vein, 0.15), joint)
    return s.finish(color, rough, 0.0, s.bump(height, 0.25, 0.002))


def glass(name="Glass"):
    s = Shader(name)
    return s.finish(srgb("#dfe9f0"), 0.04, 0.0, Transmission=1.0)


def emission(name, color, strength):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    for key in ("Emission Color", "Emission"):
        if key in bsdf.inputs:
            bsdf.inputs[key].default_value = (*color, 1)
            break
    bsdf.inputs["Emission Strength"].default_value = strength
    return mat


def canvas(name, hue):
    """A stand-in painting: loose strokes of color."""
    s = Shader(name)
    coord = s.node("ShaderNodeTexCoord").outputs["Object"]
    strokes = s.wave(coord, 3.0, 6.0, direction="X")
    field = s.noise(coord, 2.0, 8.0)
    ramp = s.node("ShaderNodeValToRGB")
    elements = ramp.color_ramp.elements
    palette = [srgb(c) for c in hue]
    elements[0].color = (*palette[0], 1)
    elements[1].color = (*palette[-1], 1)
    for i, color in enumerate(palette[1:-1]):
        element = elements.new((i + 1) / (len(palette) - 1))
        element.color = (*color, 1)
    s.tree.links.new(s.mix(field, strokes, 0.35), ramp.inputs["Fac"])
    return s.finish(ramp.outputs["Color"], 0.6, 0.0, s.bump(strokes, 0.3, 0.003))


# --- objects -------------------------------------------------------------------------------------

def make_object(name, bm, material, bevel=0.008, collection=None):
    """A smooth-shaded object with sharp edges kept, a 3-segment bevel and
    weighted normals, so every corner catches a fine highlight."""
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(30):
            e.smooth = False
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if hasattr(mesh, "use_auto_smooth"):  # Blender 4.0
        mesh.use_auto_smooth = True
        mesh.auto_smooth_angle = math.radians(30)
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    (collection or bpy.context.scene.collection).objects.link(obj)
    if bevel:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = BEVEL_SEGMENTS
        mod.limit_method = "ANGLE"
        mod.angle_limit = math.radians(30)
        mod.use_clamp_overlap = True
        weighted = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
        weighted.keep_sharp = True
        weighted.weight = 50
    return obj


def materials():
    return {
        "wall": relief_plaster("ReliefWall", "YZ", "lattice"),
        "end": relief_plaster("ReliefEndWall", "XZ", "lattice"),
        "niche": relief_plaster("ReliefNiche", "YZ", "rings"),
        "end_niche": relief_plaster("ReliefEndNiche", "XZ", "rings"),
        "trim": plain_plaster("Plaster"),
        "gold": champagne_gold(),
        "lamp": emission("NicheLamp", WARM_3200K, 12.0),
        "glass": glass(),
        "marble": marble("Carrara", "carrara"),
        "dark": marble("NeroMarquina", "nero"),
        "floor": cabochon_floor(),
    }


def bay_objects(mats, prefix="Bay"):
    parts = build_bay()
    return {
        "wall": make_object(f"{prefix}Wall", parts["wall"], mats["wall"]),
        "trim": make_object(f"{prefix}Trim", parts["trim"], mats["trim"], bevel=0.006),
        "niche": make_object(f"{prefix}Niche", parts["niche"], mats["niche"]),
        "gold": make_object(f"{prefix}Gold", parts["gold"], mats["gold"], bevel=0.003),
        "lamp": make_object(f"{prefix}Lamp", parts["lamp"], mats["lamp"], bevel=0),
    }


def end_objects(mats):
    south = {k: bmesh.new() for k in ("trim", "gold", "wall", "glass")}
    build_south_end(south)
    north = {k: bmesh.new() for k in ("trim", "gold", "wall", "niche")}
    build_north_end(north)
    return {
        "south_wall": make_object("SouthWall", south["wall"], mats["end"]),
        "south_trim": make_object("SouthTrim", south["trim"], mats["trim"], bevel=0.006),
        "south_gold": make_object("SouthGold", south["gold"], mats["gold"], bevel=0.003),
        "glass": make_object("LunetteGlass", south["glass"], mats["glass"], bevel=0),
        "north_wall": make_object("NorthWall", north["wall"], mats["end"]),
        "north_trim": make_object("NorthTrim", north["trim"], mats["trim"], bevel=0.006),
        "north_gold": make_object("NorthGold", north["gold"], mats["gold"], bevel=0.003),
        "north_niche": make_object("NorthNiche", north["niche"], mats["end_niche"]),
    }


def stair_objects(mats):
    parts = {k: bmesh.new() for k in ("marble", "trim", "gold", "dark")}
    build_stairs(parts)
    build_platform(parts)
    return {
        "stairs": make_object("Stairs", parts["marble"], mats["marble"], bevel=0.004),
        "parapets": make_object("Parapets", parts["trim"], mats["trim"], bevel=0.006),
        "rails": make_object("Handrails", parts["gold"], mats["gold"], bevel=0),
        "platform": make_object("Platform", parts["dark"], mats["dark"], bevel=0.004),
    }


def bay_center(i):
    return -LENGTH / 2 + BAY_LENGTH * (i + 0.5)


def place(obj, y, mirror_x=False, name=None):
    copy = obj.copy()
    copy.name = name or obj.name
    copy.location = (0, y, 0)
    copy.scale = (-1 if mirror_x else 1, 1, 1)
    bpy.context.scene.collection.objects.link(copy)
    return copy


# --- the standalone scene ------------------------------------------------------------------------

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for collection in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras, bpy.data.node_groups):
        for block in list(collection):
            collection.remove(block)


def framed_painting(mats, center, normal, width, height, hue, name):
    """A gilded moulded frame with a mat and a canvas, hung flat on a wall facing `normal`."""
    side = Vector((0, 0, 1)).cross(normal).normalized()
    up = Z
    frame_bm, mat_bm, canvas_bm = bmesh.new(), bmesh.new(), bmesh.new()
    margin = 0.13
    hw, hh = width / 2 + margin, height / 2 + margin
    corners = [center - side * hw - up * hh, center + side * hw - up * hh, center + side * hw + up * hh, center - side * hw + up * hh]
    outs = mitred(corners, normal, closed=True)
    if outs[0].dot(corners[0] - center) < 0:
        corners.reverse()
        outs = mitred(corners, normal, closed=True)
    profile = [(0.09, 0), (0.09, 0.03), (0.075, 0.045)] + arc(0.05, 0.05, 0.025, 0, 180, 8)[1:] + [(0.02, 0.06), (0.012, 0.045), (0.0, 0.04), (0.0, 0)]
    sweep(frame_bm, corners, outs, [normal] * 4, profile, closed_path=True)
    face(mat_bm, [c + normal * 0.01 for c in corners], normal)
    face(canvas_bm, [center + normal * 0.013 + side * sx * width / 2 + up * sy * height / 2 for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))], normal)
    make_object(name + "Frame", frame_bm, mats["gold"], bevel=0.002)
    make_object(name + "Mat", mat_bm, plain_white(), bevel=0)
    make_object(name + "Canvas", canvas_bm, canvas(name + "Paint", hue), bevel=0)


_WHITE = {}


def plain_white():
    if "mat" not in _WHITE:
        s = Shader("MatBoard")
        _WHITE["mat"] = s.finish(srgb("#f4f1ea"), 0.95)
    return _WHITE["mat"]


PALETTES = [
    ["#1d3557", "#457b9d", "#a8dadc", "#f1faee", "#e9c46a"],
    ["#3d2b1f", "#8c5e34", "#d9a441", "#f2e3bc", "#6b8f71"],
    ["#22223b", "#4a4e69", "#9a8c98", "#c9ada7", "#f2e9e4"],
    ["#2b2d42", "#8d99ae", "#edf2f4", "#ef233c", "#d90429"],
    ["#283618", "#606c38", "#fefae0", "#dda15e", "#bc6c25"],
]


def setup_render():
    scene = bpy.context.scene
    try:
        scene.render.engine = "CYCLES"
    except TypeError:
        pass
    prefs = bpy.context.preferences.addons["cycles"].preferences
    gpu = False
    for kind in ("OPTIX", "METAL", "CUDA", "HIP", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        devices = [d for d in prefs.devices if d.type == kind]
        if devices:
            for d in devices:
                d.use = True
            gpu = True
            break
    scene.cycles.device = "GPU" if gpu else "CPU"
    scene.cycles.samples = 256
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    for transform in ("AgX", "Filmic"):
        try:
            scene.view_settings.view_transform = transform
            break
        except TypeError:
            continue
    scene.view_settings.look = "None"
    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    background = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    background.inputs["Color"].default_value = (0.62, 0.7, 0.82, 1)
    background.inputs["Strength"].default_value = 0.35


def add_light(name, kind, location, energy, color, **settings):
    data = bpy.data.lights.new(name, kind)
    data.energy = energy
    data.color = color
    for key, value in settings.items():
        setattr(data, key, value)
    obj = bpy.data.objects.new(name, data)
    obj.location = location
    bpy.context.scene.collection.objects.link(obj)
    return obj


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def main():
    clear_scene()
    setup_render()
    mats = materials()
    bay = bay_objects(mats)
    for i in range(BAY_COUNT):
        y = bay_center(i)
        for obj in bay.values():
            place(obj, y)
            place(obj, y, mirror_x=True)
    for obj in bay.values():
        bpy.context.scene.collection.objects.unlink(obj)
    end_objects(mats)
    stairs = stair_objects(mats)
    stairs["platform"].location = (0, 0, 0)

    floor = bmesh.new()
    face(floor, [Vector((-HALF_WIDTH, -LENGTH / 2, 0)), Vector((HALF_WIDTH, -LENGTH / 2, 0)),
                 Vector((HALF_WIDTH, LENGTH / 2, 0)), Vector((-HALF_WIDTH, LENGTH / 2, 0))], Z)
    make_object("Floor", floor, mats["floor"], bevel=0)

    # paintings, niche lights, and the cove lights that wash the vault
    niche_back = HALF_WIDTH + NICHE_DEPTH
    for i in range(BAY_COUNT):
        y = bay_center(i)
        for side in (-1, 1):
            normal = Vector((-side, 0, 0))
            if i != BAY_COUNT // 2:
                width = 1.6 + 0.9 * ((i * 7 + side) % 3) / 2
                framed_painting(mats, Vector((side * (niche_back - 0.05), y, 2.15)), normal, width, 2.0,
                                PALETTES[(i * 2 + (side > 0)) % len(PALETTES)], f"Painting{i}{'E' if side > 0 else 'W'}")
            spot = add_light(f"NicheSpot{i}{side}", "SPOT", (side * (HALF_WIDTH - 0.9), y, 4.45), 260, WARM_3200K,
                             spot_size=math.radians(55), spot_blend=0.6, shadow_soft_size=0.15)
            aim(spot, (side * niche_back, y, 2.0))
            cove = add_light(f"Cove{i}{side}", "AREA", (side * (HALF_WIDTH - 0.2), y, SPRING + 0.05), 110, (1.0, 0.74, 0.5),
                             shape="RECTANGLE", size=0.12, size_y=BAY_LENGTH * 0.95)
            cove.rotation_euler = (math.pi, math.radians(-side * 25), 0)
    sun = add_light("Sun", "SUN", (0, -LENGTH, 10), 3.0, (1.0, 0.93, 0.82), angle=math.radians(2))
    sun.rotation_euler = (math.radians(62), 0, 0)

    camera_data = bpy.data.cameras.new("Camera")
    camera_data.lens = 24
    camera = bpy.data.objects.new("Camera", camera_data)
    camera.location = (0, -LENGTH / 2 + 1.2, 1.55)
    camera.rotation_euler = (math.radians(94), 0, 0)
    bpy.context.scene.collection.objects.link(camera)
    bpy.context.scene.camera = camera


# --- the website's kit --------------------------------------------------------------------------

def build_web_kit():
    """Builds, bakes and returns the pieces the website assembles its corridor from:
    one bay's east half (the site mirrors and repeats it), both end walls, the
    stairs and platform, and a 2.4 m square of the marble floor."""
    import lib  # the baking helpers, only needed here

    mats = materials()
    for name, (shader, sockets) in SOCKETS.items():
        shader.mat["bake"] = True
        lib.SOURCES[name] = type("Source", (), {"bsdf": shader.bsdf, "out": shader.out, "sockets": sockets})

    def apply(objects):
        bpy.ops.object.select_all(action="DESELECT")
        for obj in objects:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = objects[0]
        bpy.ops.object.convert(target="MESH")
        return objects

    def remove(objects):
        for obj in objects:
            bpy.data.objects.remove(obj, do_unlink=True)

    # a bay, baked with its mirror image and neighbours around it so the occlusion is right
    bay = bay_objects(mats)
    pieces = apply([bay[k] for k in ("wall", "trim", "niche", "gold")])
    context = [place(obj, dy, mirror_x=m, name=f"_ctx{obj.name}{dy}{m}") for obj in pieces
               for dy, m in ((0, True), (BAY_LENGTH, False), (-BAY_LENGTH, False), (BAY_LENGTH, True), (-BAY_LENGTH, True))]
    lib.bake_set("Bay", pieces, 2048, ao_distance=1.2, ao_strength=0.85, context=context)
    remove(context)
    lamp = bay["lamp"]
    lamp.data.materials.clear()
    lamp.data.materials.append(lib.plain_material("NicheLampLight", WARM_3200K, 1.0))
    plaster = join("BayPlaster", [bay["wall"], bay["trim"]])
    bay_kit = [plaster, bay["niche"], bay["gold"]]
    kit = bay_kit + [lamp]

    ends = end_objects(mats)
    end_pieces = apply([ends[k] for k in ("south_wall", "south_trim", "south_gold", "north_wall", "north_trim", "north_gold", "north_niche")])
    context = [place(obj, bay_center(i), mirror_x=m, name=f"_ctx{obj.name}{i}{m}") for obj in bay_kit
               for i in (0, BAY_COUNT - 1) for m in (False, True)]
    lib.bake_set("Ends", end_pieces, 2048, ao_distance=1.2, ao_strength=0.85, context=context)
    remove(context)
    glass_obj = ends["glass"]
    glass_obj.data.materials.clear()
    glass_obj.data.materials.append(lib.plain_material("LunetteGlass", srgb("#dfe9f0"), 0.05))
    kit += [join("SouthEnd", [ends["south_wall"], ends["south_trim"]]), ends["south_gold"],
            join("NorthEnd", [ends["north_wall"], ends["north_trim"]]), ends["north_gold"], ends["north_niche"], glass_obj]

    stairs = stair_objects(mats)
    stair_pieces = apply(list(stairs.values()))
    lib.bake_set("Stairs", stair_pieces, 1024, ao_distance=0.8, ao_strength=0.8)
    stairs["platform"].location = (0, 0, 0)
    kit += stair_pieces

    floor = bmesh.new()
    corners = [Vector((0, 0, 0)), Vector((3 * FLOOR_TILE, 0, 0)), Vector((3 * FLOOR_TILE, 3 * FLOOR_TILE, 0)), Vector((0, 3 * FLOOR_TILE, 0))]
    f = face(floor, corners, Z)
    uv = floor.loops.layers.uv.new("UVMap")
    for loop in f.loops:
        loop[uv].uv = (loop.vert.co.x / (3 * FLOOR_TILE), loop.vert.co.y / (3 * FLOOR_TILE))
    tile = make_object("FloorTile", floor, mats["floor"], bevel=0)
    lib.bake_set("Floor", [tile], 1024, ao_strength=0.0, ground=False, unwrap_first=False)
    kit.append(tile)
    return kit


def join(name, objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.object.join()
    objects[0].name = name
    objects[0].data.name = name
    return objects[0]


if __name__ == "__main__":
    main()
