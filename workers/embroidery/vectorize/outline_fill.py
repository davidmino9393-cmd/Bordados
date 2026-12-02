"""Relleno con borde: una pieza de color rodeada por un trazo oscuro (estilo calcomanía) se cose como un digitalizador.

El relleno va en tatami y entra medio borde por debajo del trazo; el trazo se cose después como un zigzag continuo de
ancho parejo cuya línea media es el contorno de ese relleno. El borde se construye desde la pieza de color, no desde los
píxeles oscuros: así sale parejo aunque en la imagen esté dentado, roto o fusionado entre letras vecinas (Floricienta:
la frase amarilla con contorno negro y las margaritas). Las piezas oscuras que esos bordes explican no se cosen aparte.
Los caminos de E1 no cambian: esto decide cómo se cose, no qué se dibuja.
"""
from dataclasses import dataclass, field
import math

from PIL import Image, ImageChops, ImageOps

from . import stitchable
from .types import check_cancel

DARK_LUMINANCE = 0.30          # un hilo de borde es casi negro: luminancia relativa (0-1) por debajo de esto
MIN_PIECE_AREA_MM2 = 1.5       # piezas más chicas no llevan relleno con borde
SEARCH_MM = 1.0                # el trazo oscuro rodea la pieza a alguna distancia hasta esta (entre medio, el antialias)
MIN_ENCLOSED_SHARE = 0.60      # ... en al menos esta fracción del contorno
BORDER_MIN_MM, BORDER_MAX_MM = 0.8, 1.6
CONSUMED_SHARE = 0.85          # una pieza oscura que los bordes cubren en esta fracción no se cose aparte
BORDER_SPACING_MM = 0.40       # zigzag pico a pico: el satén estándar de la guía
SMOOTHING_PASSES = 2           # corte de esquinas (Chaikin): saca el escalón de píxel sin mover el contorno más de 1/2 px
BORDER_NODE_SPACING_MM = 0.5     # el zigzag se arma por tramo: tramos de 0,07 mm (tras suavizar) lo dejan angosto e irregular
NARROW_FILL_MM = 4.0           # ancho medio (2·área/perímetro) bajo el cual el refuerzo de 1,5 mm de margen no entra
BORDER_ROLE = "outline_border"
FILL_ROLE = "outlined_fill"
COVERED = "covered_by_outline_border"
BORDER_INDEX_FROM = 1_000_000   # los bordes no comparten índice con los anillos del objeto oscuro


@dataclass
class Plan:
    dark_object_id: str | None = None
    fills: dict = field(default_factory=dict)       # object_id -> {ring_index: {"rings": [...], "width_mm": w}}
    borders: list = field(default_factory=list)     # (ring_mm, width_mm, source_object_id, source_ring_index)
    consumed: dict = field(default_factory=dict)    # object_id -> ring indices the borders explain (outline ink, antialias)


def luminance(color):
    r, g, b = (int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _dark_object(document):
    dark = [o for o in document.objects if luminance(o.work_color) < DARK_LUMINANCE]
    return min(dark, key=lambda o: luminance(o.work_color)) if dark else None


def _count(image):
    return image.histogram()[255]


def smooth(ring, passes=SMOOTHING_PASSES):
    """Chaikin sobre un anillo cerrado: un contorno calcado de píxeles sale escalonado y la puntada lo copia (Floricienta,
    0,28 mm/px). Si el anillo suavizado se cruzara consigo mismo, queda el original."""
    current = list(ring)
    for _ in range(passes):
        if len(current) < 3:
            return list(ring)
        nxt = []
        for a, b in zip(current, current[1:] + current[:1]):
            nxt.append((.75 * a[0] + .25 * b[0], .75 * a[1] + .25 * b[1]))
            nxt.append((.25 * a[0] + .75 * b[0], .25 * a[1] + .75 * b[1]))
        current = nxt
    current = [(round(x, 4), round(y, 4)) for x, y in current]
    return current if stitchable.simple_ring(current) else list(ring)


def resample(ring, spacing=BORDER_NODE_SPACING_MM):
    """Puntos cada `spacing` mm a lo largo de un anillo cerrado (al menos 8), para que el zigzag tenga tramos parejos."""
    closed = list(ring) + [ring[0]]
    lengths = [math.dist(a, b) for a, b in zip(closed, closed[1:])]
    total = sum(lengths)
    count = max(8, round(total / spacing))
    if not total:
        return list(ring)
    points, walked, i = [], 0., 0
    for k in range(count):
        target = k * total / count
        while walked + lengths[i] < target and i < len(lengths) - 1:
            walked += lengths[i]
            i += 1
        t = (target - walked) / lengths[i] if lengths[i] else 0
        a, b = closed[i], closed[i + 1]
        points.append((round(a[0] + (b[0] - a[0]) * t, 4), round(a[1] + (b[1] - a[1]) * t, 4)))
    return points if stitchable.simple_ring(points) else list(ring)


def _enclosure(piece, near, search, cancel):
    """La mayor fracción de un anillo de 1 px alrededor de la pieza que cae sobre el trazo oscuro, a 1..search px."""
    from . import reference_geometry as rg
    best, inner = 0., piece
    for radius in range(1, search + 1):
        outer = rg._disk_dilate(piece, radius, cancel)
        ring = ImageChops.subtract(outer, inner)
        if _count(ring):
            best = max(best, _count(ImageChops.multiply(ring, near)) / _count(ring))
        inner = outer
    return best


def plan(document, scale, grid_origin, tolerance, cancel=None):
    from . import reference_geometry as rg
    result = Plan()
    dark = _dark_object(document)
    if dark is None:
        return result
    result.dark_object_id = dark.object_id
    page = rg._coloured_pages(document, scale, cancel).get(dark.object_id)
    if page is None:
        return result
    covered = Image.new("L", page.size, 0)
    search = max(1, round(SEARCH_MM / scale))
    reach = max(1, round(BORDER_MAX_MM / scale))
    for obj in document.objects:
        if obj.object_id == dark.object_id or stitchable.is_near_white(obj.work_color):
            continue
        for index, outer, holes in rg._components(obj.path_data_mm, cancel):
            check_cancel(cancel)
            if stitchable.ring_area_mm2(outer) < MIN_PIECE_AREA_MM2:
                continue
            image, origin = rg._mask([outer, *holes], scale, cancel, grid_origin)
            pad = reach + 2
            piece = ImageOps.expand(image, pad, fill=0)
            left, top = round(origin[0]) - pad, round(origin[1]) - pad
            near = page.crop((left, top, left + piece.width, top + piece.height))
            if _enclosure(piece, near, search, cancel) < MIN_ENCLOSED_SHARE:
                continue
            # Ancho del trazo: la tinta oscura de la franja es una banda de ancho w alrededor de un contorno de perímetro P;
            # su línea media mide P + πw, así que área = w (P + πw). El perímetro sale del contorno simplificado (contar
            # píxeles de borde lo subestima en las diagonales).
            band = ImageChops.subtract(rg._disk_dilate(piece, reach, cancel), piece)
            area = _count(ImageChops.multiply(band, near)) * scale * scale
            contour = rg._mask_contours(piece, (origin[0] - pad, origin[1] - pad), scale, tolerance, cancel)
            perimeter = sum(math.dist(a, b) for ring in contour for a, b in zip(ring, ring[1:] + ring[:1]))
            measured = (math.sqrt(perimeter ** 2 + 4 * math.pi * area) - perimeter) / (2 * math.pi) if perimeter else 0
            width = min(BORDER_MAX_MM, max(BORDER_MIN_MM, measured))
            grown = rg._disk_dilate(piece, max(1, round(width / 2 / scale)), cancel)
            rings = [smooth(ring) for ring in rg._mask_contours(grown, (origin[0] - pad, origin[1] - pad), scale, tolerance, cancel)]
            if not rings:
                continue
            mean_width = 2 * stitchable.ring_area_mm2(outer) / perimeter if perimeter else 0
            result.fills.setdefault(obj.object_id, {})[index] = {"rings": rings, "width_mm": width,
                                                                 "narrow": mean_width < NARROW_FILL_MM}
            result.borders.extend((resample(ring_mm), width, obj.object_id, index) for ring_mm in rings)
            explained = rg._disk_dilate(piece, max(1, round(1.25 * width / scale)), cancel)
            covered.paste(ImageChops.lighter(covered.crop((left, top, left + piece.width, top + piece.height)), explained),
                          (left, top))
    if not result.borders:
        return result
    # La tinta del contorno y el antialias entre el color y el negro (marrones, dorados) quedan explicados por los bordes.
    for obj in document.objects:
        own = result.fills.get(obj.object_id, {})
        for index, outer, holes in rg._components(obj.path_data_mm, cancel):
            if index in own:
                continue
            image, origin = rg._mask([outer, *holes], scale, cancel, grid_origin)
            left, top = round(origin[0]), round(origin[1])
            inside = ImageChops.multiply(image, covered.crop((left, top, left + image.width, top + image.height)))
            total = _count(image)
            if total and _count(inside) / total >= CONSUMED_SHARE:
                result.consumed.setdefault(obj.object_id, set()).add(index)
    return result


def fill_unit(index, rings, width, stats, area, narrow=False):
    points = [p for ring in rings for p in ring]
    return {"ring_index": index, "width": stats, "area_mm2": area, "technique": "fill", "local_width_mm": width,
            "pull_compensation_mm": .25, "row_spacing_mm": .35, "satin_limitation": None, "geometry_role": FILL_ROLE,
            "stitch_path_mm": None, "satin": None, "derivation": "outlined_piece_grown_half_border_under_the_outline",
            # Guía 2.3/6.3: en piezas angostas (trazos de letra) el refuerzo con margen de 1,5 mm no entra: va sin refuerzo.
            "fill_path_mm": " ".join(stitchable._format_ring(r) for r in rings), "omitted": None, "micro": narrow,
            "height_mm": max(y for _, y in points) - min(y for _, y in points),
            "entry_mm": rings[0][0], "exit_mm": rings[0][0], "fallback_reason": None}


def border_unit(number, ring, width, source):
    closed = list(ring) + [ring[0]]
    length = sum(math.dist(a, b) for a, b in zip(closed, closed[1:]))
    path = "M " + " L ".join(f"{x:.4f},{y:.4f}" for x, y in ring) + " Z"
    return {"ring_index": number, "width": {}, "area_mm2": length * width, "technique": "running",
            "local_width_mm": width, "border_width_mm": width, "pull_compensation_mm": 0, "row_spacing_mm": None,
            "geometry_role": BORDER_ROLE, "border_of": source, "stitch_path_mm": path, "satin": None, "fill_path_mm": None,
            "omitted": None, "micro": False, "length_mm": length, "running_stitch_length_mm": None,
            "height_mm": max(y for _, y in ring) - min(y for _, y in ring), "entry_mm": ring[0], "exit_mm": ring[0],
            "derivation": "contour_of_the_outlined_fill_as_zigzag_centreline"}
