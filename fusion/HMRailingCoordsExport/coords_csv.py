"""Pure-Python CSV, unit conversion and matching helpers.

Stdlib only and free of any Fusion dependency, so it can be unit tested
outside Autodesk Fusion.

CSV format (matches the Huginn and Muninn Metalworks railing coordinates tool):
    x,y,z,p
  * four comma-separated columns, one point per line
  * no header row is written on export
  * x, y, z are in inches
  * p is 1 for a post, 0 for a no-post grade break
  * lines end with a newline character
"""

import math
import os

CM_PER_INCH = 2.54
DEFAULT_DECIMALS = 4
DEFAULT_TOLERANCE_IN = 0.01


class CoordsCsvError(ValueError):
    """Raised when a CSV file cannot be understood."""


def cm_to_in(value_cm):
    """Convert a Fusion internal length (centimetres) to inches."""
    return float(value_cm) / CM_PER_INCH


def point_cm_to_in(point_cm):
    """Convert an (x, y, z) tuple in centimetres to inches."""
    return tuple(cm_to_in(v) for v in point_cm)


def format_number(value, decimals=DEFAULT_DECIMALS):
    """Round cleanly to the given number of decimals and drop trailing zeros.

    12.0 -> "12", 12.5000 -> "12.5", 1.23456 -> "1.2346", -0.00001 -> "0".
    """
    v = round(float(value), decimals)
    if v == 0:
        v = 0.0  # avoid "-0"
    text = ("{:." + str(decimals) + "f}").format(v)
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


def format_row(x, y, z, p):
    return ",".join([format_number(x), format_number(y), format_number(z),
                     "1" if int(p) else "0"])


def format_csv(rows):
    """Serialise rows of (x, y, z, p) to CSV text: no header, newline endings."""
    return "".join(format_row(*row) + "\n" for row in rows)


def generate_rows(points_in):
    """Build rows with every 4th column set to 1 (post)."""
    return [(float(x), float(y), float(z), 1) for (x, y, z) in points_in]


def _is_number(text):
    try:
        v = float(text)
    except ValueError:
        return False
    return math.isfinite(v) and not any(c in text.lower() for c in ("e", "n", "i"))


def parse_csv(text):
    """Parse CSV text.

    Tolerates a UTF-8 BOM, CRLF line endings, blank lines, surrounding
    whitespace and an optional header row. Returns a list of [x, y, z, p].
    """
    if text is None:
        raise CoordsCsvError("The file is empty.")
    text = text.lstrip("\ufeff")
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    numbered = [(i + 1, ln.strip()) for i, ln in enumerate(lines) if ln.strip()]
    if not numbered:
        raise CoordsCsvError("That file has no coordinates.")
    start = 0
    first_cells = [c.strip() for c in numbered[0][1].split(",")]
    if not all(_is_number(c) for c in first_cells[:3]):
        start = 1  # treat a non-numeric first line as a header row
    rows = []
    for lineno, ln in numbered[start:]:
        cells = [c.strip() for c in ln.split(",")]
        if len(cells) == 5 and cells[4] == "":
            cells = cells[:4]  # tolerate a trailing comma
        if len(cells) != 4:
            raise CoordsCsvError("Line %d must be x,y,z,p." % lineno)
        if not all(_is_number(c) for c in cells[:3]):
            raise CoordsCsvError("Line %d needs numeric x, y, and z in inches." % lineno)
        if cells[3] not in ("0", "1"):
            raise CoordsCsvError("Line %d needs p as 0 or 1." % lineno)
        rows.append([float(cells[0]), float(cells[1]), float(cells[2]), int(cells[3])])
    if not rows:
        raise CoordsCsvError("That file has no coordinates.")
    return rows


def read_csv_file(path):
    with open(path, "rb") as fh:
        data = fh.read()
    if data[:3] == b"\xef\xbb\xbf":
        data = data[3:]
    return parse_csv(data.decode("utf-8", errors="replace"))


def write_csv_file(path, rows):
    folder = os.path.dirname(os.path.abspath(path))
    if folder and not os.path.isdir(folder):
        raise CoordsCsvError("The folder %s does not exist." % folder)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(format_csv(rows))


def ensure_csv_extension(path):
    path = (path or "").strip().strip('"')
    if path and not path.lower().endswith(".csv"):
        path += ".csv"
    return path


def _distance(a, b):
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)


def mark_no_post(rows, selected_in, tolerance=DEFAULT_TOLERANCE_IN):
    """Set p = 0 for every row whose (x, y, z) matches a selected point.

    Returns (new_rows, result). result holds:
      marked     sorted 1-based numbers of selected rows (now 0)
      already    1-based numbers that were already 0 before this call
      unmatched  selected points (inches) that matched no row
      ambiguous  selected points that were equally close to two rows
      endpoints  1-based numbers in marked that are the first or last row
      nopost     sorted 1-based numbers of all rows with p == 0 afterwards
    """
    new_rows = [list(r) for r in rows]
    marked, already, unmatched, ambiguous = [], [], [], []
    for pt in selected_in:
        hits = []
        for i, r in enumerate(new_rows):
            d = _distance(pt, r)
            if d <= tolerance + 1e-12:
                hits.append((d, i))
        if not hits:
            unmatched.append(tuple(pt))
            continue
        hits.sort()
        best = hits[0][1]
        if len(hits) > 1 and abs(hits[1][0] - hits[0][0]) < 1e-9:
            ambiguous.append(tuple(pt))
        if new_rows[best][3] == 0:
            already.append(best + 1)
        new_rows[best][3] = 0
        marked.append(best + 1)
    marked = sorted(set(marked))
    n = len(new_rows)
    result = {
        "marked": marked,
        "already": sorted(set(already)),
        "unmatched": unmatched,
        "ambiguous": ambiguous,
        "endpoints": [k for k in marked if k == 1 or k == n],
        "nopost": [i + 1 for i, r in enumerate(new_rows) if r[3] == 0],
    }
    return new_rows, result


def _nums(values):
    return ", ".join(str(v) for v in values)


def describe_mark_result(result, filename, tolerance=DEFAULT_TOLERANCE_IN):
    """Return (status_text, [warnings]) for the grade-break button."""
    parts = []
    if result["marked"]:
        parts.append("Marked point%s %s as no-post (0) in %s." % (
            "" if len(result["marked"]) == 1 else "s",
            _nums(result["marked"]), filename))
    else:
        parts.append("No points were changed in %s." % filename)
    if result["nopost"]:
        parts.append("No-post points now: %s." % _nums(result["nopost"]))
    else:
        parts.append("No points are marked no-post.")
    warnings = []
    if result["unmatched"]:
        k = len(result["unmatched"])
        warnings.append("%d selected circle%s did not match any row in the CSV "
                        "(within %g in). Was the CSV generated from these circles?"
                        % (k, "" if k == 1 else "s", tolerance))
    if result["ambiguous"]:
        k = len(result["ambiguous"])
        warnings.append("%d selected circle%s matched more than one row; the "
                        "closest row was used." % (k, "" if k == 1 else "s"))
    if result["endpoints"]:
        e = result["endpoints"]
        warnings.append("Point%s %s %s the first or last point of the railing, "
                        "which is normally a post. Please check." % (
                            "" if len(e) == 1 else "s", _nums(e),
                            "is" if len(e) == 1 else "are"))
    return " ".join(parts), warnings
