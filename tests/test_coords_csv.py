import importlib.util
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDIN = os.path.join(ROOT, "fusion", "HMRailingCoordsExport")
sys.path.insert(0, ADDIN)

import coords_csv as cc  # noqa: E402


def _load_installer():
    spec = importlib.util.spec_from_file_location("hm_install", os.path.join(ROOT, "tools", "install.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# --- units and formatting -------------------------------------------------

def test_cm_to_inches():
    assert cc.cm_to_in(2.54) == pytest.approx(1.0)
    assert cc.cm_to_in(0) == 0
    assert cc.point_cm_to_in((2.54, 5.08, -25.4)) == pytest.approx((1.0, 2.0, -10.0))


@pytest.mark.parametrize("value,expected", [
    (12.0, "12"),
    (12.5, "12.5"),
    (1.23456, "1.2346"),
    (1.23454, "1.2345"),
    (-0.00001, "0"),
    (0.0, "0"),
    (-3.25, "-3.25"),
    (100.1000, "100.1"),
    (2.54 / 2.54, "1"),
])
def test_format_number(value, expected):
    assert cc.format_number(value) == expected


def test_no_scientific_notation_or_negative_zero():
    assert "e" not in cc.format_number(0.00001).lower()
    assert cc.format_number(-0.0) == "0"


# --- generation -----------------------------------------------------------

def test_generate_all_posts_no_header_exact_format():
    pts_cm = [(0, 0, 0), (121.92, 0, 15.24), (243.84, 60.96, 30.48)]
    pts_in = [cc.point_cm_to_in(p) for p in pts_cm]
    rows = cc.generate_rows(pts_in)
    text = cc.format_csv(rows)
    assert text == "0,0,0,1\n48,0,6,1\n96,24,12,1\n"
    assert "\r" not in text
    assert not text.startswith("x")
    for line in text.strip().split("\n"):
        cells = line.split(",")
        assert len(cells) == 4 and cells[3] == "1"


def test_generate_preserves_order():
    rows = cc.generate_rows([(5, 0, 0), (1, 0, 0), (3, 0, 0)])
    assert [r[0] for r in rows] == [5, 1, 3]


def test_write_file_uses_lf_and_no_bom(tmp_path):
    p = tmp_path / "railing-coordinates.csv"
    cc.write_csv_file(str(p), cc.generate_rows([(1.5, 2, 3)]))
    data = p.read_bytes()
    assert data == b"1.5,2,3,1\n"


def test_ensure_csv_extension():
    assert cc.ensure_csv_extension("a/b") == "a/b.csv"
    assert cc.ensure_csv_extension("a/b.CSV") == "a/b.CSV"
    assert cc.ensure_csv_extension(' "a/b.csv" ') == "a/b.csv"
    assert cc.ensure_csv_extension("") == ""


# --- reading --------------------------------------------------------------

def test_parse_basic():
    rows = cc.parse_csv("0,0,0,1\n48,0,6,0\n")
    assert rows == [[0, 0, 0, 1], [48, 0, 6, 0]]


def test_parse_bom_header_crlf_whitespace():
    text = "\ufeff X, Y, Z, P \r\n 0 , 0 , 0 , 1 \r\n\r\n 48, 0, 6, 0\r\n"
    assert cc.parse_csv(text) == [[0, 0, 0, 1], [48, 0, 6, 0]]


def test_read_file_with_bom(tmp_path):
    p = tmp_path / "in.csv"
    p.write_bytes(b"\xef\xbb\xbfx,y,z,p\r\n1,2,3,1\r\n")
    assert cc.read_csv_file(str(p)) == [[1, 2, 3, 1]]


def test_parse_negative_and_decimal_forms():
    assert cc.parse_csv("-1.5,.25,3.,0") == [[-1.5, 0.25, 3.0, 0]]


@pytest.mark.parametrize("bad", ["", "   \n", "1,2,3\n", "1,2,three,1\n", "1,2,3,2\n", "x,y,z,p\n"])
def test_parse_rejects_bad_input(bad):
    with pytest.raises(cc.CoordsCsvError):
        cc.parse_csv(bad)


# --- marking --------------------------------------------------------------

BASE = [[0, 0, 0, 1], [48, 0, 0, 1], [96, 0, 0, 1], [144, 0, 6, 1], [192, 0, 6, 1]]


def test_mark_by_tolerance():
    new, res = cc.mark_no_post(BASE, [(48.005, 0, 0), (96, 0.009, 0)])
    assert [r[3] for r in new] == [1, 0, 0, 1, 1]
    assert res["marked"] == [2, 3]
    assert res["nopost"] == [2, 3]
    assert res["unmatched"] == []
    assert res["endpoints"] == []
    # original not mutated
    assert all(r[3] == 1 for r in BASE)


def test_outside_tolerance_is_unmatched():
    new, res = cc.mark_no_post(BASE, [(48.02, 0, 0)])
    assert [r[3] for r in new] == [1, 1, 1, 1, 1]
    assert len(res["unmatched"]) == 1
    status, warnings = cc.describe_mark_result(res, "f.csv")
    assert any("did not match" in w for w in warnings)


def test_endpoint_warning_first_and_last():
    new, res = cc.mark_no_post(BASE, [(0, 0, 0), (192, 0, 6)])
    assert res["endpoints"] == [1, 5]
    status, warnings = cc.describe_mark_result(res, "f.csv")
    assert any("first or last" in w for w in warnings)


def test_status_lists_nopost_numbers():
    _, res = cc.mark_no_post(BASE, [(96, 0, 0), (144, 0, 6)])
    status, warnings = cc.describe_mark_result(res, "railing-coordinates.csv")
    assert "3, 4" in status
    assert "No-post points now: 3, 4." in status
    assert warnings == []


def test_mark_with_cm_input_converted():
    # circle at 48 in == 121.92 cm
    pt = cc.point_cm_to_in((121.92, 0, 0))
    new, res = cc.mark_no_post(BASE, [pt])
    assert new[1][3] == 0 and res["marked"] == [2]


def test_mark_roundtrip_file_with_bom_and_header(tmp_path):
    p = tmp_path / "r.csv"
    p.write_bytes(b"\xef\xbb\xbfx,y,z,p\r\n0,0,0,1\r\n48,0,0,1\r\n96,0,0,1\r\n")
    rows = cc.read_csv_file(str(p))
    new, res = cc.mark_no_post(rows, [(48, 0, 0)])
    cc.write_csv_file(str(p), new)
    assert p.read_bytes() == b"0,0,0,1\n48,0,0,0\n96,0,0,1\n"


def test_already_zero_stays_zero_and_accumulates():
    rows = [[0, 0, 0, 1], [48, 0, 0, 0], [96, 0, 0, 1]]
    new, res = cc.mark_no_post(rows, [(96, 0, 0)])
    assert res["nopost"] == [2, 3]
    new2, res2 = cc.mark_no_post(new, [(48, 0, 0)])
    assert res2["already"] == [2]
    assert [r[3] for r in new2] == [1, 0, 0]


def test_coords_preserved_when_rewriting():
    rows = cc.parse_csv("0.12345,0,0,1\n10,0,0,1\n20,0,0,1\n")
    new, _ = cc.mark_no_post(rows, [(10, 0, 0)])
    assert cc.format_csv(new).splitlines()[0] == "0.1235,0,0,1" or cc.format_csv(new).splitlines()[0].startswith("0.123")


# --- installer ------------------------------------------------------------

def test_install_dry_run_changes_nothing(tmp_path):
    inst = _load_installer()
    dest = tmp_path / "AddIns"
    msgs = []
    assert inst.install(str(dest), dry_run=True, out=msgs.append) == 0
    assert not dest.exists()
    assert any("Dry run" in m for m in msgs)


def test_install_real_copy(tmp_path):
    inst = _load_installer()
    dest = tmp_path / "AddIns"
    cache = os.path.join(ADDIN, "__pycache__")
    os.makedirs(cache, exist_ok=True)
    assert inst.install(str(dest), out=lambda m: None) == 0
    target = dest / "HMRailingCoordsExport"
    names = sorted(os.listdir(target))
    assert names == ["HMRailingCoordsExport.manifest", "HMRailingCoordsExport.py", "coords_csv.py"]
    # reinstall over an existing copy works
    assert inst.install(str(dest), out=lambda m: None) == 0
    # dest pointing directly at the add-in folder
    direct = tmp_path / "other" / "HMRailingCoordsExport"
    assert inst.install(str(direct), out=lambda m: None) == 0
    assert (direct / "coords_csv.py").exists()
    assert inst.uninstall(str(dest), out=lambda m: None) == 0
    assert not target.exists()


def test_install_cli_dry_run(tmp_path):
    dest = tmp_path / "AddIns"
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "install.py"),
                        "--dest", str(dest), "--dry-run"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "Dry run" in r.stdout
    assert not dest.exists()


def test_default_dirs():
    inst = _load_installer()
    win = inst.default_addins_dir("Windows", {"APPDATA": "C:\\Users\\a\\AppData\\Roaming"}, "C:\\Users\\a")
    assert win.endswith(os.path.join("Autodesk", "Autodesk Fusion 360", "API", "AddIns"))
    mac = inst.default_addins_dir("Darwin", {}, "/Users/a")
    assert mac == os.path.join("/Users/a", "Library", "Application Support", "Autodesk",
                               "Autodesk Fusion 360", "API", "AddIns")


def test_addin_has_no_third_party_imports_and_compiles():
    import py_compile
    py_compile.compile(os.path.join(ADDIN, "HMRailingCoordsExport.py"), doraise=True)
    py_compile.compile(os.path.join(ADDIN, "coords_csv.py"), doraise=True)
    src = open(os.path.join(ADDIN, "coords_csv.py")).read()
    assert "adsk" not in src
