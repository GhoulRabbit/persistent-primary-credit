"""Optional source build. Uses openpyxl for the Federal Reserve workbooks."""

import csv
import hashlib
import re
import sys
import zipfile
from decimal import Decimal
from pathlib import Path
from urllib.request import Request, urlopen

import openpyxl

ROOT = Path(__file__).resolve().parent
BASE = "https://www.federalreserve.gov/"
H = "datadownload/Output.aspx?rel=H41&filetype=zip"


def usd(x):
    z = Decimal(str(x)) * 100
    assert z == round(z)
    return int(z)


def pull(cache, path, name):
    f = cache / name
    if not f.exists():
        with urlopen(
            Request(
                BASE + path,
                headers={
                    "User-Agent": "Mozilla/5.0 (compatible; public economics research)"
                },
            ),
            timeout=90,
        ) as u:
            b = u.read()
        assert b[:2] == b"PK"
        f.write_bytes(b)
    return f


def write(directory, name, rows):
    with (directory / name).open("w", encoding="ascii", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(rows)


def build(cache, out):
    cache.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    ledger = [
        [
            "row",
            "unit",
            "start",
            "scheduled",
            "paid",
            "credit",
            "pooled",
            "principal_cents",
            "balance_cents",
        ]
    ]
    manifest = [["file", "url", "sha256", "observations"]]
    districts = [["row", "lending_district"]]
    keys = {}
    for year in range(2019, 2025):
        for q in range(1, 5 if year < 2024 else 4):
            name = f"dw_data_{year}_q{q}.xlsx"
            rel = "regreform/files/" + name
            path = pull(cache, rel, name)
            wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
            count = 0
            for j, x in enumerate(wb.worksheets[0].values, 1):
                if j == 4:
                    assert (
                        "loan date" == x[0].strip().lower()
                        and "outstanding" in x[13].lower()
                    )
                if j < 5 or not hasattr(x[0], "date"):
                    assert not isinstance(x[11], (int, float))
                    continue
                d, e, t, r, _, _, _, _, aba, kind, _, p, u, s = x[:14]
                assert (
                    d.year == year
                    and (d.month - 1) // 3 + 1 == q
                    and (e - d).days == t
                    and r > d
                )
                assert (
                    len(aba) == 9 and aba.isdigit() and usd(p) + usd(u or 0) == usd(s)
                )
                code = {
                    "Primary Credit": "P",
                    "Seasonal Credit": "S",
                    "Secondary Credit": "D",
                }[kind.rstrip("*")]
                key = keys.setdefault(aba, 1 + len(keys))
                district = int(re.search(r"\((\d+)\)", x[4]).group(1))
                assert 1 <= district <= 12
                districts.append((f"{year}Q{q}-{j}", district))
                ledger.append(
                    (
                        f"{year}Q{q}-{j}",
                        key,
                        d.date(),
                        e.date(),
                        r.date(),
                        code,
                        int(kind.endswith("*")),
                        usd(p),
                        usd(s),
                    )
                )
                count += 1
            wb.close()
            manifest.append(
                (name, BASE + rel, hashlib.sha256(path.read_bytes()).hexdigest(), count)
            )
    write(out, "advances.csv", ledger)
    write(out, "districts.csv", districts)
    p = pull(cache, H, "h41.zip")
    with zipfile.ZipFile(p) as f:
        xml = f.read("H41_data.xml").decode("utf8")
    records = {}
    for k in ["RESPPALDP_N.WW", "RESPPALDP_XAW_N.WW"]:
        a = xml.index('SERIES_NAME="' + k + '"')
        b = xml.index("</kf:Series>", a)
        assert 'UNIT_MULT="1000000"' in xml[a : a + 260]
        records[k] = {
            d: int(v)
            for v, d in re.findall(
                r'OBS_VALUE="([0-9]+)" TIME_PERIOD="([0-9-]+)"', xml[a:b]
            )
            if "2020-03-25" <= d <= "2024-09-25"
        }
    x, y = records.values()
    assert x.keys() == y.keys() and len(x) == 236
    write(
        out,
        "h41.csv",
        [["wednesday", "level_millions", "weekly_mean_millions"]]
        + [(d, x[d], y[d]) for d in sorted(x)],
    )
    manifest.append(
        ("h41.zip", BASE + H, hashlib.sha256(p.read_bytes()).hexdigest(), len(x))
    )
    write(out, "vintage.csv", manifest)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions.")
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python extract.py CACHE NEW_DIRECTORY")
    dest = Path(sys.argv[2])
    if dest.exists() and (not dest.is_dir() or any(dest.iterdir())):
        raise SystemExit("Choose a fresh destination.")
    build(Path(sys.argv[1]), dest)
