# HM Railing Coords Export

A free Fusion add-in from **Huginn and Muninn Metalworks**.

If you have Autodesk Fusion, you can place circles where your railing posts and grade breaks go, select them in order, and export a `railing-coordinates.csv` file to send with your order. The CSV uses the same format as the railing coordinates tool on our website: `x,y,z,p` in inches, where `p` is `1` for a post and `0` for a no-post grade break.

---

## 1. What you need

- Autodesk Fusion installed (Windows or macOS).
- This download, extracted (unzipped) to a folder you can find, for example your Downloads folder.

You do **not** need to know any programming.

## 2. Install the add-in

### Windows

1. Open the extracted folder.
2. Double-click **`install_python.bat`**.
   - If Windows shows "Windows protected your PC", click **More info**, then **Run anyway**.
3. If Python 3 is not installed, the window asks whether to install it. Answer **Y**. It installs Python automatically. If automatic install is not available, the Python download page opens; install Python and **tick "Add python.exe to PATH"**, then double-click `install_python.bat` again.
4. The window installs the add-in and shows the next steps. Press any key to close it.

Already have Python? You can instead open the folder in Command Prompt or Terminal and run:

    python tools\install.py

### macOS

1. Open Terminal (Applications > Utilities > Terminal).
2. Type `python3 ` (with a space), drag `tools/install.py` from the extracted folder into the Terminal window, and press Return. Or `cd` into the extracted folder and run:

       python3 tools/install.py

3. If macOS says Python is not installed or offers to install developer tools, install Python from <https://www.python.org/downloads/> and try again.

### Installer options

    python tools/install.py --dry-run        show where it would install
    python tools/install.py --dest FOLDER    install into a different AddIns folder
    python tools/install.py --uninstall      remove the add-in

The add-in is copied to:

- Windows: `%APPDATA%\Autodesk\Autodesk Fusion 360\API\AddIns\HMRailingCoordsExport`
- macOS: `~/Library/Application Support/Autodesk/Autodesk Fusion 360/API/AddIns/HMRailingCoordsExport`

### Manual install (no Python)

Copy the folder `fusion/HMRailingCoordsExport` into the AddIns folder shown above.

## 3. Activate the add-in in Fusion

1. Start (or restart) Autodesk Fusion.
2. Go to the **Utilities** tab and click **ADD-INS > Scripts and Add-Ins** (or press **Shift+S**).
3. Open the **Add-Ins** tab.
4. Select **HMRailingCoordsExport** and click **Run**.
5. Optional: tick **Run on Startup** so the add-in loads every time Fusion starts.
6. A **Railing Coords Export** button appears in the Utilities tab, ADD-INS panel.

## 4. Use the tool

Before you start, draw or place circles in Fusion at each post location and each grade break, for example sketch circles on your site plan. Keep the model in its final position, because the exported coordinates are the circles' world positions in inches.

1. Click **Railing Coords Export**.
2. **Step 1:** In the **Circles** box, select **all** circles **in order**, starting at one end of the railing and going to the other. Include both posts and grade breaks.
3. Click **Browse...** and choose where to save the CSV (for example `railing-coordinates.csv`).
4. Click **Generate CSV (Step 1)**. The file is written with every point set to post (`1`). The dialog stays open, the status line confirms the export, and the selection is cleared.
5. **Step 2:** Select only the circles that are **no-post grade breaks**.
6. Click **Mark selected as no-post grade breaks (1 -> 0)**. Those rows in the CSV change from `1` to `0`. The status line lists the point numbers (counted from 1) that are now no-post.
7. Close the dialog and upload the CSV with your Huginn and Muninn Metalworks order.

### Good to know

- Circles are matched to CSV rows by their X, Y, Z position (within 0.01 in). If you move a circle after Step 1, run Step 1 again.
- Running **Generate CSV** again rewrites the file with all points set to `1`, so redo Step 2 afterwards.
- The first and last points of a railing are normally posts. If you mark one as a no-post grade break, the tool warns you.
- If a selected circle does not match any row in the CSV, the tool tells you.
- You can also select circular edges of solid or surface bodies instead of sketch circles.

## CSV format

    x,y,z,p

- No header row.
- `x`, `y`, `z`: circle centre in inches.
- `p`: `1` = post, `0` = no-post grade break.
- One point per line, in railing order.

## License

MIT License. See [LICENSE](LICENSE). Use at your own risk; post placement is critical, so please check your CSV before ordering.
