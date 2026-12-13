"""Fetch only the BDD100K images in the fixed TV5 audit sample.

The Hugging Face mirror stores individual original JPGs. Keep raw images out of Git.
"""

import csv
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import quote

import requests

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "results/audit/audit_sample_250.csv"
OUT = ROOT / "data/images/audit"
REPO = "dronefreak/BDD100K"
BASE = f"https://huggingface.co/api/datasets/{REPO}/tree/main/"


def list_shard(split: str, shard: int):
    path = f"data/images_100k/100k/{split}/shard_{shard:03d}"
    url = BASE + quote(path, safe="") + "?limit=1000"
    session = requests.Session()
    found = {}
    while url:
        response = session.get(url, timeout=45)
        response.raise_for_status()
        for entry in response.json():
            found[Path(entry["path"]).name] = entry["path"]
        url = response.links.get("next", {}).get("url")
    return found


def download(item):
    filename, remote = item
    target = OUT / filename
    if target.exists() and target.stat().st_size > 1000:
        return filename, target.stat().st_size
    url = f"https://huggingface.co/datasets/{REPO}/resolve/main/{remote}"
    response = requests.get(url, timeout=90)
    response.raise_for_status()
    if not response.content.startswith(b"\xff\xd8"):
        raise ValueError(f"Not a JPEG: {filename}")
    target.write_bytes(response.content)
    return filename, len(response.content)


def main():
    with SAMPLE.open(newline="", encoding="utf-8") as handle:
        wanted = {row["image_path"] for row in csv.DictReader(handle)}
    index = {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        jobs = [pool.submit(list_shard, split, shard)
                for split, count in (("train", 9), ("val", 2))
                for shard in range(count)]
        for job in as_completed(jobs):
            index.update({name: path for name, path in job.result().items() if name in wanted})
    missing = sorted(wanted - index.keys())
    if missing:
        raise RuntimeError(f"Missing {len(missing)} source images: {missing[:10]}")
    OUT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=8) as pool:
        jobs = [pool.submit(download, item) for item in index.items()]
        for i, job in enumerate(as_completed(jobs), 1):
            job.result()
            if i % 25 == 0:
                print(f"Downloaded {i}/{len(index)}", flush=True)
    manifest = {"source": f"https://huggingface.co/datasets/{REPO}",
                "sample": str(SAMPLE.relative_to(ROOT)), "downloaded": len(index),
                "images": sorted(index)}
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Ready: {len(index)} images at {OUT}")


if __name__ == "__main__":
    main()
