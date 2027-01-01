"""One-off asset generator: turn the brand master into transparent app assets.

The master (logo_new.png) is the mark exported over a transparency checkerboard,
so the grid is baked into the pixels and the file reports no alpha channel at
all. This keys that background out and restores full-strength colour on the
anti-aliased edges, so the mark never renders as a grey box on dark UI. If a
master with a real alpha channel is dropped in, it is used as-is.
"""
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "logo_new.png"
DESKTOP_RES = ROOT / "desktop" / "resources"
FRONTEND_PUBLIC = ROOT / "frontend" / "public"


NEUTRAL_CHROMA = 12.0  # background pixels are grey/white; artwork is saturated


def load_master() -> Image.Image:
    """Return the mark with a real alpha channel, from either master format."""
    src = Image.open(SRC)
    if src.mode == "RGBA" and src.getextrema()[3][0] < 200:
        return src
    return make_transparent(src)


def make_transparent(src: Image.Image) -> Image.Image:
    """Recover the mark's alpha from a flattened export.

    The mark is one saturated hue over a neutral background, so compositing
    ``observed = a*mark + (1-a)*bg`` leaves ``chroma(observed) = a*chroma(mark)``.
    Dividing by the mark's own chroma therefore recovers coverage exactly, and
    un-compositing against the *nearest neutral* pixel handles both checker
    tones instead of assuming one flat background.
    """
    arr = np.asarray(src.convert("RGB"), dtype=np.float64)
    chroma = arr.max(axis=2) - arr.min(axis=2)
    artwork = chroma >= NEUTRAL_CHROMA
    # Median, not max: the interior is a flat colour, so normalising by it puts
    # the body of the mark at full opacity and scales only the edge ramp.
    ref = np.median(chroma[artwork])

    alpha = (chroma - NEUTRAL_CHROMA) / max(ref - NEUTRAL_CHROMA, 1.0)
    alpha = np.clip(alpha, 0.0, 1.0)
    alpha = np.where(alpha < 0.04, 0.0, alpha)

    _, (near_row, near_col) = ndimage.distance_transform_edt(~artwork, return_indices=True)
    bg = arr[near_row, near_col]

    safe = np.maximum(alpha, 1e-6)[..., None]
    straight = np.clip((arr - (1.0 - alpha[..., None]) * bg) / safe, 0.0, 255.0)
    # Where alpha is 0 the colour is meaningless; use the mark's own colour so
    # downscaling never blends the background grey into the edge.
    straight = np.where((alpha > 0)[..., None], straight, np.median(straight[alpha > 0.98], axis=0))

    out = np.dstack([straight, alpha * 255.0]).round().astype(np.uint8)
    return Image.fromarray(out, "RGBA")



def main() -> None:
    logo = load_master()
    print(f"source: {SRC.name} {logo.size} alpha={logo.getextrema()[3]}")
    # Trim to the recovered alpha so the mark is tight, then give icons only a
    # small breathing margin. A square icon needs equal sides, so centre-pad.
    logo = logo.crop(logo.getbbox())
    print(f"master (trimmed): {logo.size}")

    side = int(max(logo.size) * 1.04)  # ~2% margin each side
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.alpha_composite(
        logo, ((side - logo.width) // 2, (side - logo.height) // 2)
    )

    for d in (DESKTOP_RES, FRONTEND_PUBLIC):
        d.mkdir(parents=True, exist_ok=True)

    # Desktop master: 512px covers every size Windows asks for (the largest
    # taskbar/Alt-Tab variant is 256px), and quantising keeps the committed
    # asset small enough that a source checkout stays light. icons.py loads the
    # datamentor_logo.* names; app_logo.* are the older copies of the same art.
    desktop_master = quantize(square.resize((512, 512), Image.LANCZOS))
    for name in ("datamentor_logo.png", "app_logo.png"):
        desktop_master.save(DESKTOP_RES / name)
    square.resize((128, 128), Image.LANCZOS).save(DESKTOP_RES / "app_logo_small.png")

    # The web copy is only ever rendered at ~56px CSS, so a 256px master stays
    # sharp on HiDPI displays. The artwork is a smooth gradient, which is very
    # expensive in truecolor, so quantise to a palette to keep the download small.
    web = square.resize((256, 256), Image.LANCZOS)
    quantize(web).save(FRONTEND_PUBLIC / "logo.png", optimize=True)
    print("wrote desktop masters, frontend/public/logo.png (256px palette)")

    favicon_dir = FRONTEND_PUBLIC
    for size in (16, 32, 48, 192):
        quantize(square.resize((size, size), Image.LANCZOS)).save(
            favicon_dir / f"favicon-{size}.png", optimize=True
        )
    # Apple touch icon for iOS home screens.
    quantize(square.resize((180, 180), Image.LANCZOS)).save(
        favicon_dir / "apple-touch-icon.png", optimize=True
    )
    (favicon_dir / "favicon.svg").write_text(to_svg(square), encoding="utf-8")
    print("wrote favicons (16/32/48/192, .ico, apple-touch-icon, .svg)")

    # Multi-resolution ICO so Windows picks a crisp size per context. Quantise
    # first: PIL otherwise writes uncompressed BGRA frames, which is ~8x larger.
    ico_src = quantize(square.resize((256, 256), Image.LANCZOS))
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    for name in ("datamentor_logo.ico", "app_logo.ico"):
        ico_src.save(DESKTOP_RES / name, sizes=sizes)
    ico_src.save(favicon_dir / "favicon.ico", sizes=sizes)
    print("wrote datamentor_logo.ico, app_logo.ico, favicon.ico")



def quantize(image: Image.Image) -> Image.Image:
    """Reduce to a palette while preserving the alpha edge.

    The mark is a single smooth orange gradient, so 256 colours reproduce it
    exactly while cutting the encoded size by an order of magnitude. ``RGBA`` is
    required so the transparent background survives the conversion.
    """
    return image.convert("RGBA").quantize(colors=256, method=Image.FASTOCTREE)


def to_svg(square: Image.Image) -> str:
    """Emit an SVG favicon by embedding the rasterised mark.

    The source is a raster PNG, so rather than approximate the curves with a
    hand-written path this embeds the true artwork. That keeps the browser tab
    icon pixel-identical to the desktop mark at any size.
    """
    import base64
    import io

    buf = io.BytesIO()
    square.resize((128, 128), Image.LANCZOS).save(buf, format="PNG", optimize=True)
    encoded = base64.b64encode(buf.getvalue()).decode("ascii")
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" '
        'width="128" height="128" role="img" aria-label="DataMentor AI">'
        f'<image width="128" height="128" href="data:image/png;base64,{encoded}"/>'
        "</svg>\n"
    )


if __name__ == "__main__":
    main()
