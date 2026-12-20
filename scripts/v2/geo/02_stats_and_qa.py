#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
02_stats_and_qa.py  (Python 3.12, numpy + Pillow only; no GDAL/arcpy)

Reads the final rasters delivered next to this script's parent folder, verifies
the 30 m grid against data/work/rasters/units.tif, writes:
  lith_classes.csv, lith_group_classes.csv, unit_lith.csv, unit_fault.csv,
  stats_summary.json, fault_meta.json, geo_data_manifest.json

Run from anywhere:
  python .../_work/v2/geo/scripts/02_stats_and_qa.py
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import struct
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
from PIL import Image

GEO = Path(__file__).resolve().parents[1]
ROOT = GEO.parents[2]
UNITS_TIF = ROOT / "data" / "work" / "rasters" / "units.tif"
UNITS_TFW = ROOT / "data" / "work" / "rasters" / "units.tfw"
UNITS_CSV = ROOT / "data" / "out" / "units.csv"
META_JSON = ROOT / "data" / "out" / "npy" / "meta.json"
SRC_DIR = Path(r"C:\giswork\v2geo\extract\geo3al_v040\china-geospatial-data-UTF8")
SAMPLE_W, SAMPLE_S, SAMPLE_E, SAMPLE_N = 113.2333333, 22.1833333, 113.3166667, 22.2666667
GEN_DATE = "2026-12-20"

# ---------------------------------------------------------------- source tables
RAW_DEFS = [
    dict(code=1, raw_key="i|JK", TYPE="i", GLG="JK", GEN_GLG="KJ",
         lithology_zh="侵入岩（未分岩性）",
         lithology_en="Intrusive igneous rock (undivided)", group_code=1, color="#c9a27e"),
    dict(code=2, raw_key="(blank)|Q", TYPE="", GLG="Q", GEN_GLG="Q",
         lithology_zh="第四系（未分）",
         lithology_en="Quaternary (undivided)", group_code=2, color="#f2e394"),
    dict(code=3, raw_key="(blank)|H2O", TYPE="", GLG="H2O", GEN_GLG="H2O",
         lithology_zh="地表水体", lithology_en="Surface water", group_code=3, color="#8ecae6"),
]
GROUP_DEFS = [
    dict(code=1, source_codes="1",
         name_zh="侵入岩（未分岩性，工程性质未定）",
         short_zh="侵入岩（未分岩性）",
         name_en="Intrusive igneous rock, undivided (engineering properties unknown)",
         color="#c9a27e",
         note_zh="TYPE=i（USGS 元数据：酸/中/基性侵入岩已合并，未给矿物成分、风化程度或强度）；不能据此直接定为花岗岩或坚硬岩组。"),
    dict(code=2, source_codes="2",
         name_zh="第四系松散堆积物（未分）",
         short_zh="第四系松散堆积物（未分）",
         name_en="Quaternary unconsolidated deposits, undivided",
         color="#f2e394",
         note_zh="TYPE 空、GLG=Q；原图只给第四系未分，未给成因/粒度/强度。本样区 0 个像元。"),
    dict(code=3, source_codes="3",
         name_zh="地表水体（非岩性）",
         short_zh="地表水体（非岩性）",
         name_en="Surface water (not a lithology)",
         color="#8ecae6",
         note_zh="TYPE 空、GLG=H2O；不是工程地质岩组。24 个含 H2O 的坡体单元中 21 个全为水体，但这些单元的 elev_max 达 61.39–185.22 m、林地常见，疑为 1:5M 图的海岸/水体界线粗化位移。"),
]
RAW_BY_CODE = {d["code"]: d for d in RAW_DEFS}
GROUP_BY_CODE = {d["code"]: d for d in GROUP_DEFS}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def tfw(path: Path):
    return [float(x) for x in path.read_text(encoding="utf-8").split()]


def read_dbf(path: Path):
    """Minimal dBase reader (enough for fault_lines.dbf, UTF-8 code page)."""
    b = path.read_bytes()
    n = struct.unpack("<I", b[4:8])[0]
    hl = struct.unpack("<H", b[8:10])[0]
    rl = struct.unpack("<H", b[10:12])[0]
    fields = []
    i = 32
    while i < hl and b[i] != 0x0D:
        fd = b[i:i + 32]
        name = fd[:11].split(b"\x00")[0].decode("ascii")
        typ = chr(fd[11])
        length = fd[16]
        fields.append((name, typ, length))
        i += 32
    out = []
    for k in range(n):
        rec = b[hl + k * rl: hl + (k + 1) * rl]
        if not rec or rec[0:1] == b"*":
            continue
        off = 1
        row = {}
        for name, typ, length in fields:
            raw = rec[off:off + length]
            off += length
            if typ == "N":
                s = raw.strip().decode("ascii", "ignore")
                row[name] = None if not s else (int(s) if "." not in s else float(s))
            else:
                row[name] = raw.rstrip(b"\x00 ").decode("utf-8", "replace")
        out.append(row)
    return out


def load(name):
    im = Image.open(GEO / name)
    arr = np.array(im)
    im.close()
    return arr


def fnum(x, nd=2):
    return float(np.round(float(x), nd))


def pct(a, b):
    return round(100.0 * a / b, 3) if b else 0.0


def dstat(a):
    q = np.percentile(a, [10, 25, 50, 75, 90])
    return {
        "n": int(a.size),
        "min_m": fnum(a.min(), 3), "max_m": fnum(a.max(), 3),
        "mean_m": fnum(a.mean(), 3), "std_m": fnum(a.std(), 3),
        "p10_m": fnum(q[0], 3), "p25_m": fnum(q[1], 3),
        "median_m": fnum(q[2], 3), "p75_m": fnum(q[3], 3),
        "p90_m": fnum(q[4], 3),
    }


def write_csv(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        for r in rows:
            w.writerow([r.get(h, "") for h in header])


def main():
    print("GEO =", GEO)
    print("ROOT =", ROOT)
    now = datetime.now().astimezone().isoformat(timespec="seconds")

    raw = load("lith_raw.tif")
    grp = load("lith_group.tif")
    dist = load("dist_fault_m.tif")
    u = np.array(Image.open(UNITS_TIF))

    # --------------------------------------------------------------- grid QA
    checks = {}
    checks["same_shape_as_units"] = bool(raw.shape == grp.shape == dist.shape == u.shape == (311, 289))
    meta = json.loads(META_JSON.read_text(encoding="utf-8"))
    checks["meta_rows_cols_311x289"] = bool(meta["rows"] == 311 and meta["cols"] == 289 and meta["cell"] == 30.0)
    checks["meta_epsg_4526"] = bool(meta["sr"] == 4526)
    utfw = tfw(UNITS_TFW)
    max_tfw_diff = 0.0
    for name in ("lith_raw.tif", "lith_group.tif", "dist_fault_m.tif"):
        otfw = tfw(GEO / (Path(name).stem + ".tfw"))
        max_tfw_diff = max(max_tfw_diff, max(abs(a - b) for a, b in zip(utfw, otfw)))
    checks["tfw_identical_to_units_tfw"] = bool(max_tfw_diff < 1e-6)
    checks["tfw_max_abs_diff"] = max_tfw_diff
    # world file -> extent
    xmin = utfw[4] - utfw[0] / 2.0
    ymax = utfw[5] - utfw[3] / 2.0
    xmax = xmin + meta["cols"] * meta["cell"]
    ymin = ymax + meta["rows"] * utfw[3]
    checks["extent_matches_meta"] = bool(
        abs(xmin - meta["xmin"]) < 1e-5 and abs(ymin - meta["ymin"]) < 1e-5
        and abs(xmax - meta["xmax"]) < 1e-5 and abs(ymax - meta["ymax"]) < 1e-5)
    checks["dtypes_int32_int32_float32"] = bool(
        raw.dtype == np.int32 and grp.dtype == np.int32 and dist.dtype == np.float32)
    for name in ("lith_raw.tif", "lith_group.tif", "dist_fault_m.tif"):
        txt = (GEO / (Path(name).stem + ".prj")).read_text(encoding="utf-8", errors="replace")
        checks["prj_4526_" + Path(name).stem] = "CGCS2000_3_Degree_GK_Zone_38" in txt
    checks["lith_no_nodata_cells"] = bool(int((raw == -9999).sum()) == 0 and int((grp == -9999).sum()) == 0)
    checks["dist_finite_nonnegative"] = bool(np.isfinite(dist).all() and float(dist.min()) >= 0)
    checks["units_zero_cells"] = int((u == 0).sum())
    checks["units_valid_cells"] = int((u > 0).sum())
    checks["units_n_ids"] = int(len(np.unique(u[u > 0])))
    checks["units_ids_1_to_439"] = bool(set(np.unique(u[u > 0]).tolist()) == set(range(1, 440)))
    checks["units_zero_cells_expected_50404"] = bool((u == 0).sum() == 50404)
    checks["units_valid_cells_expected_39475"] = bool((u > 0).sum() == 39475)

    # cross-check against arcpy run info (if present)
    ai = GEO / "arcpy_run_info.json"
    if ai.exists():
        info = json.loads(ai.read_text(encoding="utf-8"))
        checks["arcpy_run_info_agrees"] = bool(
            info["raw_counts"].get("1") == int((raw == 1).sum())
            and info["raw_counts"].get("3") == int((raw == 3).sum())
            and info["group_counts"].get("1") == int((grp == 1).sum())
            and info["group_counts"].get("3") == int((grp == 3).sum())
            and abs(info["dist_min"] - float(dist.min())) < 1e-3
            and abs(info["dist_max"] - float(dist.max())) < 2e-2)

    # units.csv checks
    with open(UNITS_CSV, encoding="utf-8-sig", newline="") as fh:
        unit_attrs = list(csv.DictReader(fh))
    unit_attr = {int(r["uid"]): r for r in unit_attrs}
    area_sum = sum(float(r["area_km2"]) for r in unit_attrs)
    checks["units_csv_sum_area_matches_cells"] = bool(abs(area_sum - (u > 0).sum() * 900 / 1e6) < 1e-4)
    max_area_diff = 0.0
    for uid in np.unique(u[u > 0]):
        nc = int((u == uid).sum())
        max_area_diff = max(max_area_diff, abs(nc * 0.0009 - float(unit_attr[int(uid)]["area_km2"])))
    checks["units_csv_per_unit_area_matches_cells"] = bool(max_area_diff < 1e-6)

    # --------------------------------------------------------- class counts
    umask = u > 0
    n_full = int(raw.size)
    n_units_cells = int(umask.sum())
    area_full = n_full * 900 / 1e6
    area_units = n_units_cells * 900 / 1e6
    raw_full = np.bincount(raw.ravel(), minlength=4)
    raw_units = np.bincount(raw[umask], minlength=4)
    grp_full = np.bincount(grp.ravel(), minlength=4)
    grp_units = np.bincount(grp[umask], minlength=4)
    # values >3 are not expected and would silently be missed by bincount(minlength=4)
    assert int(raw.max()) <= 3 and int(grp.max()) <= 3
    assert raw_full[1:4].sum() == n_full and grp_full[1:4].sum() == n_full

    raw_rows = []
    for d in RAW_DEFS:
        c = d["code"]
        nf, nu = int(raw_full[c]), int(raw_units[c])
        raw_rows.append(dict(
            code=c, raw_key=d["raw_key"], TYPE=d["TYPE"], GLG=d["GLG"], GEN_GLG=d["GEN_GLG"],
            lithology_zh=d["lithology_zh"], lithology_en=d["lithology_en"],
            group_code=d["group_code"], color=d["color"],
            n_cells_full=nf, area_km2_full=fnum(nf * 0.0009, 4), pct_full_grid=pct(nf, n_full),
            n_cells_units=nu, area_km2_units=fnum(nu * 0.0009, 4), pct_units=pct(nu, n_units_cells),
            present_in_sample="yes" if nf > 0 else "no"))
    write_csv(GEO / "lith_classes.csv",
              list(raw_rows[0].keys()), raw_rows)

    grp_rows = []
    for d in GROUP_DEFS:
        c = d["code"]
        nf, nu = int(grp_full[c]), int(grp_units[c])
        grp_rows.append(dict(
            group_code=c, group_name_zh=d["name_zh"], group_name_en=d["name_en"],
            source_raw_codes=d["source_codes"], color=d["color"],
            n_cells_full=nf, area_km2_full=fnum(nf * 0.0009, 4), pct_full_grid=pct(nf, n_full),
            n_cells_units=nu, area_km2_units=fnum(nu * 0.0009, 4), pct_units=pct(nu, n_units_cells),
            present_in_sample="yes" if nf > 0 else "no", engineering_note_zh=d["note_zh"]))
    write_csv(GEO / "lith_group_classes.csv", list(grp_rows[0].keys()), grp_rows)

    # --------------------------------------------------------- unit tables
    ids = np.unique(u[umask])
    unit_lith_rows = []
    all_water_uids, partial_water_uids = [], []
    unit_means, unit_mins, unit_maxs = [], [], []
    for uid in ids:
        m = u == uid
        n = int(m.sum())
        gc = np.bincount(grp[m], minlength=4)
        rc = np.bincount(raw[m], minlength=4)
        assert int(gc[1:4].sum()) == n and int(rc[1:4].sum()) == n
        # main class: highest count; tie -> lower code (np.argmax picks first)
        gm = int(np.argmax(gc[1:4]) + 1)
        rm = int(np.argmax(rc[1:4]) + 1)
        nclasses = int((gc[1:4] > 0).sum())
        if gc[3] == n:
            all_water_uids.append(int(uid))
        elif gc[3] > 0:
            partial_water_uids.append(int(uid))
        unit_lith_rows.append(dict(
            uid=int(uid), n_cells=n, area_km2=fnum(n * 0.0009, 4),
            group_main_code=gm, group_main_zh=GROUP_BY_CODE[gm]["name_zh"],
            group_main_pct=fnum(100.0 * gc[gm] / n, 2), n_group_classes=nclasses,
            n_intrusive=int(gc[1]), n_quaternary=int(gc[2]), n_water=int(gc[3]),
            share_intrusive_pct=fnum(100.0 * gc[1] / n, 2),
            share_quaternary_pct=fnum(100.0 * gc[2] / n, 2),
            share_water_pct=fnum(100.0 * gc[3] / n, 2),
            raw_main_code=rm, raw_main_pct=fnum(100.0 * rc[rm] / n, 2),
            water_only_flag=1 if gc[3] == n else 0))
        dvals = dist[m].astype(np.float64)
        unit_means.append(float(dvals.mean()))
        unit_mins.append(float(dvals.min()))
        unit_maxs.append(float(dvals.max()))
        unit_fault_row = dict(
            uid=int(uid), n_cells=n,
            fault_min_m=fnum(dvals.min(), 2), fault_mean_m=fnum(dvals.mean(), 2),
            fault_median_m=fnum(np.median(dvals), 2), fault_max_m=fnum(dvals.max(), 2),
            fault_std_m=fnum(dvals.std(), 2),
            fault_p10_m=fnum(np.percentile(dvals, 10), 2),
            fault_p90_m=fnum(np.percentile(dvals, 90), 2))
        if uid == ids[0]:
            unit_fault_rows = []
        unit_fault_rows.append(unit_fault_row)

    write_csv(GEO / "unit_lith.csv", list(unit_lith_rows[0].keys()), unit_lith_rows)
    write_csv(GEO / "unit_fault.csv", list(unit_fault_rows[0].keys()), unit_fault_rows)

    # water-coded-unit context against independent terrain attributes
    aw = [unit_attr[x] for x in all_water_uids]
    aw_elev_max = [float(r["elev_max"]) for r in aw]
    aw_elev_min = [float(r["elev_min"]) for r in aw]
    aw_forest = [float(r["forest_frac"]) for r in aw]
    pw_shares = []
    for x in partial_water_uids:
        r = unit_lith_rows[list(ids).index(x)]
        pw_shares.append({"uid": x, "share_water_pct": r["share_water_pct"], "n_cells": r["n_cells"]})

    dist_full = dstat(dist.ravel())
    dist_units = dstat(dist[umask])

    raw_summary = {str(d["code"]): {
        "n_full": int(raw_full[d["code"]]),
        "area_km2_full": fnum(raw_full[d["code"]] * 0.0009, 4),
        "pct_full_grid": pct(int(raw_full[d["code"]]), n_full),
        "n_units": int(raw_units[d["code"]]),
        "area_km2_units": fnum(raw_units[d["code"]] * 0.0009, 4),
        "pct_units": pct(int(raw_units[d["code"]]), n_units_cells),
    } for d in RAW_DEFS}
    grp_summary = {str(d["code"]): {
        "name_zh": d["name_zh"],
        "n_full": int(grp_full[d["code"]]),
        "area_km2_full": fnum(grp_full[d["code"]] * 0.0009, 4),
        "pct_full_grid": pct(int(grp_full[d["code"]]), n_full),
        "n_units": int(grp_units[d["code"]]),
        "area_km2_units": fnum(grp_units[d["code"]] * 0.0009, 4),
        "pct_units": pct(int(grp_units[d["code"]]), n_units_cells),
    } for d in GROUP_DEFS}

    summary = {
        "generated_at": now,
        "study_area": {"W": SAMPLE_W, "S": SAMPLE_S, "E": SAMPLE_E, "N": SAMPLE_N,
                       "name": "珠海市斗门区黄杨山一带（v2 样区）"},
        "grid": {"rows": 311, "cols": 289, "cell_m": 30.0, "crs_epsg": 4526,
                 "crs_name": "CGCS2000_3_Degree_GK_Zone_38",
                 "extent": {"xmin": float(meta["xmin"]), "ymin": float(meta["ymin"]),
                            "xmax": float(meta["xmax"]), "ymax": float(meta["ymax"])},
                 "tfw_center": {"x": utfw[4], "y": utfw[5]}},
        "denominators": {"full_cells": n_full, "full_area_km2": fnum(area_full, 4),
                         "unit_cells": n_units_cells, "unit_area_km2": fnum(area_units, 4),
                         "n_units": int(len(ids))},
        "lith_raw": {"classes_present": [d["code"] for d in RAW_DEFS if raw_full[d["code"]] > 0],
                     "full": raw_summary,
                     "units": {str(d["code"]): {"n": int(raw_units[d["code"]]),
                                                 "pct_units": pct(int(raw_units[d["code"]]), n_units_cells)}
                               for d in RAW_DEFS}},
        "lith_group": {"classes_present": [d["code"] for d in GROUP_DEFS if grp_full[d["code"]] > 0],
                       "full": grp_summary},
        "lith_variation": {
            "n_units": int(len(ids)),
            "n_units_all_intrusive": int(len(ids) - len(all_water_uids) - len(partial_water_uids)),
            "n_units_partial_water": len(partial_water_uids),
            "n_units_all_water": len(all_water_uids),
            "uids_all_water": all_water_uids,
            "uids_partial_water": partial_water_uids,
            "partial_water_units": pw_shares,
            "all_water_units_elev_max_range_m": [fnum(min(aw_elev_max), 2), fnum(max(aw_elev_max), 2)],
            "all_water_units_elev_min_range_m": [fnum(min(aw_elev_min), 2), fnum(max(aw_elev_min), 2)],
            "all_water_units_forest_frac_max": fnum(max(aw_forest), 3),
            "n_all_water_units_with_elev_max_gt_50m": int(sum(1 for x in aw_elev_max if x > 50)),
            "distinct_nonwater_rock_groups": 1,
            "note": "After treating H2O as a non-lithology / suspect label, all slope-unit cells are the single intrusive class; no lithological contrast for v2."
        },
        "fault_distance_m": {
            "full_grid": dist_full, "unit_cells": dist_units,
            "dist_eq_zero_cells_full": int((dist == 0).sum()),
            "dist_eq_zero_cells_units": int(((dist == 0) & umask).sum()),
            "unit_mean_range_m": [fnum(min(unit_means), 2), fnum(max(unit_means), 2)],
            "unit_min_range_m": [fnum(min(unit_mins), 2), fnum(max(unit_mins), 2)],
            "unit_max_range_m": [fnum(min(unit_maxs), 2), fnum(max(unit_maxs), 2)],
            "unit_mean_median_m": fnum(float(np.median(unit_means)), 2),
            "unit_min_median_m": fnum(float(np.median(unit_mins)), 2),
        },
        "checks": checks,
    }
    (GEO / "stats_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---------------------------------------------------------- fault meta
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "probe_gmt", str(Path(__file__).resolve().parent / "probe_gmt.py"))
    pg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pg)

    fault_meta = {}
    cn_path = SRC_DIR / "CN-faults.gmt"
    if cn_path.exists():
        ffs = pg.parse_gmt(str(cn_path))
        near = [f for f in ffs
                if pg.bbox_of(f) and pg.intersects_bbox(pg.bbox_of(f),
                                                           SAMPLE_W - 0.70, SAMPLE_S - 0.70,
                                                           SAMPLE_E + 0.70, SAMPLE_N + 0.70)]
        hit0 = [f for f in ffs if pg.bbox_of(f) and
                pg.intersects_bbox(pg.bbox_of(f), SAMPLE_W, SAMPLE_S, SAMPLE_E, SAMPLE_N)]

        def rec(f):
            D = list(f["D"] or []) + [""] * 11
            vals = [x.strip().strip('"') for x in D]
            name_ch = vals[2] or vals[4]
            name_en = vals[3] or vals[5]
            return dict(name_ch=name_ch, name_en=name_en, feature=vals[7] or vals[6],
                        age=vals[8], age_desc=vals[9], ref=vals[10], src_feature_index=ffs.index(f))

        hit0_recs = []
        for f in hit0:
            r = rec(f)
            verts_in = any(SAMPLE_W <= x <= SAMPLE_E and SAMPLE_S <= y <= SAMPLE_N
                           for ring in f["rings"] for x, y in ring)
            r["has_vertex_inside_sample_bbox"] = bool(verts_in)
            hit0_recs.append(r)
        crossing = [r for r in hit0_recs if r["has_vertex_inside_sample_bbox"]]
        fault_meta = {
            "source_features_total": len(ffs),
            "source_features_without_attribute_record": sum(1 for f in ffs if not f["D"]),
            "source_features_bbox_within_0p70deg": len(near),
            "source_features_bbox_overlap_sample": len(hit0),
            "source_features_bbox_overlap_sample_attributes": hit0_recs,
            "fault_vertex_inside_sample": crossing,
            "source_gmt_sha256": sha256(cn_path) if cn_path.exists() else None,
            "source_scale": "1:4,000,000",
        }

    # fault lines shapefile DBF
    dbf_rows = read_dbf(GEO / "fault_lines.dbf")
    names = sorted(set(r["NAME_CH"] for r in dbf_rows if r.get("NAME_CH")))
    fault_meta.update({
        "title": "Fault lines used for dist_fault_m.tif (CN-faults / CAFD v2023 subset)",
        "generated_at": now,
        "download_date": GEN_DATE,
        "source": {
            "dataset": "China Active Faults Database (CAFD) v2023, 1:4,000,000; distributed as CN-faults.gmt by gmt-china/china-geospatial-data v0.4.0 (2024-12-25)",
            "publisher": "Institute of Geology, China Earthquake Administration (Xu Xiwei team)",
            "doi": "https://doi.org/10.12031/activefault.china.400.2023.db",
            "citation": "Wu, X., Xu, X., Yu, G., et al., 2024. The China Active Faults Database (CAFD) and its web system. Earth System Science Data, 16, 3391-3417. https://doi.org/10.5194/essd-16-3391-2024",
            "url_release": "https://github.com/gmt-china/china-geospatial-data/releases/tag/v0.4.0",
            "url_docs": "https://docs.gmt-china.org/latest/dataset/CN-faults/",
            "notes": "gmt-china docs: data from CAFDv2023 (released July 2024 by the Institute of Geology, CEA); original CAFD data access at data.earthquake.cn requires a signed agreement. gmt-china docs/README state research use only; repository has no explicit SPDX license."
        },
        "source_crs": "WGS84 (EPSG:4326) long/lat in GMT file; treated as CGCS2000 geographic (EPSG:4490) for projection",
        "target_crs": "EPSG:4526 CGCS2000 / 3-degree Gauss-Kruger zone 38",
        "sample_bbox_wgs84": {"W": SAMPLE_W, "S": SAMPLE_S, "E": SAMPLE_E, "N": SAMPLE_N},
        "fault_lines_file": "fault_lines.shp",
        "clip_buffer_m_around_grid": 30000,
        "faults_in_delivered_shapefile": len(dbf_rows),
        "fault_names_in_buffer": names,
        "faults_without_any_text_attribute_in_buffer": sum(
            1 for r in dbf_rows if not (r.get("NAME_CH") or r.get("NAME_EN") or r.get("AGE") or r.get("REF_SRC"))),
        "distance_raster": "dist_fault_m.tif",
        "distance_method": {
            "tool": "ArcGIS 10.8 Spatial Analyst arcpy.sa.EucDistance (planar Euclidean distance)",
            "maximum_distance_m": 100000,
            "cell_size_m": 30,
            "measurement": "distance from each cell centre to nearest clipped fault polyline; extent and snapRaster = units.tif",
            "note": "ArcGIS 10.8 EucDistance argument order is (source, maximum_distance, cell_size, ...); 100 km cap is far above observed maximum (7.23 km), so values are not capped inside the grid."
        },
        "distance_stats_m": {
            "full_grid": dist_full, "valid_slope_unit_cells": dist_units,
            "unit_mean_range_m": summary["fault_distance_m"]["unit_mean_range_m"],
            "unit_min_range_m": summary["fault_distance_m"]["unit_min_range_m"]
        },
        "notes": [
            "The sample is crossed by the inferred Niwanmen fault (泥湾门断裂, Qp2, middle-early Pleistocene, UAFS:Guangzhou); minimum distance is 0 in the full grid (293 cells), 84.85 m in valid slope-unit cells because the fault trace mostly falls outside the v1 slope-unit mask.",
            "CAFD 1:4M is a national-scale active-fault compilation. Location is generalized; only a subset of faults is represented. Do not interpret the 30 m distance raster as a high-resolution local fault survey.",
            "The 30 km buffer clip does not affect nearest-distance values inside the sample because every sample cell is within 7.24 km of a fault in the buffer.",
        ]
    })
    (GEO / "fault_meta.json").write_text(
        json.dumps(fault_meta, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---------------------------------------------------------- manifest
    def file_entry(rel, kind, role="", **extra):
        p = GEO / rel
        if not p.exists():
            return None
        e = {"path": rel, "abs_path": str(p), "kind": kind, "role": role,
             "bytes": p.stat().st_size, "sha256": sha256(p)}
        e.update(extra)
        return e

    files = []
    extent = summary["grid"]["extent"]
    for name, dtype, role, nodata, present in [
            ("lith_raw.tif", "int32", "candidate_lithology_raw", -9999, 0),
            ("lith_group.tif", "int32", "candidate_lithology_engineering_group", -9999, 0),
            ("dist_fault_m.tif", "float32", "candidate_fault_distance_m", -9999, 0)]:
        arr = load(name)
        extra = {"rows": 311, "cols": 289, "cell_size_m": 30.0, "crs_epsg": 4526,
                 "crs_name": "CGCS2000_3_Degree_GK_Zone_38", "extent": extent,
                 "dtype": dtype, "nodata": nodata, "nodata_cells": present,
                 "sidecars": [Path(name).stem + ".tfw", Path(name).stem + ".prj"]}
        if name.startswith("lith_"):
            extra["value_range"] = [int(arr.min()), int(arr.max())]
            cds = RAW_DEFS if name == "lith_raw.tif" else GROUP_DEFS
            keys = ("code", "raw_key", "lithology_zh", "lithology_en") if name == "lith_raw.tif" else (
                "code", "name_zh", "name_en", "color", "source_codes")
            extra["classes"] = [{k: d[k] for k in keys} for d in cds]
        else:
            extra["statistics"] = dist_full
            extra["style"] = {"suggested_ramp": ["#fff7bc", "#fec44f", "#d95f0e"],
                              "note": "continuous metres; no categorical colors"}
        files.append(file_entry(name, "raster", role, **extra))

    # shapefile
    shp = GEO / "fault_lines.shp"
    if shp.exists():
        hdr = shp.read_bytes()[:100]
        bbox = struct.unpack("<4d", hdr[36:68])
        fields = ["Id", "SRC_ID", "NAME_CH", "NAME_EN", "FEAT_EN", "AGE", "REF_SRC"]
        files.append(file_entry("fault_lines.shp", "vector", "fault_lines_30km_buffer",
                                geometry="polyline", crs_epsg=4526,
                                crs_name="CGCS2000_3_Degree_GK_Zone_38",
                                feature_count=len(dbf_rows), fields=fields,
                                extent={"xmin": bbox[0], "ymin": bbox[1], "xmax": bbox[2], "ymax": bbox[3]},
                                sidecars=["fault_lines.shx", "fault_lines.dbf", "fault_lines.prj",
                                          "fault_lines.cpg", "fault_lines.sbn", "fault_lines.sbx",
                                          "fault_lines.shp.xml"]))
    for rel, role, nrow in [
            ("lith_classes.csv", "raw_class_table", len(raw_rows)),
            ("lith_group_classes.csv", "engineering_group_class_table", len(grp_rows)),
            ("unit_lith.csv", "per_unit_lithology_summary", len(unit_lith_rows)),
            ("unit_fault.csv", "per_unit_fault_distance_summary", len(unit_fault_rows))]:
        p = GEO / rel
        with open(p, encoding="utf-8", newline="") as fh:
            head = next(csv.reader(fh))
        files.append(file_entry(rel, "table", role, rows=nrow, columns=head))
    for rel, role in [("fault_meta.json", "fault_metadata"), ("stats_summary.json", "statistics_summary"),
                      ("geo_data_report.md", "report")]:
        e = file_entry(rel, "metadata" if rel.endswith(".json") else "report", role)
        if e:
            files.append(e)
    e = file_entry("qa_arcpy.json", "qa", "arcgis_verification_metadata")
    if e:
        files.append(e)

    manifest = {
        "schema": "geo_data_manifest_v1",
        "project": "v2 AHP susceptibility: engineering geological group (lithology) and fault-distance candidate factors",
        "generated_at": now,
        "data_download_date": GEN_DATE,
        "study_area": summary["study_area"],
        "grid": summary["grid"],
        "units_mask": {
            "source_raster": "data/work/rasters/units.tif (outside geo folder; read-only)",
            "units_csv": "data/out/units.csv (outside geo folder; read-only)",
            "n_units": 439, "valid_cells": 39475, "zero_nodata_cells": 50404,
            "note": "units.tif has no CRS metadata (SR=Unknown) but its coordinates and the v1 meta.json define the EPSG:4526 grid. This task did not modify it."
        },
        "sources": [
            {"id": "geo3al", "title": "Generalized Geology of the Far East (geo3al)",
             "publisher": "U.S. Geological Survey (Central Energy Resources Team)",
             "publication_year": 1999, "usgs_release_date": "2021-05-24",
             "scale": "1:5,000,000", "original_map": "UNESCO/CMGW Geology of East and South Asia, 3rd ed., 1990, sheets 1-4",
             "doi": "https://doi.org/10.5066/P9EXVH3J",
             "usgs_report": "USGS Open-File Report 97-470-F",
             "url_metadata": "https://data.usgs.gov/datacatalog/metadata/USGS.60abc7f9d34ea221ce51e5ee.xml",
             "url_release": "https://github.com/gmt-china/china-geospatial-data/releases/tag/v0.4.0",
             "asset": "china-geospatial-data-UTF8.zip (22,930,612 bytes), file geo3al.gmt (22,111,213 bytes)",
             "asset_sha256": "4262a3348c32b36af06a6dcf7d86eeb339b5a5ed58564d16dd14892182b958f6",
             "source_gmt_sha256": "44042c35fc39db5935d064f9b5d5de28b6442d936141836eb5a499c3beb9baba",
             "date_accessed": GEN_DATE, "fields_used": ["TYPE", "GLG", "GEN_GLG", "AREA", "PERIMETER"],
             "license_note": "USGS FGDC useconst states the database contains UNESCO/CMGW IP; end users may use it for internal purposes including derivative works but may not redistribute the data individually or as a derivative work to third parties without permission. gmt-china repository has no explicit license. For course research only; do not publicly redistribute. See source/usgs_geo3al_fgdc_metadata.xml."},
            {"id": "cafd2023", "title": "China Active Faults Database (CAFD) v2023 - 1:4,000,000; CN-faults.gmt",
             "publisher": "Institute of Geology, China Earthquake Administration (Xu Xiwei team)",
             "scale": "1:4,000,000", "doi": "https://doi.org/10.12031/activefault.china.400.2023.db",
             "citation": "Wu, X., Xu, X., Yu, G., Ren, J., Yang, X., Chen, G., Xu, C., Du, K., Huang, X., Yang, H., Li, K., Hao, H., 2024. The China Active Faults Database (CAFD) and its web system. Earth System Science Data, 16, 3391-3417. https://doi.org/10.5194/essd-16-3391-2024",
             "url_metadata": "https://docs.gmt-china.org/latest/dataset/CN-faults/",
             "url_release": "https://github.com/gmt-china/china-geospatial-data/releases/tag/v0.4.0",
             "asset": "china-geospatial-data-UTF8.zip (22,930,612 bytes), file CN-faults.gmt (7,927,992 bytes)",
             "asset_sha256": "4262a3348c32b36af06a6dcf7d86eeb339b5a5ed58564d16dd14892182b958f6",
             "source_gmt_sha256": "7f5871f4af76a8f3cdc9c4190956fc7c33469ed4d05bb103ff68214f51ee7ea8",
             "date_accessed": GEN_DATE,
             "license_note": "gmt-china docs state the data are for research use only; the GitHub repository has no explicit license. Original CAFD data portal (data.earthquake.cn) requires a data-sharing agreement. Course/research use only; do not redistribute."}
        ],
        "class_legend": {
            "lith_raw": [{"code": d["code"], "raw_key": d["raw_key"], "TYPE": d["TYPE"],
                          "GLG": d["GLG"], "GEN_GLG": d["GEN_GLG"],
                          "name_zh": d["lithology_zh"], "name_en": d["lithology_en"],
                          "color": d["color"]}
                         for d in RAW_DEFS],
            "lith_group": [{"code": d["code"], "name_zh": d["name_zh"], "name_en": d["name_en"],
                            "color": d["color"], "source_raw_codes": d["source_codes"],
                            "source_raw_code": d["source_codes"]} for d in GROUP_DEFS],
            "dist_fault_m": {"type": "continuous", "unit": "metre", "nodata": -9999,
                             "suggested_ramp": ["#fff7bc", "#fec44f", "#d95f0e"]},
            "nodata": {"lith_raw.tif": -9999, "lith_group.tif": -9999, "dist_fault_m.tif": -9999},
            "reserved_codes_not_observed": {"raw_2_quaternary": "0 cells in sample", "group_2_quaternary": "0 cells in sample",
                                            "group_0_unknown": "not observed; 0 cells"}
        },
        "fault_meta": fault_meta,
        "evidence_summary": summary,
        "recommendations": {
            "engineering_geology_group_lithology": {
                "use_in_v2": False,
                "reason": "Only one rock class (intrusive, undifferentiated) covers 94.23% of valid slope-unit cells; the only other class (H2O, 5.77%) is non-lithology and is contradicted by high-elevation forested units, likely a 1:5M generalization artefact. No engineering-property contrast exists inside the 439 slope units.",
                "detail": "Do not use lith_group.tif/lith_raw.tif as a v2 susceptibility factor. Keep them as evidence only. The source is 1:5M and TYPE does not separate granite/sandstone/shale or strength; the raster cannot support an engineering-geology rock-group factor."
            },
            "fault_distance": {
                "use_in_v2": True,
                "confidence": "low-to-moderate (coarse national-scale, inferred fault trace; spatial contrast is real)",
                "reason": "Distance varies 84.85-7,164.41 m across valid slope-unit cells (mean 3,225.94 m); the inferred Niwanmen fault crosses the sample. Suitable as a coarse regional fault-proximity candidate, with clear limitations in report and not as a precise local active-fault dataset.",
                "detail": "Prefer a coarse classification or rank-normalisation with sensitivity checks; describe as 'distance to CAFD v2023 1:4M mapped fault'. Do not present it as a site-specific fault survey."
            }
        },
        "files": [f for f in files if f is not None],
        "scripts": [
            {"path": "scripts/00_download.ps1", "role": "download gmt-china v0.4.0 zip, verify sha256, extract, stage units.tif"},
            {"path": "scripts/01_make_vectors_and_rasters.py", "role": "ArcGIS 10.8 / Python 2.7: parse GMT, project, clip, rasterize, Euclidean distance"},
            {"path": "scripts/probe_gmt.py", "role": "GMT parser/bbox helper imported by 02_stats_and_qa.py"},
            {"path": "scripts/probe_results.py", "role": "optional ArcPy diagnostics: polygon intersection areas and clipped fault listing"},
            {"path": "scripts/02_stats_and_qa.py", "role": "Python 3.12: QA, class/unit statistics, fault metadata, manifest"},
            {"path": "scripts/03_verify_arcpy.py", "role": "ArcGIS 10.8 / Python 2.7: verify CRS, NoData, shapefile and grid metadata"},
            {"path": "scripts/run_all.ps1", "role": "re-run the whole pipeline"}
        ],
        "source_snapshot_files": [
            "source/usgs_geo3al_fgdc_metadata.xml", "source/github_release_v0.4.0.json",
            "source/github_repo_info.json", "source/downloads.sha256"],
        "notes": [
            "All new files are confined to _work/v2/geo (plus working copies under C:\\giswork\\v2geo). No tracked repository file was changed.",
            "Raster cells were produced by PolygonToRaster (CELL_CENTER) and EucDistance with env.extent and env.snapRaster set to units.tif; the final arrays were re-written as plain int32/float32 GeoTIFFs and re-checked.",
            "See geo_data_report.md for full methods, classification rationale, limitations and improvement attempts."
        ]
    }
    (GEO / "geo_data_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print("CSV rows: raw=%d group=%d unit_lith=%d unit_fault=%d" %
          (len(raw_rows), len(grp_rows), len(unit_lith_rows), len(unit_fault_rows)))
    print("counts raw full:", {d["code"]: int(raw_full[d["code"]]) for d in RAW_DEFS})
    print("counts raw units:", {d["code"]: int(raw_units[d["code"]]) for d in RAW_DEFS})
    print("units all-intrusive/partial/all-water: %d / %d / %d" %
          (len(ids) - len(all_water_uids) - len(partial_water_uids),
           len(partial_water_uids), len(all_water_uids)))
    print("all-water elev_max range: %s; forest_frac max: %s" %
          (summary["lith_variation"]["all_water_units_elev_max_range_m"],
           summary["lith_variation"]["all_water_units_forest_frac_max"]))
    print("dist full:", {k: dist_full[k] for k in ("min_m", "max_m", "mean_m", "median_m")})
    print("dist units:", {k: dist_units[k] for k in ("min_m", "max_m", "mean_m", "median_m")})
    print("checks:", {k: v for k, v in checks.items() if isinstance(v, bool)})
    print("wrote CSVs, stats_summary.json, fault_meta.json, geo_data_manifest.json")


if __name__ == "__main__":
    main()
