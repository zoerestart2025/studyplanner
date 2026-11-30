"""Convert pixel-art PNGs (assets/*.png) into SVG files (assets/svg/*.svg).

Every visible pixel becomes a small square. Neighbouring pixels of the same
colour in a row are merged into one rectangle to keep the files small.

Setup:  pip install pillow
Run:    python png_to_svg.py
"""

from pathlib import Path

from PIL import Image

ASSETS_DIR = Path(__file__).parent / "assets"
OUT_DIR = ASSETS_DIR / "svg"


def png_to_svg(png_path: Path, svg_path: Path) -> None:
    img = Image.open(png_path).convert("RGBA")
    width, height = img.size
    pixels = img.load()

    rects = []
    for y in range(height):
        x = 0
        while x < width:
            r, g, b, a = pixels[x, y]
            if a == 0:  # fully transparent: skip
                x += 1
                continue
            # extend the run while the next pixels have the same colour
            run = 1
            while x + run < width and pixels[x + run, y] == (r, g, b, a):
                run += 1
            colour = f"#{r:02x}{g:02x}{b:02x}"
            opacity = "" if a == 255 else f' fill-opacity="{a / 255:.2f}"'
            rects.append(
                f'<rect x="{x}" y="{y}" width="{run}" height="1" fill="{colour}"{opacity}/>'
            )
            x += run

    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width * 10}" height="{height * 10}" shape-rendering="crispEdges">\n'
        + "\n".join(rects)
        + "\n</svg>\n"
    )
    svg_path.write_text(svg, encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pngs = sorted(ASSETS_DIR.glob("*.png"))
    if not pngs:
        print(f"No PNG files found in {ASSETS_DIR}")
        return
    for png in pngs:
        svg = OUT_DIR / f"{png.stem}.svg"
        png_to_svg(png, svg)
        print(f"{png.name} -> {svg.relative_to(ASSETS_DIR.parent)}")


if __name__ == "__main__":
    main()