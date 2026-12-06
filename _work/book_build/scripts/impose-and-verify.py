"""
Finalize 04_output/Yande_Portfolio_2026_print.pdf (16pp, 3mm bleed),
impose 04_output/Yande_Portfolio_2026_spreads.pdf (9pp via pypdf Transformation().translate),
export PNG previews into 04_output/previews/, and run HANDOFF.md s8 DoD checks.
"""

import json
import re
from pathlib import Path
import cv2
import fitz
import numpy as np
from pypdf import PdfReader, PdfWriter, Transformation
from pypdf.generic import ArrayObject, DictionaryObject, FloatObject, NameObject

BOOK_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BOOK_DIR.parent.parent
PROC_DIR = BOOK_DIR / "processed_assets"
OUT_DIR = ROOT_DIR / "04_output"
PREV_PAGES_DIR = OUT_DIR / "previews" / "pages"
PREV_SPREADS_DIR = OUT_DIR / "previews" / "spreads"

RAW_PRINT = PROC_DIR / "raw_print_bleed.pdf"
RAW_TRIM = PROC_DIR / "raw_trim_single.pdf"
FINAL_PRINT = OUT_DIR / "Yande_Portfolio_2026_print.pdf"
FINAL_SPREADS = OUT_DIR / "Yande_Portfolio_2026_spreads.pdf"

PT_PER_MM = 72.0 / 25.4


def clone_annots(page, writer: PdfWriter, tx: float = 0.0) -> ArrayObject:
    """Clone link annotations from a source page, optionally shifting X by tx."""
    annots = page.get("/Annots")
    if not annots:
        return ArrayObject()
    out = ArrayObject()
    for ref in annots:
        src = ref.get_object()
        cloned = src.clone(writer)
        if "/P" in cloned:
            del cloned["/P"]
        if tx != 0.0:
            if "/Rect" in cloned:
                r = [float(v) for v in cloned["/Rect"]]
                cloned[NameObject("/Rect")] = ArrayObject([
                    FloatObject(r[0] + tx),
                    FloatObject(r[1]),
                    FloatObject(r[2] + tx),
                    FloatObject(r[3]),
                ])
            if "/QuadPoints" in cloned:
                qp = [float(v) for v in cloned["/QuadPoints"]]
                shifted = [FloatObject(v + tx if i % 2 == 0 else v) for i, v in enumerate(qp)]
                cloned[NameObject("/QuadPoints")] = ArrayObject(shifted)
        out.append(writer._add_object(cloned))
    return out


def build_print_pdf():
    reader = PdfReader(str(RAW_PRINT))
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    writer.page_layout = "/TwoPageRight"
    writer.add_metadata({
        "/Title": "I Wayan Gde Adi Surya Wirawan — Portfolio 2026 (Print Edition, 3mm Bleed)",
        "/Author": "I Wayan Gde Adi Surya Wirawan",
        "/Subject": "16-Page A4 Editorial Book Portfolio (Portfolio Brief v3)",
    })
    with open(FINAL_PRINT, "wb") as f:
        writer.write(f)


def build_spreads_pdf():
    reader = PdfReader(str(RAW_TRIM))
    assert len(reader.pages) == 16, f"Expected 16 trim pages, got {len(reader.pages)}"
    w = float(reader.pages[0].mediabox.width)
    h = float(reader.pages[0].mediabox.height)

    writer = PdfWriter()

    # 1. Cover alone (210 x 297mm)
    writer.add_page(reader.pages[0])

    # 2..8. Seven facing spreads (2,3) .. (14,15) on 420 x 297mm
    for left_idx in range(1, 15, 2):
        right_idx = left_idx + 1
        left_page = reader.pages[left_idx]
        right_page = reader.pages[right_idx]

        spread = writer.add_blank_page(width=2.0 * w, height=h)
        spread.merge_page(left_page)
        spread.merge_transformed_page(right_page, Transformation().translate(tx=w, ty=0.0))

        merged_annots = ArrayObject()
        for a in clone_annots(left_page, writer, tx=0.0):
            merged_annots.append(a)
        for a in clone_annots(right_page, writer, tx=w):
            merged_annots.append(a)
        if len(merged_annots) > 0:
            spread[NameObject("/Annots")] = merged_annots

    # 9. Back cover alone (210 x 297mm)
    writer.add_page(reader.pages[15])

    writer.page_layout = "/SinglePage"
    writer.add_metadata({
        "/Title": "I Wayan Gde Adi Surya Wirawan — Portfolio 2026 (Screen Spreads)",
        "/Author": "I Wayan Gde Adi Surya Wirawan",
        "/Subject": "16-Page A4 Editorial Book Portfolio — Imposed Spreads",
    })
    with open(FINAL_SPREADS, "wb") as f:
        writer.write(f)


def export_previews():
    PREV_PAGES_DIR.mkdir(parents=True, exist_ok=True)
    PREV_SPREADS_DIR.mkdir(parents=True, exist_ok=True)

    doc_p = fitz.open(str(FINAL_PRINT))
    for i, page in enumerate(doc_p, start=1):
        pix = page.get_pixmap(dpi=150, alpha=False)
        pix.save(str(PREV_PAGES_DIR / f"page_{i:02d}.png"))
    doc_p.close()

    doc_s = fitz.open(str(FINAL_SPREADS))
    for i, page in enumerate(doc_s, start=1):
        pix = page.get_pixmap(dpi=150, alpha=False)
        pix.save(str(PREV_SPREADS_DIR / f"spread_{i:02d}.png"))
    doc_s.close()


def decode_qrs_from_page(page: fitz.Page) -> list[str]:
    pix = page.get_pixmap(dpi=350, alpha=False)
    arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3)
    bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
    det = cv2.QRCodeDetector()
    found = set()
    # Scan full page and bottom 45% + 3 horizontal bands (where QR-01..03 sit)
    h, w = bgr.shape[:2]
    crops = [
        bgr,
        bgr[int(h * 0.45):h, :],
        bgr[int(h * 0.55):h, 0:int(w * 0.45)],
        bgr[int(h * 0.55):h, int(w * 0.25):int(w * 0.75)],
        bgr[int(h * 0.55):h, int(w * 0.55):w],
    ]
    for crop in crops:
        ok, decoded, _, _ = det.detectAndDecodeMulti(crop)
        if ok:
            for d in decoded:
                if d:
                    found.add(d.strip())
        val, _, _ = det.detectAndDecode(crop)
        if val:
            found.add(val.strip())
    return sorted(found)


def verify_dod() -> dict:
    errors = []
    report = {}

    for label, pdf_path, expected_pages in [
        ("print", FINAL_PRINT, 16),
        ("spreads", FINAL_SPREADS, 9),
    ]:
        size_bytes = pdf_path.stat().st_size
        size_mb = round(size_bytes / 1048576.0, 2)
        if size_bytes >= 25 * 1048576:
            errors.append(f"{label} PDF exceeds 25 MB: {size_mb} MB")

        doc = fitz.open(str(pdf_path))
        if len(doc) != expected_pages:
            errors.append(f"{label} PDF page count {len(doc)} != {expected_pages}")

        dims_mm = []
        fonts = set()
        uris = set()
        all_text = []

        for idx, page in enumerate(doc, start=1):
            w_mm = round(page.rect.width / PT_PER_MM, 1)
            h_mm = round(page.rect.height / PT_PER_MM, 1)
            dims_mm.append((idx, w_mm, h_mm))
            for f in page.get_fonts(full=True):
                fname = re.sub(r"^[A-Z]{6}\+", "", f[3])
                fonts.add(fname)
            for lnk in page.get_links():
                if lnk.get("uri"):
                    uris.add(lnk["uri"])
            all_text.append(page.get_text("text"))

        bad_fonts = sorted(
            f for f in fonts
            if not (f.startswith("PlusJakartaSans") or f.startswith("Inter") or f.startswith("IBMPlexMono"))
        )
        if bad_fonts:
            errors.append(f"{label} PDF has unexpected embedded fonts: {bad_fonts}")

        joined_text = "\n".join(all_text)
        forbidden_patterns = [
            r"venture",
            r"pkm-re",
            r"kerlina",
            r"ipitex",
            r"season 2",
            r"sintaks v design",
            r"\baccepted\b",
            r"\bpublished\b",
            r"\bpresented\b",
            r"\bgpa\b",
            r"825a87284",
            r"black-box",
            r"p2mw",
            r"gema belajar",
            r"ministry of education",
            r"retry-katalog-cctv",
            r"open to internships",
            r"sintaks i\b",
            r"kamera kak diva",
            r"hp angga",
        ]
        hits = []
        for pat in forbidden_patterns:
            if re.search(pat, joined_text, re.I):
                hits.append(pat)
        if hits:
            errors.append(f"{label} PDF forbidden text hits: {hits}")

        required_uris = [
            "mailto:yande.adi20@gmail.com",
            "https://www.linkedin.com/in/i-wayan-gde-adi-surya-wirawan",
            "https://github.com/Yada912",
            "https://github.com/Yada912/GSIC-eye-project",
            "https://github.com/Yada912/memoirs-of-technoir",
            "https://github.com/Yada912/technoir",
            "https://github.com/Yada912/MidLogi",
            "https://github.com/Yada912/kirimin-mobile",
            "https://github.com/Yada912/flow-visualizer-RPL-2025",
            "https://github.com/Yada912/Trash-Central-Agent",
            "https://github.com/Yada912/gallery_events",
        ]
        missing_uris = [u for u in required_uris if u not in uris]
        if missing_uris:
            errors.append(f"{label} PDF missing clickable URIs: {missing_uris}")
        for bad_u in uris:
            if "825a87284" in bad_u or "retry-katalog-cctv" in bad_u:
                errors.append(f"{label} PDF contains forbidden URI: {bad_u}")

        report[label] = {
            "path": str(pdf_path),
            "size_mb": size_mb,
            "pages": len(doc),
            "sample_dims_mm": sorted(set((w, h) for _, w, h in dims_mm)),
            "fonts": sorted(fonts),
            "uri_count": len(uris),
            "uris": sorted(uris),
            "forbidden_hits": hits,
        }
        doc.close()

    # Check QR scan + spine safe zone + folio suppression on Print PDF
    doc_p = fitz.open(str(FINAL_PRINT))
    qr_p2 = decode_qrs_from_page(doc_p[1])
    qr_p16 = decode_qrs_from_page(doc_p[15])
    expected_qrs = {
        "https://www.linkedin.com/in/i-wayan-gde-adi-surya-wirawan",
        "https://github.com/Yada912",
        "mailto:yande.adi20@gmail.com",
    }
    if not expected_qrs.issubset(set(qr_p2)):
        errors.append(f"p.2 QR scan missing targets: got {qr_p2}")
    if not expected_qrs.issubset(set(qr_p16)):
        errors.append(f"p.16 QR scan missing targets: got {qr_p16}")

    spine_violations = []
    for pno, page in enumerate(doc_p, start=1):
        # 216mm sheet with 3mm bleed -> trim left=3mm, trim right=213mm
        is_recto = (pno % 2 == 1)
        for b in page.get_text("blocks"):
            x0_mm = b[0] / PT_PER_MM
            x1_mm = b[2] / PT_PER_MM
            txt = (b[4] or "").strip()
            if not txt:
                continue
            if is_recto and x0_mm < 13.0:  # 3mm bleed + 10mm spine safe
                spine_violations.append((pno, "recto", round(x0_mm, 1), txt[:40]))
            if (not is_recto) and x1_mm > 203.0:  # 213mm trim - 10mm spine safe
                spine_violations.append((pno, "verso", round(x1_mm, 1), txt[:40]))

    if spine_violations:
        errors.append(f"Spine 10mm safe-zone text violations: {spine_violations}")

    # Folio checks: none on p.1 and p.16; present on pp.2..15
    if "/ 16" in doc_p[0].get_text("text"):
        errors.append("Cover p.1 must not contain folio")
    if "/ 16" in doc_p[15].get_text("text"):
        errors.append("Back cover p.16 must not contain folio")
    for pno in range(2, 16):
        if f"{pno:02d} / 16" not in doc_p[pno - 1].get_text("text"):
            errors.append(f"Missing folio '{pno:02d} / 16' on p.{pno}")

    doc_p.close()

    report["qr_p2"] = qr_p2
    report["qr_p16"] = qr_p16
    report["spine_violations"] = spine_violations
    report["errors"] = errors

    (PROC_DIR / "dod_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    if errors:
        raise SystemExit(1)
    return report


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    build_print_pdf()
    build_spreads_pdf()
    export_previews()
    verify_dod()


if __name__ == "__main__":
    main()
