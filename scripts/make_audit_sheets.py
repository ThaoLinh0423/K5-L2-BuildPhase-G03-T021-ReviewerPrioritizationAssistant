"""Make numbered contact sheets of real audit images and original BDD labels."""

import csv
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/images/audit_sheets"
IMAGES = ROOT / "data/images/audit"


def main():
    with (ROOT / "results/audit/audit_reviewer_tv5_template.csv").open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    labels = json.loads((ROOT / "data/annotations/gt_annotations_50k.json").read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    font = ImageFont.truetype("arial.ttf", 20)
    for start in range(0, len(rows), 4):
        sheet = Image.new("RGB", (2560, 1500), "#111111")
        draw = ImageDraw.Draw(sheet)
        for j, row in enumerate(rows[start:start + 4]):
            x0, y0 = (j % 2) * 1280, (j // 2) * 750
            image = Image.open(IMAGES / row["image_path"]).convert("RGB")
            if image.size != (1280, 720):
                image = image.resize((1280, 720))
            sheet.paste(image, (x0, y0 + 30))
            draw.text((x0 + 6, y0 + 3), f'{row["blind_order"]}: {row["image_id"]}', fill="white", font=font)
            for box in labels[row["image_id"]]["boxes"]:
                a, b, c, d = box["bbox"]
                xy = (x0 + round(a * 1280), y0 + 30 + round(b * 720),
                      x0 + round(c * 1280), y0 + 30 + round(d * 720))
                draw.rectangle(xy, outline="#00ff66", width=2)
                draw.text((xy[0], max(y0 + 30, xy[1] - 18)), box["category_name"],
                          fill="#00ff66", font=font)
        sheet.save(OUT / f"sheet_{start // 4 + 1:03d}.jpg", quality=90)
    print(f"Made {(len(rows) + 3) // 4} sheets in {OUT}")


if __name__ == "__main__":
    main()
