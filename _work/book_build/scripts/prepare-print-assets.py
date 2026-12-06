"""
Prepare privacy-redacted certificates and >=300 ppi print-optimized assets
into _work/book_build/processed_assets/ without touching 03_optimized_assets/.
"""

import json
import os
import re
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from PIL import Image, ImageFilter

BOOK_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BOOK_DIR.parent.parent
OPT_DIR = ROOT_DIR / "03_optimized_assets"
FONTS_SRC_DIR = ROOT_DIR / "05_handoff" / "fonts"
OUT_DIR = BOOK_DIR / "processed_assets"
REDACTED_DIR = OUT_DIR / "redacted"
RASTER_DIR = OUT_DIR / "opt"
STATIC_FONTS_DIR = OUT_DIR / "fonts"

# Target placed long-edge in mm (generous upper bound per asset so effective PPI >= 320)
PLACED_LONG_MM = {
    "A-01.1-01": 163.0,  # cover hero width 163mm
    "A-03.1-02": 112.0,  # A0 poster height 112mm
    "A-03.2-01": 45.0,
    "A-03.3-01": 45.0,
    "A-03.S07": 50.0,
    "A-03.S11": 50.0,
    "A-03.S08": 48.0,
    "A-03.S02": 48.0,
    "A-04.S02": 112.0,
    "A-04.S01": 112.0,
    "A-04.3-13": 50.0,
    "A-04.3-15": 50.0,
    "A-04.2-04": 66.0,
    "A-05.1-01": 94.0,
    "A-05.1-08": 50.0,
    "A-05.1-15": 50.0,
    "A-05.V01": 56.0,
    "A-05.V09": 56.0,
    "A-05.V15": 56.0,
    "A-06.S01": 94.0,
    "A-06.S03": 55.0,
    "A-06.S02": 44.0,
    "A-07.1-01": 94.0,
    "A-07.1-02": 80.0,
    "A-07.1-03": 80.0,
    "A-07.SF03": 42.0,
    "A-07.SF01": 42.0,
    "A-07.ST01": 42.0,
    "A-07.ST07": 42.0,
    "A-08.6-01": 44.0,
    "A-09.3-01": 68.0,
    "A-09.4-01": 68.0,
    "A-09.4-03": 94.0,
    "A-09.1-03": 52.0,
    "A-09.1-10": 52.0,
    "A-09.1-16": 52.0,
    "A-10.2-01": 36.0,
    "A-10.2-02": 36.0,
    "A-10.2-04": 36.0,
    "A-10.2-05": 36.0,
    "A-10.1-01": 54.0,
    "A-10.2-07": 54.0,
    "A-10.1-03": 36.0,
    "A-10.2-18": 36.0,
    "A-10.3-01": 36.0,
    "A-10.3-03": 36.0,
    "A-11.1-08": 66.0,
    "A-11.1-09": 94.0,
    "A-11.1-12": 66.0,
    "A-11.1-14": 58.0,
    "A-11.1-15": 58.0,
    "A-11.1-16": 46.0,
    "A-11.1-19": 46.0,
    "A-12.1-01": 94.0,
    "A-12.1-02": 52.0,
    "A-12.1-10": 52.0,
    "A-12.2-11": 52.0,
    "A-14.1-01": 40.0,
    "A-14.2-01": 40.0,
    "A-14.3-01": 40.0,
    "A-14.5-01": 40.0,
}


def blur_regions(im: Image.Image, boxes: list[tuple[float, float, float, float]], radius: int = 26) -> Image.Image:
    w, h = im.size
    out = im.copy()
    for (x0, y0, x1, y1) in boxes:
        rect = (int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h))
        patch = out.crop(rect).filter(ImageFilter.GaussianBlur(radius=radius))
        out.paste(patch, rect[:2])
    return out


def redact_certificate(asset_id: str, src_path: Path, dst_path: Path) -> tuple[int, int]:
    im = Image.open(src_path).convert("RGB")
    w, h = im.size

    if asset_id in ("A-03.2-01", "A-14.1-01"):
        # GSIC Gold Medal: blur top-right serial + bottom judge/QR band, then crop cleanly
        im = blur_regions(im, [(0.68, 0.0, 1.0, 0.118), (0.0, 0.65, 1.0, 1.0)])
        im = im.crop((int(0.05 * w), int(0.118 * h), int(0.95 * w), int(0.645 * h)))

    elif asset_id in ("A-03.3-01", "A-14.2-01"):
        # GSIC Best Poster: blur top-right serial, co-author names left/right of Yande, and bottom band
        im = blur_regions(
            im,
            [
                (0.68, 0.0, 1.0, 0.118),
                (0.06, 0.285, 0.491, 0.325),
                (0.735, 0.285, 0.94, 0.325),
                (0.0, 0.65, 1.0, 1.0),
            ],
        )
        im = im.crop((int(0.05 * w), int(0.118 * h), int(0.95 * w), int(0.645 * h)))

    elif asset_id == "A-14.3-01":
        # IID 2022 Gold: blur co-authors across lines 1-3, keep Yande's name & award details
        im = blur_regions(
            im,
            [
                (0.16, 0.255, 0.86, 0.289),
                (0.528, 0.289, 0.86, 0.316),
                (0.32, 0.312, 0.68, 0.340),
                (0.0, 0.67, 1.0, 1.0),
            ],
        )
        im = im.crop((int(0.10 * w), int(0.12 * h), int(0.90 * w), int(0.665 * h)))

    elif asset_id == "A-14.5-01":
        # POSSI 2022 English Gold: blur No. Izin and certificate serial ribbon, crop bottom signatories
        im = blur_regions(
            im,
            [
                (0.54, 0.01, 0.99, 0.095),
                (0.41, 0.27, 0.88, 0.338),
                (0.0, 0.73, 1.0, 1.0),
            ],
        )
        im = im.crop((int(0.03 * w), int(0.085 * h), int(0.97 * w), int(0.725 * h)))

    im.thumbnail((1200, 1200), Image.Resampling.LANCZOS)
    im.save(dst_path, "JPEG", quality=85, optimize=True, progressive=True)
    return im.size


def flatten_white(im: Image.Image) -> Image.Image:
    if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
        rgba = im.convert("RGBA")
        bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        bg.paste(rgba, mask=rgba.split()[3])
        return bg.convert("RGB")
    return im.convert("RGB")


def optimize_raster(asset_id: str, src_path: Path, dst_path: Path) -> tuple[tuple[int, int], float]:
    # Swap 20.1MB A-11.1-08 SVG to its sibling PNG render for compression
    actual_src = src_path
    if asset_id == "A-11.1-08" and src_path.suffix.lower() == ".svg":
        actual_src = src_path.with_suffix(".png")

    im = Image.open(actual_src)
    orig_w, orig_h = im.size
    placed_mm = PLACED_LONG_MM.get(asset_id, 60.0)
    # 330 ppi target at placed size (min 800px so crisp even if zoomed, capped at source size)
    target_long = max(800, int(round((placed_mm / 25.4) * 330)))
    # Allow extra headroom for dense A0 poster / GIS maps / text-heavy sheets
    if asset_id in ("A-01.1-01", "A-03.1-02", "A-07.1-01", "A-07.1-02", "A-07.1-03", "A-11.1-09"):
        target_long = max(target_long, 1800)

    scale_limit = min(max(orig_w, orig_h), target_long)
    if max(orig_w, orig_h) > scale_limit:
        im = im.copy()
        im.thumbnail((scale_limit, scale_limit), Image.Resampling.LANCZOS)

    ext = dst_path.suffix.lower()
    if ext == ".jpg":
        im = flatten_white(im)
        q = 82 if asset_id in ("A-01.1-01", "A-03.1-02", "A-07.1-01", "A-07.1-02", "A-07.1-03", "A-11.1-08", "A-11.1-09") else 80
        im.save(dst_path, "JPEG", quality=q, optimize=True, progressive=True)
    else:
        im.save(dst_path, "PNG", optimize=True)

    eff_ppi = (max(im.size) / placed_mm) * 25.4
    return im.size, round(eff_ppi, 1)


def build_static_fonts_and_tokens():
    """
    Instantiate static TrueType weights from variable OFL fonts so Chrome embeds
    true Type0 font subsets (PlusJakartaSans-*, Inter-*) instead of Type3 paths.
    """
    STATIC_FONTS_DIR.mkdir(parents=True, exist_ok=True)
    specs = [
        ("PlusJakartaSans[wght].ttf", {"wght": 600}, "PlusJakartaSans-SemiBold.ttf", "Plus Jakarta Sans", "SemiBold", "PlusJakartaSans-SemiBold"),
        ("PlusJakartaSans[wght].ttf", {"wght": 700}, "PlusJakartaSans-Bold.ttf", "Plus Jakarta Sans", "Bold", "PlusJakartaSans-Bold"),
        ("PlusJakartaSans[wght].ttf", {"wght": 800}, "PlusJakartaSans-ExtraBold.ttf", "Plus Jakarta Sans", "ExtraBold", "PlusJakartaSans-ExtraBold"),
        ("Inter[opsz,wght].ttf", {"opsz": 14, "wght": 400}, "Inter-Regular.ttf", "Inter", "Regular", "Inter-Regular"),
        ("Inter[opsz,wght].ttf", {"opsz": 14, "wght": 500}, "Inter-Medium.ttf", "Inter", "Medium", "Inter-Medium"),
        ("Inter[opsz,wght].ttf", {"opsz": 14, "wght": 600}, "Inter-SemiBold.ttf", "Inter", "SemiBold", "Inter-SemiBold"),
        ("Inter[opsz,wght].ttf", {"opsz": 14, "wght": 700}, "Inter-Bold.ttf", "Inter", "Bold", "Inter-Bold"),
        ("Inter-Italic[opsz,wght].ttf", {"opsz": 14, "wght": 400}, "Inter-Italic.ttf", "Inter", "Italic", "Inter-Italic"),
    ]
    for src_name, axes, out_name, fam, subfam, ps_name in specs:
        tt = TTFont(str(FONTS_SRC_DIR / src_name))
        inst = instantiateVariableFont(tt, axes)
        # Update name table so PDF viewers and pdffonts display clean static PostScript names
        name_tbl = inst["name"]
        for rec in name_tbl.names:
            if rec.nameID in (1, 16):
                rec.string = fam.encode("utf-16-be") if rec.isUnicode() else fam.encode("latin-1", "replace")
            elif rec.nameID in (2, 17):
                rec.string = subfam.encode("utf-16-be") if rec.isUnicode() else subfam.encode("latin-1", "replace")
            elif rec.nameID == 4:
                full = f"{fam} {subfam}"
                rec.string = full.encode("utf-16-be") if rec.isUnicode() else full.encode("latin-1", "replace")
            elif rec.nameID == 6:
                rec.string = ps_name.encode("utf-16-be") if rec.isUnicode() else ps_name.encode("latin-1", "replace")
        inst.save(str(STATIC_FONTS_DIR / out_name))

    tokens = (BOOK_DIR / "styles" / "tokens.css").read_text(encoding="utf-8")
    # Replace the first 4 variable @font-face declarations with static weight rules
    static_faces = """@font-face {
  font-family: 'Plus Jakarta Sans';
  src: url('fonts/PlusJakartaSans-SemiBold.ttf') format('truetype');
  font-weight: 600;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'Plus Jakarta Sans';
  src: url('fonts/PlusJakartaSans-Bold.ttf') format('truetype');
  font-weight: 700;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'Plus Jakarta Sans';
  src: url('fonts/PlusJakartaSans-ExtraBold.ttf') format('truetype');
  font-weight: 800;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'Inter';
  src: url('fonts/Inter-Regular.ttf') format('truetype');
  font-weight: 400;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'Inter';
  src: url('fonts/Inter-Medium.ttf') format('truetype');
  font-weight: 500;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'Inter';
  src: url('fonts/Inter-SemiBold.ttf') format('truetype');
  font-weight: 600;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'Inter';
  src: url('fonts/Inter-Bold.ttf') format('truetype');
  font-weight: 700;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'Inter';
  src: url('fonts/Inter-Italic.ttf') format('truetype');
  font-weight: 400;
  font-style: italic;
  font-display: swap;
}"""
    tokens = re.sub(
        r"@font-face\s*\{\s*font-family:\s*'Plus Jakarta Sans'[\s\S]*?font-family:\s*'Inter'[^}]*Inter-Italic\[opsz,wght\]\.ttf[^}]*\}",
        static_faces,
        tokens,
        count=1,
    )
    (OUT_DIR / "tokens.print.css").write_text(tokens, encoding="utf-8")


def main():
    REDACTED_DIR.mkdir(parents=True, exist_ok=True)
    RASTER_DIR.mkdir(parents=True, exist_ok=True)
    build_static_fonts_and_tokens()

    manifest = json.loads((BOOK_DIR / "assets-manifest.json").read_text(encoding="utf-8"))
    mapping = {}
    redacted_ids = {"A-03.2-01", "A-03.3-01", "A-14.1-01", "A-14.2-01", "A-14.3-01", "A-14.5-01"}

    for page in manifest["pages"]:
        for asset in page["assets"]:
            aid = asset["asset_id"]
            rel = asset["relative_path"]
            if rel in mapping:
                continue
            abs_src = (BOOK_DIR / rel).resolve()
            assert abs_src.exists(), f"Missing source asset: {abs_src}"

            if aid in redacted_ids:
                dst = REDACTED_DIR / f"{aid}__redacted.jpg"
                size = redact_certificate(aid, abs_src, dst)
                placed_mm = PLACED_LONG_MM.get(aid, 40.0)
                ppi = round((max(size) / placed_mm) * 25.4, 1)
                mapping[rel] = {
                    "asset_id": aid,
                    "processed_rel": os.path.relpath(dst, OUT_DIR).replace("\\", "/"),
                    "bytes": dst.stat().st_size,
                    "size": list(size),
                    "effective_ppi": ppi,
                    "redacted": True,
                }
            elif abs_src.suffix.lower() == ".svg" and aid != "A-11.1-08":
                # Keep lightweight vector SVGs directly (pointed relative to processed_assets/)
                rel_from_out = os.path.relpath(abs_src, OUT_DIR).replace("\\", "/")
                mapping[rel] = {
                    "asset_id": aid,
                    "processed_rel": rel_from_out,
                    "bytes": abs_src.stat().st_size,
                    "size": None,
                    "effective_ppi": "vector",
                    "redacted": False,
                }
            else:
                out_ext = ".jpg"
                dst = RASTER_DIR / f"{aid}{out_ext}"
                size, ppi = optimize_raster(aid, abs_src, dst)
                mapping[rel] = {
                    "asset_id": aid,
                    "processed_rel": os.path.relpath(dst, OUT_DIR).replace("\\", "/"),
                    "bytes": dst.stat().st_size,
                    "size": list(size),
                    "effective_ppi": ppi,
                    "redacted": False,
                }

    # Build processed_assets/index.print.html pointing to redacted & optimized assets
    html = (BOOK_DIR / "index.html").read_text(encoding="utf-8")
    html = html.replace('href="styles/tokens.css"', 'href="tokens.print.css"')
    html = html.replace('href="styles/', 'href="../styles/')
    html = html.replace("'styles/bleed.css'", "'../styles/bleed.css'")
    html = html.replace("'styles/spread-source.css'", "'../styles/spread-source.css'")

    for orig_rel, info in mapping.items():
        html = html.replace(f'src="{orig_rel}"', f'src="{info["processed_rel"]}"')

    (OUT_DIR / "index.print.html").write_text(html, encoding="utf-8")
    (OUT_DIR / "asset-map.json").write_text(json.dumps(mapping, indent=2), encoding="utf-8")

    total_kb = sum(v["bytes"] for v in mapping.values() if not v["processed_rel"].startswith("..")) / 1024
    print(f"Processed {len(mapping)} unique assets ({total_kb/1024:.2f} MB raster payload).")
    for v in sorted(mapping.values(), key=lambda x: x["bytes"], reverse=True)[:10]:
        print(f"  {v['asset_id']:10s} {v['bytes']//1024:4d}KB  size={v['size']}  ppi={v['effective_ppi']}  redacted={v['redacted']}")


if __name__ == "__main__":
    main()
