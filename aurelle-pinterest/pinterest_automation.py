import argparse
import base64
import csv
import json
import os
import re
import sys
from pathlib import Path
from textwrap import wrap

import requests
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "output"
WIDTH, HEIGHT = 1000, 1500
DISCLOSURE = "As an Amazon Associate I earn from qualifying purchases."


def font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def safe_name(value):
    value = re.sub(r"[^a-zA-Z0-9_-]+", "-", value.strip().lower())
    return value.strip("-")[:70] or "aurelle-pin"


def download_image(url):
    if not url.lower().startswith("https://"):
        raise ValueError("image_url must be an HTTPS direct image URL")
    response = requests.get(url, timeout=30, headers={"User-Agent": "AurelleStylePinBot/1.0"})
    response.raise_for_status()
    from io import BytesIO
    image = Image.open(BytesIO(response.content)).convert("RGB")
    return image


def create_design(row, destination):
    product = row["product_name"].strip()
    brand = row.get("brand", "").strip()
    benefit = row.get("benefit", "").strip()
    photo = download_image(row["image_url"].strip())

    canvas = Image.new("RGB", (WIDTH, HEIGHT), "#F4EEE8")
    draw = ImageDraw.Draw(canvas)

    # Minimal editorial Aurelle Style layout
    draw.rounded_rectangle((52, 48, 948, 1452), radius=32, fill="#F8F4EF", outline="#D8C9BF", width=3)
    draw.text((90, 88), "AURELLE STYLE", font=font(34, True), fill="#292522")
    draw.text((90, 137), "THE EDIT", font=font(18), fill="#8B7169")

    photo_box = (90, 205, 910, 1055)
    fitted = ImageOps.fit(photo, (photo_box[2] - photo_box[0], photo_box[3] - photo_box[1]), method=Image.Resampling.LANCZOS)
    canvas.paste(fitted, (photo_box[0], photo_box[1]))

    draw.text((90, 1110), brand.upper()[:48], font=font(23, True), fill="#9B716A")
    title_font = font(49, True)
    lines = wrap(product, width=27)[:2]
    y = 1155
    for line in lines:
        draw.text((90, y), line, font=title_font, fill="#292522")
        y += 62

    if benefit:
        draw.text((90, min(y + 5, 1340)), benefit[:90], font=font(23), fill="#665A54")
    draw.text((90, 1390), "DISCOVER YOUR NEXT FAVORITE", font=font(17, True), fill="#9B716A")

    canvas.save(destination, format="PNG", optimize=True)


def build_metadata(row):
    product = row["product_name"].strip()
    brand = row.get("brand", "").strip()
    benefit = row.get("benefit", "").strip()
    keywords = [x.strip() for x in row.get("keywords", "").split(";") if x.strip()]
    title = f"{brand + ' ' if brand else ''}{product} | Aurelle Style"
    description_parts = [f"Discover {product}{' by ' + brand if brand else ''}."]
    if benefit:
        description_parts.append(benefit.rstrip(".") + ".")
    if keywords:
        description_parts.append("Explore: " + ", ".join(keywords[:8]) + ".")
    description_parts.append("Check the product details and current availability at the destination link.")
    description_parts.append(DISCLOSURE)
    description = " ".join(description_parts)
    return title[:100], description[:800]


def publish_pin(row, image_path, board_id, access_token):
    title, description = build_metadata(row)
    affiliate_url = row["affiliate_url"].strip()
    if not affiliate_url.startswith("https://"):
        raise ValueError("affiliate_url must be an HTTPS URL")
    image_data = base64.b64encode(image_path.read_bytes()).decode("ascii")
    payload = {
        "board_id": board_id,
        "title": title,
        "description": description,
        "link": affiliate_url,
        "media_source": {
            "source_type": "image_base64",
            "content_type": "image/png",
            "data": image_data,
        },
    }
    response = requests.post(
        "https://api.pinterest.com/v5/pins",
        headers={"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"},
        json=payload,
        timeout=60,
    )
    if not response.ok:
        raise RuntimeError(f"Pinterest API returned {response.status_code}: {response.text[:1200]}")
    return response.json()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--publish", action="store_true", help="Publish Pins using Pinterest API")
    args = parser.parse_args()

    csv_path = ROOT / "products.csv"
    OUTPUT.mkdir(exist_ok=True)
    rows = list(csv.DictReader(csv_path.open("r", encoding="utf-8-sig", newline="")))
    if not rows:
        print("No products found. Add product rows to aurelle-pinterest/products.csv.")
        return 0

    token = os.getenv("PINTEREST_ACCESS_TOKEN", "").strip()
    default_board = os.getenv("PINTEREST_BOARD_ID", "").strip()
    if args.publish and not token:
        raise RuntimeError("PINTEREST_ACCESS_TOKEN secret is missing")

    report = []
    for index, row in enumerate(rows, start=1):
        required = ["product_name", "image_url", "affiliate_url"]
        missing = [key for key in required if not row.get(key, "").strip()]
        if missing:
            raise ValueError(f"CSV row {index}: missing {', '.join(missing)}")

        filename = f"{index:03d}-{safe_name(row['product_name'])}.png"
        image_path = OUTPUT / filename
        create_design(row, image_path)
        item = {"product_name": row["product_name"], "image": filename, "status": "dry_run"}
        board_id = row.get("board_id", "").strip() or default_board
        if args.publish:
            if not board_id:
                raise RuntimeError(f"CSV row {index}: board_id missing (add column value or PINTEREST_BOARD_ID secret)")
            result = publish_pin(row, image_path, board_id, token)
            item.update({"status": "published", "pin_id": result.get("id"), "pin_url": result.get("url")})
            print(f"Published: {row['product_name']} (Pin ID: {result.get('id')})")
        else:
            print(f"Dry run created: {image_path}")
        report.append(item)

    (OUTPUT / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
