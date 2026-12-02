"""Generate Microsoft Store MSIX visual assets and Windows app.ico using Pillow."""

from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw


ASSETS_DIR = Path(__file__).resolve().parent / "Assets"


def render_icon(width: int, height: int) -> Image.Image:
    img = Image.new("RGBA", (width, height), (15, 23, 42, 255))
    draw = ImageDraw.Draw(img)

    # Centered rounded blue-cyan badge
    side = int(min(width, height) * 0.72)
    x0 = (width - side) // 2
    y0 = (height - side) // 2
    x1 = x0 + side
    y1 = y0 + side
    radius = max(4, int(side * 0.24))

    draw.rounded_rectangle([x0, y0, x1, y1], radius=radius, fill=(37, 99, 235, 255))

    # Inner cyan ring arc representing RAM gauge
    pad = max(3, int(side * 0.22))
    stroke = max(2, int(side * 0.10))
    draw.arc(
        [x0 + pad, y0 + pad, x1 - pad, y1 - pad],
        start=135,
        end=405,
        fill=(255, 255, 255, 255),
        width=stroke,
    )

    # Center dot
    cx, cy = width // 2, height // 2
    r = max(2, int(side * 0.09))
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(56, 189, 248, 255))
    return img


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    specs = {
        "StoreLogo.png": (50, 50),
        "StoreLogo.scale-200.png": (100, 100),
        "Square44x44Logo.png": (44, 44),
        "Square44x44Logo.scale-200.png": (88, 88),
        "Square150x150Logo.png": (150, 150),
        "Square150x150Logo.scale-200.png": (300, 300),
        "Wide310x150Logo.png": (310, 150),
        "Wide310x150Logo.scale-200.png": (620, 300),
    }
    for filename, (w, h) in specs.items():
        render_icon(w, h).save(ASSETS_DIR / filename, format="PNG")

    ico_base = render_icon(256, 256)
    ico_base.save(
        ASSETS_DIR / "app.ico",
        format="ICO",
        sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print(f"Generated Microsoft Store assets in: {ASSETS_DIR}")


if __name__ == "__main__":
    main()
