"""
Genera los activos visuales oficiales de KPA (Obsidian Telemetry):
- assets/kpa_mark.png (256x256 RGBA)
- assets/kpa.ico (multi-resolución 16..256px)
"""
import os
from PIL import Image, ImageDraw

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(ROOT_DIR, "assets")


def render_brand_image(master_size: int = 512) -> Image.Image:
    img = Image.new("RGBA", (master_size, master_size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Fondo cuadrado redondeado Obsidian (#0E121A) con borde sutil (#263042)
    margin = int(master_size * 0.04)
    radius = int(master_size * 0.22)
    border_w = max(2, int(master_size * 0.025))
    draw.rounded_rectangle(
        [margin, margin, master_size - margin, master_size - margin],
        radius=radius,
        fill="#0E121A",
        outline="#263042",
        width=border_w,
    )

    cx = cy = master_size // 2

    # Anillo de precisión segmentado (#38BDF8) — cuatro arcos con pausas cardinales
    ring_r = int(master_size * 0.27)
    ring_w = max(4, int(master_size * 0.055))
    bbox = [cx - ring_r, cy - ring_r, cx + ring_r, cy + ring_r]
    for start_deg, end_deg in ((22, 68), (112, 158), (202, 248), (292, 338)):
        draw.arc(bbox, start=start_deg, end=end_deg, fill="#38BDF8", width=ring_w)

    # Retículas cardinales (arriba, abajo, izquierda, derecha)
    tick_inner = int(master_size * 0.16)
    tick_outer = int(master_size * 0.34)
    tick_w = max(4, int(master_size * 0.052))

    # Top, Bottom, Left, Right
    draw.line([(cx, cy - tick_outer), (cx, cy - tick_inner)], fill="#38BDF8", width=tick_w)
    draw.line([(cx, cy + tick_inner), (cx, cy + tick_outer)], fill="#38BDF8", width=tick_w)
    draw.line([(cx - tick_outer, cy), (cx - tick_inner, cy)], fill="#38BDF8", width=tick_w)
    draw.line([(cx + tick_inner, cy), (cx + tick_outer, cy)], fill="#38BDF8", width=tick_w)

    # Punto central de alta precisión (#F3F5FA)
    dot_r = int(master_size * 0.062)
    draw.ellipse(
        [cx - dot_r, cy - dot_r, cx + dot_r, cy + dot_r],
        fill="#F3F5FA",
    )

    return img


def main() -> None:
    os.makedirs(ASSETS_DIR, exist_ok=True)
    master = render_brand_image(512)

    mark_path = os.path.join(ASSETS_DIR, "kpa_mark.png")
    mark_256 = master.resize((256, 256), Image.Resampling.LANCZOS)
    mark_256.save(mark_path, format="PNG")

    ico_path = os.path.join(ASSETS_DIR, "kpa.ico")
    ico_sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    master.save(ico_path, format="ICO", sizes=ico_sizes)

    print(f"Generated:\n  {mark_path}\n  {ico_path}")


if __name__ == "__main__":
    main()
