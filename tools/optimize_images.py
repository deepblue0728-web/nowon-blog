#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""표지·카드 이미지를 웹에 맞게 가볍게 만듭니다.

원본 하나를 넣으면 같은 자리에 세 가지를 남깁니다.

    <이름>.jpg        폭 1280(원본이 더 작으면 그 크기) · 품질 74 · progressive
    <이름>.webp       같은 크기 · 품질 68          (build.py 가 먼저 보냄)
    <이름>-720.jpg    폭 720                       (모바일·카드)
    <이름>-720.webp

    python3 tools/optimize_images.py assets/img/cover-04.jpg
    python3 tools/optimize_images.py assets/img/05-card-1.jpg --width 1200

원본이 1344보다 작으면 늘리지 않습니다. 이미 가벼운 파일은 그대로 둘 수 있게
`--min-kb`(기본 0)보다 작으면 건너뜁니다.
"""
from __future__ import annotations

import argparse
import os
import sys

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    print("Pillow가 필요합니다: pip install pillow", file=sys.stderr)
    raise SystemExit(2)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def kb(path):
    return os.path.getsize(path) / 1024


def save_variant(img, path, quality):
    if path.endswith(".webp"):
        img.save(path, "WEBP", quality=quality, method=6)
    else:
        img.save(path, "JPEG", quality=quality, optimize=True, progressive=True, subsampling="4:2:0")


def optimize(src, width=1280, quality=74, webp_quality=68, min_kb=0):
    if not os.path.isabs(src):
        src = os.path.join(ROOT, src)
    before = os.path.getsize(src) / 1024
    if before < min_kb:
        print(f"건너뜀 {os.path.basename(src)} — 이미 {before:.0f}KB")
        return None
    base = src[:-4] if src.lower().endswith((".jpg", ".jpeg")) else src
    with Image.open(src) as im:
        im = im.convert("RGB")
        w, h = im.size
        target_w = min(width, w)
        if target_w != w:
            target_h = round(h * target_w / w)
            big = im.resize((target_w, target_h), Image.LANCZOS)
        else:
            big = im
        small_w = min(720, target_w)
        small = big.resize((small_w, round(big.size[1] * small_w / target_w)), Image.LANCZOS)
        out = []
        for img, path, q in ((big, base + ".jpg", quality), (big, base + ".webp", webp_quality),
                             (small, base + "-720.jpg", quality), (small, base + "-720.webp", webp_quality)):
            save_variant(img, path, q)
            out.append(path)
    after = kb(base + ".jpg")
    webp_kb = kb(base + ".webp")
    print(f"{os.path.basename(src)}: {before:.0f}KB → jpg {after:.0f}KB · webp {webp_kb:.0f}KB "
          f"({big.size[0]}×{big.size[1]}) · 720 변형 포함 4개 파일")
    return {"before": before, "jpg": after, "webp": webp_kb, "size": big.size, "files": out}


def main(argv=None):
    ap = argparse.ArgumentParser(description="표지·카드 이미지 경량화(JPEG + WebP + 720 변형)")
    ap.add_argument("files", nargs="+", help="원본 이미지 경로(jpg)")
    ap.add_argument("--width", type=int, default=1280, help="가장 큰 변형의 폭(기본 1280)")
    ap.add_argument("--quality", type=int, default=74, help="JPEG 품질(기본 74)")
    ap.add_argument("--webp-quality", type=int, default=68, help="WebP 품질(기본 68)")
    ap.add_argument("--min-kb", type=float, default=0, help="이 크기보다 작으면 건너뜀")
    args = ap.parse_args(argv)
    for f in args.files:
        optimize(f, args.width, args.quality, args.webp_quality, args.min_kb)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
