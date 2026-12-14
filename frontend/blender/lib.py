"""Shared helpers for the model builds: geometry in three.js coordinates,
material node building, CC0 textures from Poly Haven, and texture baking.

Geometry is written in three.js coordinates (y up, +z toward the viewer)
and converted to Blender's z-up frame by G() as it is built.
"""
import json
import math
import os
import urllib.request

import bmesh
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, ".cache")


def G(x, y, z):
    """three.js (y up, +z front) to Blender (z up, -y front)."""
    return Vector((x, -z, y))


def scene():
    return bpy.context.scene


# --- mesh building -------------------------------------------------------------------------

def add_quads(bm, rings, closed_ring=True, closed_path=False):
    """Bridges consecutive rings of vertices with quads."""
    count = len(rings[0])
    span = count if closed_ring else count - 1
    pairs = list(zip(rings, rings[1:]))
    if closed_path:
        pairs.append((rings[-1], rings[0]))
    faces = []
    for a, b in pairs:
        for i in range(span):
            j = (i + 1) % count
            quad = [a[i], a[j], b[j], b[i]]
            unique = []
            for vert in quad:
                if vert not in unique:
                    unique.append(vert)
            if len(unique) >= 3:
                try:
                    faces.append(bm.faces.new(unique))
                except ValueError:
                    pass
    return faces


def lathe(bm, profile, segments, axis="y", center=(0, 0, 0), phase=0.0, cap=True):
    """Revolves (radius, height) points around an axis through center."""
    cx, cy, cz = center
    rings = []
    for radius, height in profile:
        ring = []
        for k in range(segments):
            angle = phase + 2 * math.pi * k / segments
            a, b = radius * math.cos(angle), radius * math.sin(angle)
            if axis == "y":
                point = (cx + a, cy + height, cz + b)
            elif axis == "z":
                point = (cx + a, cy + b, cz + height)
            else:
                point = (cx + height, cy + a, cz + b)
            ring.append(bm.verts.new(G(*point)))
        rings.append(ring)
    add_quads(bm, rings)
    if cap:
        for ring, (radius, _) in ((rings[0], profile[0]), (rings[-1], profile[-1])):
            if radius > 1e-6:
                bm.faces.new(ring)
    return rings


def box(bm, center, size):
    geom = bmesh.ops.create_cube(bm, size=1.0)
    for vert in geom["verts"]:
        vert.co = G(center[0] + vert.co.x * size[0], center[1] + vert.co.z * size[1], center[2] - vert.co.y * size[2])
    return geom["verts"]


def transform(verts, fn):
    """Moves verts through fn, which takes and returns three.js coordinates."""
    for vert in verts:
        x, y, z = vert.co.x, vert.co.z, -vert.co.y
        vert.co = G(*fn(x, y, z))


def bevel(bm, verts, offset, segments=2):
    edges = list({e for v in verts for e in v.link_edges})
    bmesh.ops.bevel(bm, geom=edges, offset=offset, segments=segments, profile=0.5, affect="EDGES", clamp_overlap=True)


def tube(bm, points, radii, sides=8, cap=True):
    """A tube along a polyline (three.js coordinates) using parallel transport frames."""
    points = [Vector(p) for p in points]
    tangents = []
    for i in range(len(points)):
        a = points[max(i - 1, 0)]
        b = points[min(i + 1, len(points) - 1)]
        tangents.append((b - a).normalized())
    normal = tangents[0].orthogonal().normalized()
    rings = []
    for i, (point, tangent) in enumerate(zip(points, tangents)):
        if i:
            normal = (normal - tangent * normal.dot(tangent)).normalized()
        binormal = tangent.cross(normal)
        ring = []
        for k in range(sides):
            angle = 2 * math.pi * k / sides
            offset = (normal * math.cos(angle) + binormal * math.sin(angle)) * radii[i]
            ring.append(bm.verts.new(G(*(point + offset))))
        rings.append(ring)
    add_quads(bm, rings)
    if cap:
        bm.faces.new(rings[0])
        bm.faces.new(rings[-1])
    return rings


def link(name, bm, materials, smooth_angle=None, flat=False, recalc=True, merge=True):
    """Turns a bmesh into a scene object. smooth_angle marks sharper edges hard."""
    if merge:
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    if recalc:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for face in bm.faces:
        face.smooth = not flat
    if smooth_angle is not None:
        limit = math.radians(smooth_angle)
        for edge in bm.edges:
            if len(edge.link_faces) == 2 and edge.calc_face_angle(0) > limit:
                edge.smooth = False
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for mat in materials if isinstance(materials, (list, tuple)) else [materials]:
        mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    scene().collection.objects.link(obj)
    return obj


def set_material_index(bm, faces, index):
    for face in faces:
        face.material_index = index


# --- textures from Poly Haven (CC0) --------------------------------------------------------

MAPS = {"diff": "Diffuse", "rough": "Rough", "disp": "Displacement"}


def polyhaven(asset, kind):
    """Downloads (once) a 1k map of a Poly Haven texture and loads it."""
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, f"{asset}_{kind}_1k.jpg")
    if not os.path.exists(path):
        request = urllib.request.Request(f"https://api.polyhaven.com/files/{asset}", headers={"User-Agent": "igallery-model-build"})
        files = json.load(urllib.request.urlopen(request))
        url = files[MAPS[kind]]["1k"]["jpg"]["url"]
        request = urllib.request.Request(url, headers={"User-Agent": "igallery-model-build"})
        with open(path, "wb") as out:
            out.write(urllib.request.urlopen(request).read())
    image = bpy.data.images.load(path, check_existing=True)
    if kind != "diff":
        image.colorspace_settings.name = "Non-Color"
    return image


# --- material node building ----------------------------------------------------------------

class Nodes:
    """A small builder over a material's node tree.

    Each source material ends in a Principled BSDF; `color`, `rough`, `metal`
    and `normal` remember what feeds it, so the baker can route each into an
    emission shader in turn.
    """

    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.bsdf = next(n for n in self.tree.nodes if n.type == "BSDF_PRINCIPLED")
        self.out = next(n for n in self.tree.nodes if n.type == "OUTPUT_MATERIAL")
        self.mat["bake"] = True

    def new(self, kind, **inputs):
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

    # coordinates
    def coords(self, scale=1.0, rotation=(0, 0, 0), uv=False):
        """Object space position in meters (or UV) times scale; scale may be per axis."""
        texcoord = self.new("ShaderNodeTexCoord")
        mapping = self.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = scale if isinstance(scale, tuple) else (scale, scale, scale)
        mapping.inputs["Rotation"].default_value = [math.radians(r) for r in rotation]
        if uv:
            self.tree.links.new(texcoord.outputs["UV"], mapping.inputs["Vector"])
            return mapping.outputs["Vector"]
        self.tree.links.new(texcoord.outputs["Object"], mapping.inputs["Vector"])
        return mapping.outputs["Vector"]

    def geometry(self):
        return self.new("ShaderNodeNewGeometry")

    # textures
    def image(self, image, vector, blend=0.25):
        node = self.new("ShaderNodeTexImage")
        node.image = image
        node.projection = "BOX"
        node.projection_blend = blend
        self.tree.links.new(vector, node.inputs["Vector"])
        return node.outputs["Color"]

    def polyhaven(self, asset, scale, rough=True, disp=True, rotation=(0, 0, 0)):
        """Diffuse, roughness and height of a Poly Haven texture, box-projected at
        `scale` repeats per meter."""
        vector = self.coords(scale, rotation)
        result = {"color": self.image(polyhaven(asset, "diff"), vector)}
        if rough:
            result["rough"] = self.bw(self.image(polyhaven(asset, "rough"), vector))
        if disp:
            result["height"] = self.bw(self.image(polyhaven(asset, "disp"), vector))
        return result

    def noise(self, vector, scale=5.0, detail=4.0, roughness=0.55, distortion=0.0):
        node = self.new("ShaderNodeTexNoise", Scale=scale, Detail=detail, Roughness=roughness, Distortion=distortion)
        self.tree.links.new(vector, node.inputs["Vector"])
        return node.outputs["Fac"]

    def voronoi(self, vector, scale=5.0, feature="F1"):
        node = self.new("ShaderNodeTexVoronoi", Scale=scale)
        node.feature = feature
        self.tree.links.new(vector, node.inputs["Vector"])
        return node.outputs["Distance"]

    def wave(self, vector, scale=5.0, distortion=4.0, detail=3.0, direction="Z", bands=True):
        node = self.new("ShaderNodeTexWave", Scale=scale, Distortion=distortion, Detail=detail)
        node.wave_type = "BANDS" if bands else "RINGS"
        node.bands_direction = direction
        self.tree.links.new(vector, node.inputs["Vector"])
        return node.outputs["Fac"]

    # math
    def math(self, op, a, b=0.0, clamp=False):
        node = self.new("ShaderNodeMath")
        node.operation = op
        node.use_clamp = clamp
        self.put(node.inputs[0], a)
        self.put(node.inputs[1], b)
        return node.outputs[0]

    def ramp(self, value, lo, hi):
        """Smoothly maps value from lo..hi to 0..1."""
        node = self.new("ShaderNodeMapRange")
        node.interpolation_type = "SMOOTHSTEP"
        self.put(node.inputs["Value"], value)
        node.inputs["From Min"].default_value = lo
        node.inputs["From Max"].default_value = hi
        return node.outputs["Result"]

    def bw(self, color):
        node = self.new("ShaderNodeRGBToBW")
        self.tree.links.new(color, node.inputs["Color"])
        return node.outputs["Val"]

    def mix(self, a, b, factor, blend="MIX"):
        node = self.new("ShaderNodeMix")
        node.data_type = "RGBA"
        node.blend_type = blend
        sockets = {s.identifier: s for s in node.inputs}
        self.put(sockets["Factor_Float"], factor)
        self.put(sockets["A_Color"], a)
        self.put(sockets["B_Color"], b)
        return next(s for s in node.outputs if s.identifier == "Result_Color")

    def mixf(self, a, b, factor):
        node = self.new("ShaderNodeMix")
        node.data_type = "FLOAT"
        sockets = {s.identifier: s for s in node.inputs}
        self.put(sockets["Factor_Float"], factor)
        self.put(sockets["A_Float"], a)
        self.put(sockets["B_Float"], b)
        return next(s for s in node.outputs if s.identifier == "Result_Float")

    def hsv(self, color, hue=0.5, saturation=1.0, value=1.0):
        node = self.new("ShaderNodeHueSaturation", Hue=hue, Saturation=saturation, Value=value)
        self.tree.links.new(color, node.inputs["Color"])
        return node.outputs["Color"]

    def edges(self, radius=0.01, width=(0.02, 0.25)):
        """1 on convex and concave edges, from the bevel shader's rounded normal."""
        bevel = self.new("ShaderNodeBevel", Radius=radius)
        dot = self.new("ShaderNodeVectorMath")
        dot.operation = "DOT_PRODUCT"
        self.tree.links.new(bevel.outputs["Normal"], dot.inputs[0])
        self.tree.links.new(self.geometry().outputs["Normal"], dot.inputs[1])
        return self.ramp(self.math("SUBTRACT", 1.0, dot.outputs["Value"]), *width)

    def up(self):
        """How much the surface faces up (Blender z), -1..1."""
        separate = self.new("ShaderNodeSeparateXYZ")
        self.tree.links.new(self.geometry().outputs["Normal"], separate.inputs[0])
        return separate.outputs["Z"]

    def height(self):
        """Object space height in meters (three.js y)."""
        texcoord = self.new("ShaderNodeTexCoord")
        separate = self.new("ShaderNodeSeparateXYZ")
        self.tree.links.new(texcoord.outputs["Object"], separate.inputs[0])
        return separate.outputs["Z"]

    def axis(self, name):
        texcoord = self.new("ShaderNodeTexCoord")
        separate = self.new("ShaderNodeSeparateXYZ")
        self.tree.links.new(texcoord.outputs["Object"], separate.inputs[0])
        return separate.outputs[name]

    def bump(self, height, strength=0.4, distance=0.01, normal=None):
        node = self.new("ShaderNodeBump", Strength=strength, Distance=distance)
        self.put(node.inputs["Height"], height)
        if normal is not None:
            self.put(node.inputs["Normal"], normal)
        return node.outputs["Normal"]

    def finish(self, color, rough=0.6, metal=0.0, normal=None):
        """Wires the result into the BSDF and remembers it for baking."""
        self.put(self.bsdf.inputs["Base Color"], color)
        self.put(self.bsdf.inputs["Roughness"], rough)
        self.put(self.bsdf.inputs["Metallic"], metal)
        if normal is not None:
            self.put(self.bsdf.inputs["Normal"], normal)
        self.sockets = {"color": color, "rough": rough, "metal": metal}
        SOURCES[self.mat.name] = self
        return self.mat


SOURCES = {}


def srgb(hex_color):
    def channel(value):
        value /= 255
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
    hex_color = hex_color.lstrip("#")
    return tuple(channel(int(hex_color[i:i + 2], 16)) for i in (0, 2, 4))


# --- baking --------------------------------------------------------------------------------

def unwrap(objects, margin=0.006):
    """Smart-projects the objects' UVs together, packed into one shared square."""
    bpy.ops.object.mode_set(mode="OBJECT") if bpy.context.object and bpy.context.object.mode != "OBJECT" else None
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
        if not obj.data.uv_layers:
            obj.data.uv_layers.new(name="UVMap")
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=margin, area_weight=0.0, scale_to_bounds=False)
    try:
        bpy.ops.uv.pack_islands(margin=margin, rotate=True)
    except TypeError:
        bpy.ops.uv.pack_islands(margin=margin)
    bpy.ops.object.mode_set(mode="OBJECT")


def _image(name, size, color_data):
    image = bpy.data.images.new(name, size[0], size[1], alpha=False, float_buffer=False)
    image.colorspace_settings.name = "sRGB" if color_data else "Non-Color"
    return image


def _route(material, socket_name, image):
    """Sends one remembered input into an emission shader, with `image` the bake target."""
    source = SOURCES[material.name]
    tree = material.node_tree
    target = tree.nodes.get("_bake_target") or tree.nodes.new("ShaderNodeTexImage")
    target.name = "_bake_target"
    target.image = image
    tree.nodes.active = target
    emission = tree.nodes.get("_bake_emit") or tree.nodes.new("ShaderNodeEmission")
    emission.name = "_bake_emit"
    for link_ in list(emission.inputs["Color"].links):
        tree.links.remove(link_)
    if socket_name is None:
        tree.links.new(source.bsdf.outputs[0], source.out.inputs["Surface"])
        return
    # "mask" marks every texel the objects cover, in white
    value = (1.0, 1.0, 1.0) if socket_name == "mask" else source.sockets[socket_name]
    if isinstance(value, bpy.types.NodeSocket):
        tree.links.new(value, emission.inputs["Color"])
    else:
        v = value if isinstance(value, tuple) else (value, value, value)
        emission.inputs["Color"].default_value = (*v[:3], 1.0)
    emission.inputs["Strength"].default_value = 1.0
    tree.links.new(emission.outputs[0], source.out.inputs["Surface"])


def _bake(objects, kind, samples):
    sc = scene()
    sc.cycles.samples = samples
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    if kind == "NORMAL":
        bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", margin=8, use_clear=True)
    else:
        bpy.ops.object.bake(type=kind, margin=8, use_clear=True)


def pixels(image):
    import numpy as np
    data = np.empty(image.size[0] * image.size[1] * 4, dtype=np.float32)
    image.pixels.foreach_get(data)
    return data.reshape(image.size[1], image.size[0], 4)


def set_pixels(image, array):
    image.pixels.foreach_set(array.astype("float32").ravel())
    image.update()


def push_pull(color, mask):
    """Fills the texels outside the UV islands with the islands' colors, spread
    outward and blurred, so mipmaps of thin islands don't fade into the empty
    background."""
    import numpy as np
    levels = []
    c, w = color * mask[..., None], mask.astype(np.float32)
    while True:
        levels.append((c, w))
        if c.shape[0] < 2 or c.shape[1] < 2:
            break
        h, wd = c.shape[0] // 2, c.shape[1] // 2
        c = c[:h * 2, :wd * 2].reshape(h, 2, wd, 2, -1).sum((1, 3))
        w = w[:h * 2, :wd * 2].reshape(h, 2, wd, 2).sum((1, 3))
    fill = levels[-1][0] / np.maximum(levels[-1][1][..., None], 1e-6)
    for c, w in reversed(levels[:-1]):
        up = np.repeat(np.repeat(fill, 2, 0), 2, 1)[:c.shape[0], :c.shape[1]]
        fill = np.where(w[..., None] > 0, c / np.maximum(w[..., None], 1e-6), up)
    return np.where(mask[..., None] > 0.5, color, fill)


def bake_set(name, objects, size, ao_distance=0.5, ao_strength=0.75, ground=True, unwrap_first=True, margin=0.006, context=()):
    """Bakes the objects' source materials into one texture set (color with
    occlusion, metallic-roughness, tangent normal) and gives them a single
    glTF-ready material using it. Returns that material."""
    import numpy as np
    if isinstance(size, int):
        size = (size, size)
    sc = scene()
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.render.bake.margin = 8
    world = sc.world or bpy.data.worlds.new("World")
    sc.world = world
    world.light_settings.distance = ao_distance
    # everything else is hidden, except `context`: neighbours that only cast occlusion
    others = [o for o in sc.objects if o not in objects and o not in context]
    for other in others:
        other.hide_render = True
    floor = None
    if ground:
        bm = bmesh.new()
        box(bm, (0, -0.05, 0), (60, 0.1, 60))
        floor = link("_ground", bm, objects[0].data.materials[0])
    if unwrap_first:
        unwrap(objects, margin)
    materials = {m for obj in objects for m in obj.data.materials if m and m.get("bake")}
    images = {}
    for key, color_data in (("color", True), ("rough", False), ("metal", False), ("ao", False), ("normal", False), ("mask", False)):
        images[key] = _image(f"{name}_{key}", size, color_data)
        for material in materials:
            _route(material, None if key in ("ao", "normal") else key, images[key])
        kind = "AO" if key == "ao" else "NORMAL" if key == "normal" else "EMIT"
        _bake(objects, kind, 64 if key == "ao" else 2)
    for material in materials:
        _route(material, None, images["color"])
    if floor:
        bpy.data.objects.remove(floor)
    for other in others:
        other.hide_render = False

    # color times a softened occlusion; metallic-roughness packed as glTF wants (G, B)
    mask = pixels(images["mask"])[..., 0] > 0.5
    ao = pixels(images["ao"])[..., :1]
    color = pixels(images["color"])
    color[..., :3] *= (1 - ao_strength) + ao_strength * ao
    color = push_pull(color, mask)
    base = _image(f"{name}_base", size, True)
    set_pixels(base, color)
    orm = _image(f"{name}_orm", size, False)
    packed = np.ones_like(color)
    packed[..., 0] = ao[..., 0]
    packed[..., 1] = pixels(images["rough"])[..., 0]
    packed[..., 2] = pixels(images["metal"])[..., 0]
    set_pixels(orm, push_pull(packed, mask))
    normal = images["normal"]
    set_pixels(normal, push_pull(pixels(normal), mask))
    for key in ("color", "rough", "metal", "ao", "mask"):
        bpy.data.images.remove(images[key])
    for image in (base, orm, normal):
        image.pack()

    material = baked_material(name, base, orm, normal)
    for obj in objects:
        obj.data.materials.clear()
        obj.data.materials.append(material)
    return material


def baked_material(name, base, orm, normal):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    tree = material.node_tree
    bsdf = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    base_node = tree.nodes.new("ShaderNodeTexImage")
    base_node.image = base
    tree.links.new(base_node.outputs["Color"], bsdf.inputs["Base Color"])
    orm_node = tree.nodes.new("ShaderNodeTexImage")
    orm_node.image = orm
    split = tree.nodes.new("ShaderNodeSeparateColor")
    tree.links.new(orm_node.outputs["Color"], split.inputs["Color"])
    tree.links.new(split.outputs["Green"], bsdf.inputs["Roughness"])
    tree.links.new(split.outputs["Blue"], bsdf.inputs["Metallic"])
    normal_node = tree.nodes.new("ShaderNodeTexImage")
    normal_node.image = normal
    normal_map = tree.nodes.new("ShaderNodeNormalMap")
    tree.links.new(normal_node.outputs["Color"], normal_map.inputs["Color"])
    tree.links.new(normal_map.outputs["Normal"], bsdf.inputs["Normal"])
    return material


def plain_material(name, color, rough=0.6, metal=0.0):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    bsdf = next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    return material


def export(path, objects, vertex_colors=False):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.hide_render = False
        obj.select_set(True)
    base = dict(filepath=path, export_format="GLB", use_selection=True, export_apply=True, export_yup=True,
                export_texcoords=True, export_normals=True, export_materials="EXPORT")
    attempts = [
        dict(export_vertex_color="ACTIVE" if vertex_colors else "NONE", export_image_format="WEBP", export_image_quality=82),
        dict(export_vertex_color="ACTIVE" if vertex_colors else "NONE"),
        dict(export_colors=vertex_colors),
    ]
    for extra in attempts:
        try:
            bpy.ops.export_scene.gltf(**base, **extra)
            break
        except TypeError as error:
            print("export option not supported, retrying:", error)
    print("wrote", path, os.path.getsize(path), "bytes")
