import os
from typing import Dict, Optional, Tuple
import customtkinter as ctk

from core.config import get_resource_path

try:
    from PIL import Image, ImageDraw
    _HAS_PIL = True
except Exception:
    _HAS_PIL = False

_ICON_CACHE: Dict[Tuple[str, int, str], "ctk.CTkImage"] = {}
_BRAND_CACHE: Dict[int, "ctk.CTkImage"] = {}


def render_icon_pil(name: str, size: int = 16, color: str = "#F3F5FA") -> Optional["Image.Image"]:
    """
    Dibuja iconos vectoriales coherentes mediante supersampling 4x (better-ui/icons.md),
    con trazo efectivo uniforme (~2px a 16px) y recoloración por estado.
    """
    if not _HAS_PIL:
        return None

    scale = 4
    s = size * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    w = max(4, round(2.0 * scale * (size / 16.0)))

    def p(nx: float, ny: float) -> Tuple[float, float]:
        return nx * s, ny * s

    if name == "target":
        # Retícula de puntería para Generador
        r1 = s * 0.34
        cx = cy = s * 0.5
        draw.ellipse([cx - r1, cy - r1, cx + r1, cy + r1], outline=color, width=w)
        r2 = s * 0.11
        draw.ellipse([cx - r2, cy - r2, cx + r2, cy + r2], fill=color)
        draw.line([p(0.5, 0.08), p(0.5, 0.25)], fill=color, width=w)
        draw.line([p(0.5, 0.75), p(0.5, 0.92)], fill=color, width=w)
        draw.line([p(0.08, 0.5), p(0.25, 0.5)], fill=color, width=w)
        draw.line([p(0.75, 0.5), p(0.92, 0.5)], fill=color, width=w)

    elif name == "activity":
        # Pulso de telemetría para Monitor en Vivo
        pts = [p(0.08, 0.55), p(0.28, 0.55), p(0.40, 0.20), p(0.58, 0.80), p(0.72, 0.45), p(0.92, 0.45)]
        draw.line(pts, fill=color, width=w, joint="curve")

    elif name == "sliders":
        # Controles horizontales para Ajustes
        for y_norm, knob_x in ((0.25, 0.35), (0.50, 0.68), (0.75, 0.42)):
            y = y_norm * s
            kx = knob_x * s
            kr = s * 0.09
            draw.line([(s * 0.12, y), (kx - kr, y)], fill=color, width=w)
            draw.line([(kx + kr, y), (s * 0.88, y)], fill=color, width=w)
            draw.ellipse([kx - kr, y - kr, kx + kr, y + kr], outline=color, width=w)

    elif name == "folder":
        # Carpeta para Explorar / Abrir Carpeta
        pts = [
            p(0.12, 0.24),
            p(0.40, 0.24),
            p(0.48, 0.34),
            p(0.88, 0.34),
            p(0.88, 0.78),
            p(0.12, 0.78),
            p(0.12, 0.24),
        ]
        draw.line(pts, fill=color, width=w, joint="curve")

    elif name == "copy":
        # Dos hojas superpuestas para Copiar
        draw.rounded_rectangle(
            [s * 0.34, s * 0.30, s * 0.84, s * 0.84],
            radius=max(2, s * 0.08),
            outline=color,
            width=w,
        )
        back_pts = [p(0.24, 0.66), p(0.16, 0.66), p(0.16, 0.16), p(0.66, 0.16), p(0.66, 0.24)]
        draw.line(back_pts, fill=color, width=w, joint="curve")

    elif name == "check":
        # Marca de confirmación tras copiar
        draw.line([p(0.18, 0.54), p(0.40, 0.76), p(0.82, 0.26)], fill=color, width=w, joint="curve")

    elif name == "play":
        # Triángulo sólido ópticamente centrado (+2% hacia la punta)
        draw.polygon([p(0.28, 0.18), p(0.80, 0.50), p(0.28, 0.82)], fill=color)

    elif name == "pause":
        # Dos barras verticales limpias
        draw.rounded_rectangle([s * 0.24, s * 0.20, s * 0.42, s * 0.80], radius=max(1, s * 0.05), fill=color)
        draw.rounded_rectangle([s * 0.58, s * 0.20, s * 0.76, s * 0.80], radius=max(1, s * 0.05), fill=color)

    elif name == "refresh":
        # Flecha circular de sincronización
        bbox = [s * 0.18, s * 0.18, s * 0.82, s * 0.82]
        draw.arc(bbox, start=35, end=310, fill=color, width=w)
        draw.polygon([p(0.82, 0.22), p(0.84, 0.44), p(0.62, 0.40)], fill=color)

    elif name == "rotate_ccw":
        # Flecha antihoraria para Restablecer Posición
        bbox = [s * 0.20, s * 0.20, s * 0.82, s * 0.82]
        draw.arc(bbox, start=215, end=140, fill=color, width=w)
        draw.polygon([p(0.18, 0.22), p(0.16, 0.44), p(0.38, 0.40)], fill=color)

    elif name == "trash":
        # Papelera para Limpiar log
        draw.line([p(0.16, 0.26), p(0.84, 0.26)], fill=color, width=w)
        draw.line([p(0.36, 0.26), p(0.36, 0.16), p(0.64, 0.16), p(0.64, 0.26)], fill=color, width=w)
        draw.line([p(0.26, 0.26), p(0.30, 0.82), p(0.70, 0.82), p(0.74, 0.26)], fill=color, width=w, joint="curve")

    elif name == "layers":
        # Capas superpuestas para pruebas de HUD overlays
        draw.polygon([p(0.50, 0.16), p(0.88, 0.36), p(0.50, 0.56), p(0.12, 0.36)], outline=color, width=w)
        draw.line([p(0.14, 0.54), p(0.50, 0.72), p(0.86, 0.54)], fill=color, width=w, joint="curve")
        draw.line([p(0.14, 0.70), p(0.50, 0.88), p(0.86, 0.70)], fill=color, width=w, joint="curve")

    return img.resize((size, size), Image.Resampling.LANCZOS)


def get_icon(name: str, size: int = 16, color: str = "#F3F5FA") -> Optional[ctk.CTkImage]:
    """Retorna un CTkImage cacheado para el icono solicitado."""
    if not _HAS_PIL:
        return None
    key = (name, size, color)
    if key in _ICON_CACHE:
        return _ICON_CACHE[key]

    pil_img = render_icon_pil(name, size=size, color=color)
    if pil_img is None:
        return None

    ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(size, size))
    _ICON_CACHE[key] = ctk_img
    return ctk_img


def get_brand_mark(size: int = 26) -> Optional[ctk.CTkImage]:
    """Carga el isotipo oficial de KPA desde assets/kpa_mark.png."""
    if not _HAS_PIL:
        return None
    if size in _BRAND_CACHE:
        return _BRAND_CACHE[size]

    mark_path = get_resource_path(os.path.join("assets", "kpa_mark.png"))
    if not os.path.isfile(mark_path):
        return None

    try:
        pil_img = Image.open(mark_path).convert("RGBA")
        ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(size, size))
        _BRAND_CACHE[size] = ctk_img
        return ctk_img
    except Exception:
        return None
