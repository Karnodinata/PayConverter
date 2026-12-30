"""Script pembuat aset offline: unduh font Press Start 2P dan buat ikon brutalist."""

from __future__ import annotations

import urllib.request
from pathlib import Path
from PIL import Image, ImageDraw

ROOT_DIR = Path(__file__).resolve().parent.parent
FONT_DIR = ROOT_DIR / "src" / "payconvert" / "ui" / "fonts"
ASSET_DIR = ROOT_DIR / "src" / "payconvert" / "ui" / "assets"

FONT_URL = (
    "https://raw.githubusercontent.com/google/fonts/main/ofl/"
    "pressstart2p/PressStart2P-Regular.ttf"
)


def download_press_start_font() -> Path:
    """Mengunduh font Press Start 2P agar aplikasi berjalan 100% offline."""
    FONT_DIR.mkdir(parents=True, exist_ok=True)
    target = FONT_DIR / "PressStart2P-Regular.ttf"
    if target.exists() and target.stat().st_size > 10_000:
        return target

    req = urllib.request.Request(
        FONT_URL,
        headers={"User-Agent": "PayConvert-AssetBuilder/1.0"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = resp.read()
    target.write_bytes(data)
    return target


def _draw_pixel_glyph(draw: ImageDraw.ImageDraw, ox: int, oy: int, scale: int) -> None:
    """Menggambar ikon panah dokumen bergaya pixel brutalist."""
    ink = (24, 23, 21, 255)
    white = (255, 255, 255, 255)
    # Bentuk lembaran dokumen putih di atas latar oranye
    draw.rectangle([ox, oy, ox + 10 * scale, oy + 12 * scale], fill=white, outline=ink, width=scale)
    # Lipatan sudut kanan atas
    draw.rectangle([ox + 7 * scale, oy, ox + 10 * scale, oy + 3 * scale], fill=(217, 212, 199, 255), outline=ink, width=scale)
    # Garis teks pixel di dalam dokumen
    draw.rectangle([ox + 2 * scale, oy + 5 * scale, ox + 8 * scale, oy + 6 * scale], fill=ink)
    draw.rectangle([ox + 2 * scale, oy + 8 * scale, ox + 6 * scale, oy + 9 * scale], fill=ink)


def generate_brutalist_icon() -> tuple[Path, Path]:
    """Membuat icon.png dan icon.ico bergaya hand-drawn brutalism."""
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    size = 256
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    ink = (24, 23, 21, 255)
    cream = (245, 239, 224, 255)
    orange = (255, 92, 26, 255)

    # Bayangan brutalist keras di kanan-bawah
    draw.rectangle([28, 28, 236, 236], fill=ink)
    # Kotak dasar krem dengan garis tinta tebal
    draw.rectangle([16, 16, 224, 224], fill=cream, outline=ink, width=10)
    # Pita oranye terang di bagian dalam
    draw.rectangle([32, 32, 208, 110], fill=orange, outline=ink, width=8)
    # Simbol pixel dokumen & konversi
    _draw_pixel_glyph(draw, 62, 56, 11)

    png_path = ASSET_DIR / "icon.png"
    ico_path = ASSET_DIR / "icon.ico"
    img.save(png_path, format="PNG")
    img.save(
        ico_path,
        format="ICO",
        sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    return png_path, ico_path


def main() -> None:
    """Titik masuk pembuatan seluruh aset statis lokal."""
    font_path = download_press_start_font()
    png_path, ico_path = generate_brutalist_icon()
    print(f"Font siap: {font_path} ({font_path.stat().st_size} bytes)")
    print(f"Ikon siap: {png_path}, {ico_path}")


if __name__ == "__main__":
    main()
