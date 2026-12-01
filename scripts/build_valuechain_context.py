#!/usr/bin/env python3
"""Build the 2022 Ohio shipment and manufacturing context from held Census ZIPs."""
import argparse
import csv
from decimal import Decimal
import hashlib
import io
import math
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

OUTPUT = Path(__file__).resolve().parents[1] / "docs/denominators"
CFS = "census-cfs/2026-11-23-census-pums/cfs_2022_pums.zip"
BASIC = "econ-census/2026-11-23-sector31/EC2231BASIC.zip"
CFS_TABLE = "cfs_ohio_shipments_2022.csv"
CENSUS_TABLE = "economic_census_ohio_manufacturing_2022.csv"
CODES = ("325211", "3261", "3262")


def verify_archive(path, expected):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"Checksum mismatch for {path}")


def census_cell(row, field):
    flag = row[field + "_F"].strip()
    if flag in {"D", "S"}:
        return "", flag, "suppressed"
    return str(int(row[field])), flag, "published"


def economic_census(archive):
    with ZipFile(archive) as source:
        data = source.read("EC2231BASIC.dat").decode("utf-8-sig")
    industry = {}
    for row in csv.DictReader(io.StringIO(data), delimiter="|"):
        if (row["#GEOTYPE"], row["ST"], row["GEO_ID"], row["YEAR"]) != (
            "02", "39", "0400000US39", "2022"
        ):
            continue
        code = row["NAICS2022"]
        if code in CODES:
            if code in industry:
                raise ValueError(f"Duplicate Ohio Economic Census row for NAICS {code}")
            industry[code] = row
    if set(industry) != set(CODES):
        raise ValueError("Missing Ohio Economic Census industries")

    rows = []
    for code in CODES:
        row = industry[code]
        for field, unit in (
            ("ESTAB", "employer establishments"),
            ("RCPTOT", "thousand current USD sales, shipments or revenue"),
            ("VALADD", "thousand current USD manufacturing value added"),
        ):
            citation = (
                f"{BASIC}!EC2231BASIC.dat; #GEOTYPE=02 ST=39 GEO_ID=0400000US39 "
                f"YEAR=2022 NAICS2022={code}; {field}"
            )
            rows.append(("Ohio", 2022, code, row["NAICS2022_TTL"], field, unit,
                         *census_cell(row, field), citation))
    return rows


def cfs(archive):
    member = "cfs_2022_pums.csv"
    expected = 37_576_546  # 2022 CFS PUMS Data Users Guide
    with TemporaryDirectory(prefix="atlas-cfs-") as work, ZipFile(archive) as source:
        path = Path(work) / member
        with source.open(member) as stream, path.open("wb") as out:
            shutil.copyfileobj(stream, out)
        quoted_path = path.as_posix().replace("'", "''")
        table = f"read_csv('{quoted_path}', header=true, delim=',', all_varchar=true)"
        domain = "SCTG='24' AND ORIG_STATE='39'"
        sql = f"""
        SET threads=4;
        SELECT count(*), count(SHIPMT_ID), min(SHIPMT_ID::INTEGER), max(SHIPMT_ID::INTEGER),
               bit_count(bitstring_agg(SHIPMT_ID::INTEGER, 1, {expected}))
        FROM {table};
        SELECT DEST_STATE, EXPORT_YN, count(*),
               sum(WGT_FACTOR::DECIMAL(8,1) * SHIPMT_VALUE::BIGINT),
               sum(WGT_FACTOR::DECIMAL(8,1) * SHIPMT_WGHT::BIGINT),
               count(*) FILTER (WHERE WGT_FACTOR IS NULL OR SHIPMT_VALUE IS NULL
                                 OR SHIPMT_WGHT IS NULL OR WGT_FACTOR::DECIMAL(8,1) <= 0
                                 OR SHIPMT_VALUE::BIGINT < 0 OR SHIPMT_WGHT::BIGINT < 0)
        FROM {table}
        WHERE {domain}
        GROUP BY DEST_STATE, EXPORT_YN;
        """
        results = subprocess.check_output(
            ["duckdb", "-init", "/dev/null", "-batch", "-csv", "-noheader", "-bail"],
            input=sql, text=True,
        )

    lines = csv.reader(io.StringIO(results))
    if list(map(int, next(lines))) != [expected, expected, 1, expected, expected]:
        raise ValueError("CFS shipment ID count or uniqueness check failed")
    groups = {}
    for dest, export, n, dollars, pounds, invalid in lines:
        if invalid != "0" or export not in {"N", "Y"} or (dest, export) in groups:
            raise ValueError("Invalid Ohio-origin SCTG 24 shipment group")
        groups[dest, export] = int(n), Decimal(dollars), Decimal(pounds)

    rows = []

    def add_estimates(label, group, filters, dest="", rank=""):
        n, dollars, pounds = group
        if n <= 0 or dollars <= 0 or pounds <= 0:
            raise ValueError(f"No positive CFS estimate for {label}")
        log_n = math.log(n)
        citation = f"{CFS}!{member}; {filters}; guide eq. 1, 2, 5"
        for metric, unit, value, a, b in (
            ("value", "current USD", dollars, 3.905, .011),
            ("weight", "U.S. short tons", pounds / 2000, 3.837, .048),
        ):
            cv = math.exp(a + b * log_n - .010 * log_n**2)
            rows.append(("Ohio", 2022, label, dest, rank, metric, unit, value, n,
                         f"{cv:.6f}", "estimated", citation))

    add_estimates("Ohio origin including exports", tuple(map(sum, zip(*groups.values()))), domain)
    add_estimates("Ohio origin and Ohio domestic destination", groups["39", "N"],
                  f"{domain} AND DEST_STATE='39' AND EXPORT_YN='N'", "39")
    ranked = sorted(((dest, group) for (dest, export), group in groups.items()
                     if dest not in {"", "00", "39"} and export == "N"),
                    key=lambda item: (-item[1][1], item[0]))
    if len(ranked) < 5:
        raise ValueError("Fewer than five eligible CFS destination states")
    for rank, (dest, group) in enumerate(ranked[:5], 1):
        add_estimates("Top other domestic destination by value", group,
                      f"{domain} AND DEST_STATE='{dest}' AND EXPORT_YN='N'", dest, rank)
    print(f"CFS replay verified {expected:,} unique 2022 public-use shipment IDs")
    return rows


def write_table(path, header, rows):
    with path.open("w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(header.split())
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, required=True, help="Atlas store raw directory")
    parser.add_argument("--out-dir", type=Path, default=OUTPUT)
    args = parser.parse_args()
    cfs_zip, census_zip = args.raw_dir / CFS, args.raw_dir / BASIC
    verify_archive(cfs_zip, "5da8715bab067f50005725808cf24648e8392c0dbc4caa6c0c02e80762c69d21")
    verify_archive(census_zip, "eb1fd1a27a54550cffdaa1c19a97f2807547a47d15ed8c63ee14e97f04dbca0b")
    census_rows = economic_census(census_zip)
    cfs_rows = cfs(cfs_zip)
    write_table(args.out_dir / CFS_TABLE, "geography year domain destination_fips rank_by_value metric "
                "unit value pums_sample_shipments estimate_cv_pct status citation", cfs_rows)
    write_table(args.out_dir / CENSUS_TABLE, "geography year naics industry field unit value flag status citation",
                census_rows)


if __name__ == "__main__":
    main()
