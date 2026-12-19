"""HM Railing Coords Export - Fusion add-in for Huginn and Muninn Metalworks.

Exports the centres of sketch circles (or circular edges) selected in order
to a 4-column CSV (x,y,z,p in inches; p = 1 post, p = 0 no-post grade break),
then lets the user mark selected circles as no-post grade breaks.
"""

import os
import sys
import traceback

import adsk.core
import adsk.fusion

_HERE = os.path.dirname(os.path.realpath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import coords_csv  # noqa: E402  (stdlib-only helper shipped beside this file)

ADDIN_NAME = "HM Railing Coords Export"
CMD_ID = "HMRailingCoordsExportCmd"
CMD_NAME = "Railing Coords Export"
CMD_TOOLTIP = ("Export railing post and grade-break circle coordinates to a "
               "CSV for your Huginn and Muninn Metalworks order.")
WORKSPACE_ID = "FusionSolidEnvironment"
PANEL_IDS = ("SolidScriptsAddinsPanel",)

IN_INFO = "hmrce_info"
IN_SELECT = "hmrce_circles"
IN_PATH = "hmrce_path"
IN_BROWSE = "hmrce_browse"
IN_GENERATE = "hmrce_generate"
IN_MARK = "hmrce_mark"
IN_STATUS = "hmrce_status"

INSTRUCTIONS = (
    "Step 1: Select the circles in order, from one end of the railing to the "
    "other (posts and grade breaks). Choose a CSV file, then click "
    "'Generate CSV'. Every point is written as a post (1).\n"
    "Step 2: The selection is cleared. Now select only the circles that are "
    "no-post grade breaks, then click 'Mark selected as no-post grade breaks'. "
    "Those rows change from 1 to 0. Upload the CSV with your order."
)

_app = None
_ui = None
_handlers = []
_button = None
_cmd_def = None


def _log(msg):
    try:
        if _app:
            _app.log(str(msg))
    except Exception:
        pass


# --------------------------------------------------------------------------
# Geometry
# --------------------------------------------------------------------------

def _circle_center_cm(entity):
    """Return the world-space centre (x, y, z) in centimetres, or None."""
    try:
        if isinstance(entity, adsk.fusion.SketchCircle):
            geom = entity.worldGeometry
            c = geom.center
            return (c.x, c.y, c.z)
        if isinstance(entity, adsk.fusion.BRepEdge):
            geom = entity.geometry
            if isinstance(geom, (adsk.core.Circle3D, adsk.core.Arc3D)):
                c = geom.center
                return (c.x, c.y, c.z)
        # Fallback: sketch arcs are not offered, but be tolerant.
        if hasattr(entity, "worldGeometry"):
            geom = entity.worldGeometry
            if hasattr(geom, "center"):
                c = geom.center
                return (c.x, c.y, c.z)
    except Exception:
        _log(traceback.format_exc())
    return None


def _selected_points_in(selection_input):
    """Centres of the selected circles, in selection order, in inches."""
    points = []
    skipped = 0
    for i in range(selection_input.selectionCount):
        entity = selection_input.selection(i).entity
        c = _circle_center_cm(entity)
        if c is None:
            skipped += 1
            continue
        points.append(coords_csv.point_cm_to_in(c))
    return points, skipped


def _set_status(inputs, text):
    box = inputs.itemById(IN_STATUS)
    if box:
        box.text = text


def _warn(text):
    if _ui and text:
        _ui.messageBox(text, ADDIN_NAME)


# --------------------------------------------------------------------------
# Actions
# --------------------------------------------------------------------------

def _ask_save_path(current):
    dlg = _ui.createFileDialog()
    dlg.title = "Save railing coordinates CSV"
    dlg.filter = "CSV files (*.csv)"
    dlg.isMultiSelectEnabled = False
    if current:
        folder = os.path.dirname(current)
        if folder and os.path.isdir(folder):
            dlg.initialDirectory = folder
        dlg.initialFilename = os.path.basename(current)
    else:
        dlg.initialFilename = "railing-coordinates.csv"
    if dlg.showSave() == adsk.core.DialogResults.DialogOK:
        return coords_csv.ensure_csv_extension(dlg.filename)
    return None


def _resolve_path(inputs, must_exist):
    path_input = inputs.itemById(IN_PATH)
    path = coords_csv.ensure_csv_extension(path_input.value)
    if not path or (must_exist and not os.path.isfile(path)):
        chosen = _ask_save_path(path)
        if not chosen:
            return None
        path = chosen
    path_input.value = path
    return path


def _do_generate(inputs):
    sel = inputs.itemById(IN_SELECT)
    if sel.selectionCount == 0:
        _set_status(inputs, "Step 1: select the circles in order first, then click Generate CSV.")
        return
    points, skipped = _selected_points_in(sel)
    if not points:
        _set_status(inputs, "None of the selected items are circles. Select sketch circles or circular edges.")
        return
    path = _resolve_path(inputs, must_exist=False)
    if not path:
        _set_status(inputs, "No CSV file chosen. Nothing was exported.")
        return
    if os.path.isfile(path):
        answer = _ui.messageBox(
            "%s already exists. Replace it? (All points will be written as posts = 1.)" % path,
            ADDIN_NAME, adsk.core.MessageBoxButtonTypes.YesNoButtonType)
        if answer != adsk.core.DialogResults.DialogYes:
            _set_status(inputs, "Generate CSV cancelled. The existing file was not changed.")
            return
    rows = coords_csv.generate_rows(points)
    try:
        coords_csv.write_csv_file(path, rows)
    except Exception as exc:
        _set_status(inputs, "Could not write the CSV: %s" % exc)
        return
    sel.clearSelection()
    msg = "Exported %d point%s to %s (all set to Post = 1)." % (
        len(rows), "" if len(rows) == 1 else "s", os.path.basename(path))
    if skipped:
        msg += " %d selected item%s ignored (not a circle)." % (skipped, "" if skipped == 1 else "s")
    msg += " Step 2: select the no-post grade-break circles, then click the grade-break button."
    _set_status(inputs, msg)


def _do_mark(inputs):
    sel = inputs.itemById(IN_SELECT)
    path = _resolve_path(inputs, must_exist=True)
    if not path:
        _set_status(inputs, "No CSV file chosen. Nothing was changed.")
        return
    if not os.path.isfile(path):
        _set_status(inputs, "CSV file not found: %s. Run Step 1 (Generate CSV) first." % path)
        return
    if sel.selectionCount == 0:
        _set_status(inputs, "Step 2: select the no-post grade-break circles, then click this button.")
        return
    try:
        rows = coords_csv.read_csv_file(path)
    except Exception as exc:
        _set_status(inputs, "Could not read the CSV: %s" % exc)
        return
    points, skipped = _selected_points_in(sel)
    new_rows, result = coords_csv.mark_no_post(rows, points)
    try:
        coords_csv.write_csv_file(path, new_rows)
    except Exception as exc:
        _set_status(inputs, "Could not write the CSV: %s" % exc)
        return
    status, warnings = coords_csv.describe_mark_result(result, os.path.basename(path))
    if skipped:
        warnings.append("%d selected item%s ignored (not a circle)." % (skipped, "" if skipped == 1 else "s"))
    if warnings:
        status += " Warning: " + " ".join(warnings)
    _set_status(inputs, status)
    sel.clearSelection()
    if warnings:
        _warn("\n\n".join(warnings))


# --------------------------------------------------------------------------
# Command event handlers
# --------------------------------------------------------------------------

class _InputChangedHandler(adsk.core.InputChangedEventHandler):
    def notify(self, args):
        try:
            inputs = args.inputs
            changed = args.input
            if changed.id == IN_BROWSE:
                path_input = inputs.itemById(IN_PATH)
                chosen = _ask_save_path(coords_csv.ensure_csv_extension(path_input.value))
                if chosen:
                    path_input.value = chosen
            elif changed.id == IN_GENERATE and changed.value:
                changed.value = False
                _do_generate(inputs)
            elif changed.id == IN_MARK and changed.value:
                changed.value = False
                _do_mark(inputs)
        except Exception:
            _warn("Something went wrong:\n" + traceback.format_exc())


class _ValidateHandler(adsk.core.ValidateInputsEventHandler):
    def notify(self, args):
        # Nothing to commit on OK; the buttons do the work.
        args.areInputsValid = True


class _CommandCreatedHandler(adsk.core.CommandCreatedEventHandler):
    def notify(self, args):
        try:
            cmd = args.command
            cmd.isOKButtonVisible = False
            cmd.cancelButtonText = "Close"
            cmd.isRepeatable = False
            inputs = cmd.commandInputs

            info = inputs.addTextBoxCommandInput(IN_INFO, "Instructions", INSTRUCTIONS, 6, True)
            info.isFullWidth = True

            sel = inputs.addSelectionInput(IN_SELECT, "Circles",
                                           "Select sketch circles or circular edges in order")
            sel.addSelectionFilter("SketchCircles")
            sel.addSelectionFilter("CircularEdges")
            sel.setSelectionLimits(0, 0)
            sel.tooltip = "Circles are recorded in the order you select them."

            path = inputs.addStringValueInput(IN_PATH, "CSV file", "")
            path.tooltip = "Path of the .csv file to write."
            browse = inputs.addBoolValueInput(IN_BROWSE, "Browse...", False, "", False)
            browse.tooltip = "Choose where to save the CSV file."

            gen = inputs.addBoolValueInput(IN_GENERATE, "Generate CSV (Step 1)", False, "", False)
            gen.tooltip = "Write x,y,z,1 for each selected circle, in selection order."

            mark = inputs.addBoolValueInput(
                IN_MARK, "Mark selected as no-post grade breaks (1 -> 0)", False, "", False)
            mark.tooltip = "Change matching rows in the CSV from 1 to 0."

            status = inputs.addTextBoxCommandInput(IN_STATUS, "Status", "", 4, True)
            status.isFullWidth = True

            on_changed = _InputChangedHandler()
            cmd.inputChanged.add(on_changed)
            _handlers.append(on_changed)
            on_validate = _ValidateHandler()
            cmd.validateInputs.add(on_validate)
            _handlers.append(on_validate)
        except Exception:
            _warn("Could not create the dialog:\n" + traceback.format_exc())


def _find_panel():
    ws = _ui.workspaces.itemById(WORKSPACE_ID)
    if not ws:
        return None
    for pid in PANEL_IDS:
        panel = ws.toolbarPanels.itemById(pid)
        if panel:
            return panel
    return None


def run(context):
    global _app, _ui, _cmd_def, _button
    try:
        _app = adsk.core.Application.get()
        _ui = _app.userInterface
        _cmd_def = _ui.commandDefinitions.itemById(CMD_ID)
        if _cmd_def:
            _cmd_def.deleteMe()
        _cmd_def = _ui.commandDefinitions.addButtonDefinition(
            CMD_ID, CMD_NAME, CMD_TOOLTIP)
        on_created = _CommandCreatedHandler()
        _cmd_def.commandCreated.add(on_created)
        _handlers.append(on_created)

        panel = _find_panel()
        if panel:
            existing = panel.controls.itemById(CMD_ID)
            if existing:
                existing.deleteMe()
            _button = panel.controls.addCommand(_cmd_def)
            _button.isPromoted = True
            _button.isPromotedByDefault = True
    except Exception:
        if _ui:
            _ui.messageBox("Add-in failed to start:\n" + traceback.format_exc(), ADDIN_NAME)


def stop(context):
    global _button, _cmd_def
    try:
        panel = _find_panel()
        if panel:
            ctrl = panel.controls.itemById(CMD_ID)
            if ctrl:
                ctrl.deleteMe()
        _button = None
        cd = _ui.commandDefinitions.itemById(CMD_ID) if _ui else None
        if cd:
            cd.deleteMe()
        _cmd_def = None
        del _handlers[:]
    except Exception:
        if _ui:
            _ui.messageBox("Add-in failed to stop cleanly:\n" + traceback.format_exc(), ADDIN_NAME)
