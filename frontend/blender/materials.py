"""Source materials for baking. Each layers CC0 scans from Poly Haven with
procedural wear, grime and moss, then calls Nodes.finish(color, rough, metal,
normal); lib.bake_set turns them into plain glTF texture sets."""
from lib import Nodes, srgb


def vermilion(name="Vermilion", wear=1.0):
    """Shrine vermilion (朱塗り): slightly uneven paint, worn through to grey
    wood on the edges, dirtier toward the ground, with weather streaks."""
    n = Nodes(name)
    wood = n.polyhaven("rough_wood", 1.6, rotation=(0, 90, 0))
    p = n.coords(1.0)
    streaks = n.noise(n.coords((14, 14, 0.7)), 3.0, 6.0, 0.6)
    blotch = n.noise(p, 2.2, 5.0, 0.6)
    paint = n.mix(srgb("#b02a20"), srgb("#c9442c"), blotch)
    paint = n.mix(paint, srgb("#8e2219"), n.math("MULTIPLY", n.ramp(streaks, 0.55, 0.8), 0.6))
    fine = n.noise(p, 90.0, 3.0, 0.5)
    chips = n.ramp(n.math("MULTIPLY", n.edges(0.02, (0.04, 0.3)), n.noise(p, 9.0, 8.0, 0.7)), 0.28 / wear, 0.36 / wear)
    color = n.mix(paint, n.hsv(wood["color"], 0.5, 0.6, 0.85), chips)
    grime = n.ramp(n.height(), 0.9, 0.0)
    color = n.mix(color, srgb("#3a2a22"), n.math("MULTIPLY", grime, 0.55))
    rough = n.mixf(n.math("ADD", 0.48, n.math("MULTIPLY", blotch, 0.15)), wood["rough"], chips)
    height = n.math("ADD", n.math("MULTIPLY", fine, 0.15), n.math("MULTIPLY", n.math("MULTIPLY", wood["height"], chips), 0.6))
    height = n.math("SUBTRACT", height, n.math("MULTIPLY", chips, 0.25))
    return n.finish(color, rough, 0.0, n.bump(height, 0.35, 0.004))


def lacquer(name="Lacquer", base="#1c1613", under="#5a2318"):
    """Black lacquer (黒漆) over a red undercoat that shows at worn edges."""
    n = Nodes(name)
    p = n.coords(1.0)
    wood = n.polyhaven("rough_wood", 1.6, rough=False, rotation=(0, 90, 0))
    blotch = n.noise(p, 3.0, 5.0, 0.6)
    color = n.mix(srgb(base), srgb("#2c2420"), n.math("MULTIPLY", blotch, 0.6))
    wear = n.ramp(n.math("MULTIPLY", n.edges(0.015, (0.04, 0.3)), n.noise(p, 11.0, 8.0, 0.7)), 0.3, 0.38)
    color = n.mix(color, srgb(under), wear)
    rough = n.math("ADD", 0.32, n.math("MULTIPLY", blotch, 0.2))
    height = n.math("MULTIPLY", wood["height"], 0.25)
    return n.finish(color, rough, 0.0, n.bump(height, 0.25, 0.003))


def copper(name="Copper"):
    """Weathered copper sheet: verdigris (緑青) patina with brown copper in
    the sheltered folds and fine streaking."""
    n = Nodes(name)
    p = n.coords(1.0)
    patches = n.noise(p, 4.0, 8.0, 0.65)
    streaks = n.noise(n.coords((16, 16, 1.0)), 3.0, 4.0, 0.6)
    patina = n.mix(srgb("#4d8c7c"), srgb("#7fb3a0"), n.ramp(patches, 0.4, 0.7))
    patina = n.mix(patina, srgb("#2f5e55"), n.ramp(streaks, 0.55, 0.8))
    bare = n.ramp(n.math("MULTIPLY", n.edges(0.02, (0.05, 0.4)), patches), 0.25, 0.4)
    color = n.mix(patina, srgb("#7a4a2c"), bare)
    rough = n.mixf(0.7, 0.4, bare)
    metal = n.mixf(0.0, 0.8, bare)
    seams = n.ramp(n.wave(n.coords(1.0), 6.0, 0.0, 0.0, "X"), 0.9, 1.0)
    height = n.math("ADD", n.math("MULTIPLY", n.noise(p, 60.0, 3.0), 0.2), n.math("MULTIPLY", seams, 0.4))
    return n.finish(color, rough, metal, n.bump(height, 0.3, 0.003))


def gold_leaf(name="GoldLeaf"):
    """Gold leaf laid in squares over red bole, rubbed through on high points."""
    n = Nodes(name)
    p = n.coords(1.0)
    squares = n.voronoi(n.coords(1.0), 40.0, "DISTANCE_TO_EDGE")
    seams = n.ramp(squares, 0.04, 0.0)
    tone = n.noise(p, 25.0, 4.0, 0.5)
    gold = n.mix(srgb("#c79a3e"), srgb("#e6c36a"), tone)
    gold = n.mix(gold, srgb("#9c7430"), n.math("MULTIPLY", seams, 0.6))
    rub = n.ramp(n.math("MULTIPLY", n.edges(0.004, (0.03, 0.3)), n.noise(p, 30.0, 6.0, 0.7)), 0.3, 0.42)
    color = n.mix(gold, srgb("#7a2f1f"), rub)
    rough = n.mixf(n.math("ADD", 0.22, n.math("MULTIPLY", tone, 0.18)), 0.7, rub)
    metal = n.mixf(1.0, 0.0, rub)
    return n.finish(color, rough, metal, n.bump(n.math("MULTIPLY", seams, 0.3), 0.2, 0.001))


def granite(name="Granite", moss=1.0, asset="rock_boulder_dry", scale=1.3, value=1.15):
    """Pale weathered granite with moss and lichen on the upward faces."""
    n = Nodes(name)
    stone = n.polyhaven(asset, scale)
    p = n.coords(1.0)
    base = n.hsv(stone["color"], 0.5, 0.45, value)
    lichen = n.ramp(n.noise(p, 7.0, 6.0, 0.6), 0.62, 0.72)
    base = n.mix(base, srgb("#b9b49a"), n.math("MULTIPLY", lichen, 0.5))
    stain = n.ramp(n.noise(n.coords((5, 5, 0.8)), 4.0, 5.0, 0.6), 0.5, 0.75)
    base = n.mix(base, srgb("#4a4640"), n.math("MULTIPLY", stain, 0.35))
    moss_mask = n.math("MULTIPLY", n.ramp(n.up(), 0.45, 0.85), n.ramp(n.noise(p, 3.5, 8.0, 0.7), 0.5, 0.62))
    moss_mask = n.math("MULTIPLY", moss_mask, moss, clamp=True)
    moss_color = n.mix(srgb("#26371a"), srgb("#536b2c"), n.noise(p, 30.0, 4.0, 0.6))
    color = n.mix(base, moss_color, moss_mask)
    rough = n.mixf(stone["rough"], 1.0, moss_mask)
    fuzz = n.noise(p, 140.0, 2.0, 0.5)
    height = n.mixf(stone["height"], n.math("ADD", 0.6, n.math("MULTIPLY", fuzz, 0.3)), moss_mask)
    return n.finish(color, rough, 0.0, n.bump(height, 0.6, 0.02))


def moss(name="Moss"):
    """A cushion of moss: mixed greens, fine fuzz, a few brown dry patches."""
    n = Nodes(name)
    p = n.coords(1.0)
    tone = n.noise(p, 6.0, 6.0, 0.6)
    color = n.mix(srgb("#34501f"), srgb("#6f8f3a"), tone)
    color = n.mix(color, srgb("#8a7a3e"), n.ramp(n.noise(p, 3.0, 4.0), 0.66, 0.78))
    clumps = n.voronoi(n.coords(1.0), 45.0)
    fuzz = n.noise(p, 220.0, 2.0, 0.5)
    height = n.math("ADD", n.math("MULTIPLY", clumps, 0.6), n.math("MULTIPLY", fuzz, 0.4))
    color = n.mix(color, srgb("#1f3010"), n.math("MULTIPLY", n.ramp(clumps, 0.4, 0.1), 0.6))
    return n.finish(color, 0.95, 0.0, n.bump(height, 0.8, 0.01))


def felt(name="Felt", hex_color="#a8232b"):
    """Red wool felt (毛氈): soft, fuzzy, a little faded where people sit."""
    n = Nodes(name)
    p = n.coords(1.0)
    fuzz = n.noise(p, 300.0, 4.0, 0.6)
    fade = n.ramp(n.noise(p, 2.5, 3.0), 0.55, 0.8)
    color = n.mix(srgb(hex_color), srgb("#c2414a"), n.math("MULTIPLY", fade, 0.5))
    color = n.mix(color, srgb("#7a141b"), n.math("MULTIPLY", fuzz, 0.35))
    return n.finish(color, 1.0, 0.0, n.bump(fuzz, 0.35, 0.002))


def cedar(name="Cedar", tint=None):
    """Aged cedar boards (杉) with greyed end grain and darker joints."""
    n = Nodes(name)
    wood = n.polyhaven("japanese_cedar_planks", 1.1, rotation=(0, 90, 0))
    color = n.hsv(wood["color"], 0.5, 0.55, 0.62)
    if tint:
        color = n.mix(color, srgb(tint), 0.35, "MULTIPLY")
    color = n.mix(color, srgb("#4a3a2c"), n.math("MULTIPLY", n.edges(0.01, (0.05, 0.3)), 0.4))
    return n.finish(color, wood["rough"], 0.0, n.bump(wood["height"], 0.5, 0.004))


def leather(name="Leather"):
    """Neutral upholstery leather (the scene tints it per theme): grain, a
    soft sheen, darker in the tufted creases."""
    n = Nodes(name)
    skin = n.polyhaven("brown_leather", 2.5)
    value = n.hsv(skin["color"], 0.5, 0.0, 2.4)
    color = n.mix(value, srgb("#9a9a9a"), 0.25)
    rough = n.math("ADD", n.math("MULTIPLY", skin["rough"], 0.6), 0.12)
    return n.finish(color, rough, 0.0, n.bump(skin["height"], 0.5, 0.002))


def walnut(name="Walnut"):
    n = Nodes(name)
    wood = n.polyhaven("rosewood_veneer1", 1.4, rotation=(0, 90, 0))
    color = n.hsv(wood["color"], 0.5, 0.85, 0.75)
    return n.finish(color, n.math("MULTIPLY", wood["rough"], 0.7), 0.0, n.bump(wood["height"], 0.3, 0.002))


def brass(name="Brass"):
    n = Nodes(name)
    p = n.coords(1.0)
    brushed = n.noise(n.coords((400, 400, 4)), 1.0, 2.0)
    color = n.mix(srgb("#b58a3c"), srgb("#d8b25e"), n.noise(p, 20.0, 3.0))
    return n.finish(color, n.math("ADD", 0.25, n.math("MULTIPLY", brushed, 0.2)), 1.0, n.bump(brushed, 0.1, 0.001))


def iron(name="Iron"):
    n = Nodes(name)
    p = n.coords(1.0)
    rust = n.ramp(n.noise(p, 12.0, 8.0, 0.7), 0.6, 0.75)
    color = n.mix(srgb("#26231f"), srgb("#5a3220"), rust)
    return n.finish(color, n.mixf(0.55, 0.9, rust), n.mixf(0.6, 0.0, rust), n.bump(n.noise(p, 50.0, 4.0), 0.3, 0.002))


def bamboo_culm(name="BambooCulm"):
    """A green bamboo culm: fine lengthwise streaks, waxy sheen, yellowing
    and dark spots toward the base."""
    n = Nodes(name)
    streak = n.noise(n.coords((70, 70, 0.6)), 2.0, 3.0)
    spots = n.ramp(n.noise(n.coords(1.0), 14.0, 6.0, 0.7), 0.68, 0.74)
    tone = n.noise(n.coords(1.0), 1.5, 2.0)
    color = n.mix(srgb("#4f7a24"), srgb("#8ea83c"), n.math("ADD", n.math("MULTIPLY", streak, 0.5), n.math("MULTIPLY", tone, 0.5)))
    color = n.mix(color, srgb("#b5a85a"), n.math("MULTIPLY", n.ramp(n.height(), 2.5, 0.0), 0.5))
    color = n.mix(color, srgb("#3a3a22"), n.math("MULTIPLY", spots, 0.6))
    return n.finish(color, n.math("ADD", 0.3, n.math("MULTIPLY", streak, 0.2)), 0.0, n.bump(streak, 0.08, 0.001))


def bamboo_leaf(name="BambooLeaf"):
    n = Nodes(name)
    p = n.coords(1.0)
    color = n.mix(srgb("#3f6e21"), srgb("#7aa03a"), n.noise(p, 8.0, 3.0))
    color = n.mix(color, srgb("#b9a24c"), n.ramp(n.noise(p, 3.0, 3.0), 0.68, 0.8))
    return n.finish(color, 0.55, 0.0, None)


def natural_bamboo(name="NaturalBamboo"):
    """Dried bamboo and lacquered thread, for the umbrella frame."""
    n = Nodes(name)
    streak = n.noise(n.coords((60, 4, 60)), 3.0, 3.0)
    color = n.mix(srgb("#b88a4e"), srgb("#e0c08a"), streak)
    return n.finish(color, 0.5, 0.0, n.bump(streak, 0.1, 0.001))


def thread(name="Thread"):
    """The stitched thread ring (かがり糸) of a paper umbrella: colored bands."""
    n = Nodes(name)
    bands = n.wave(n.coords(1.0), 40.0, 0.0, 0.0, "Z", bands=False)
    color = n.mix(srgb("#e9e1cf"), srgb("#c23a3a"), n.ramp(bands, 0.45, 0.55))
    color = n.mix(color, srgb("#2b4f8f"), n.ramp(n.wave(n.coords(1.0), 13.0, 0.0, 0.0, "Z", bands=False), 0.8, 0.9))
    return n.finish(color, 0.8, 0.0, n.bump(bands, 0.3, 0.001))


def cherry_bark(name="CherryBark"):
    """Cherry bark: dark, glossy red-brown, ringed with pale horizontal lenticels."""
    n = Nodes(name)
    p = n.coords(1.0)
    tone = n.noise(p, 3.0, 5.0, 0.6)
    color = n.mix(srgb("#4a3028"), srgb("#6b4a3a"), tone)
    # lenticels: short horizontal dashes, banded up the trunk
    bands = n.wave(n.coords((1, 1, 1)), 14.0, 1.5, 2.0, direction="Z")
    dashes = n.math("MULTIPLY", n.ramp(bands, 0.82, 0.92), n.ramp(n.noise(n.coords((2, 2, 30)), 2.0, 2.0), 0.45, 0.6))
    color = n.mix(color, srgb("#a08670"), n.math("MULTIPLY", dashes, 0.7))
    height = n.math("ADD", n.math("MULTIPLY", dashes, 0.5), n.math("MULTIPLY", n.noise(p, 30.0, 3.0), 0.25))
    return n.finish(color, 0.45, 0.0, n.bump(height, 0.35, 0.004))


def blossom(name="Blossom"):
    """Clouds of cherry blossom: pale pink florets with deeper hearts, a few young leaves in the shade beneath."""
    n = Nodes(name)
    p = n.coords(1.0)
    florets = n.voronoi(n.coords(1.0), 42.0)
    clumps = n.noise(p, 5.0, 5.0, 0.6)
    pink = n.mix(srgb("#f08db3"), srgb("#ffd6e5"), n.math("ADD", n.math("MULTIPLY", clumps, 0.5), n.math("MULTIPLY", florets, 0.7)))
    pink = n.mix(pink, srgb("#fff0f5"), n.math("MULTIPLY", n.ramp(florets, 0.55, 0.85), 0.7))
    leaves = n.mix(srgb("#5c6b2e"), srgb("#8a5a2e"), n.noise(p, 20.0, 3.0))
    leafy = n.math("MULTIPLY", n.ramp(n.up(), -0.2, -0.8), 0.7)
    color = n.mix(pink, leaves, leafy)
    height = n.math("ADD", n.math("MULTIPLY", n.math("SUBTRACT", 1.0, florets), 0.7), n.math("MULTIPLY", clumps, 0.5))
    return n.finish(color, 0.8, 0.0, n.bump(height, 0.9, 0.02))
