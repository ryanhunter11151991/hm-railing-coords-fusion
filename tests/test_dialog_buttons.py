"""Regression tests for the Step 1 / Step 2 dialog buttons (UI layer, stubbed Fusion API).

The Step 1 and Step 2 buttons are boolean inputs shown as text click-buttons
(isCheckBox=False). A click toggles the button's value, and the handler only
acts when the value becomes True. If the button starts out pressed
(initialValue=True), the first click turns it off and does nothing, so the
user has to click twice. These tests drive the real dialog handlers with a
small stand-in for the Fusion API and check that one click is enough.
"""
import importlib.util
import os
import sys
import types

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDIN = os.path.join(ROOT, "fusion", "HMRailingCoordsExport")


class _Obj:
    pass


class _Point:
    def __init__(self, x, y, z):
        self.x, self.y, self.z = x, y, z


class SketchCircle:
    def __init__(self, x_in, y_in, z_in):
        self.worldGeometry = _Obj()
        self.worldGeometry.center = _Point(x_in * 2.54, y_in * 2.54, z_in * 2.54)


class Input:
    def __init__(self, kind, id, name, **kw):
        self.kind, self.id, self.name = kind, id, name
        self.tooltip = ""
        self.isFullWidth = False
        self.__dict__.update(kw)


class BoolInput(Input):
    def __init__(self, id, name, is_checkbox, icon, value):
        super().__init__("bool", id, name, value=value)
        self.isCheckBox = is_checkbox
        self.resourceFolder = icon


class SelectionInput(Input):
    def __init__(self, id, name):
        super().__init__("selection", id, name)
        self._sel = []
        self.filters = []

    def addSelectionFilter(self, f):
        self.filters.append(f)

    def setSelectionLimits(self, lo, hi=0):
        pass

    @property
    def selectionCount(self):
        return len(self._sel)

    def selection(self, i):
        s = _Obj()
        s.entity = self._sel[i]
        return s

    def clearSelection(self):
        self._sel = []

    def select(self, entities):
        self._sel = list(entities)


class Inputs:
    def __init__(self):
        self.all = {}

    def _add(self, inp):
        assert inp.id not in self.all, "duplicate id " + inp.id
        self.all[inp.id] = inp
        return inp

    def itemById(self, id):
        return self.all.get(id)

    def addSelectionInput(self, id, name, prompt):
        return self._add(SelectionInput(id, name))

    def addBoolValueInput(self, id, name, is_checkbox, icon="", value=False):
        return self._add(BoolInput(id, name, is_checkbox, icon, value))

    def addStringValueInput(self, id, name, value=""):
        return self._add(Input("string", id, name, value=value))

    def addTextBoxCommandInput(self, id, name, text, rows, read_only):
        return self._add(Input("text", id, name, text=text))


class Event:
    def __init__(self):
        self.handlers = []

    def add(self, h):
        self.handlers.append(h)

    def fire(self, args):
        for h in self.handlers:
            h.notify(args)


class Command:
    def __init__(self):
        self.commandInputs = Inputs()
        self.inputChanged = Event()
        self.validateInputs = Event()


class UI:
    def __init__(self):
        self.messages = []

    def messageBox(self, text, *a):
        self.messages.append(text)
        return 2  # DialogYes


def _install_stubs():
    core = types.ModuleType("adsk.core")

    class Handler:
        def notify(self, args):
            pass

    core.InputChangedEventHandler = Handler
    core.ValidateInputsEventHandler = Handler
    core.CommandCreatedEventHandler = Handler
    core.CommandEventHandler = Handler
    core.Circle3D = type("Circle3D", (), {})
    core.Arc3D = type("Arc3D", (), {})
    core.DialogResults = type("DialogResults", (), {"DialogOK": 0, "DialogCancel": 1, "DialogYes": 2})
    core.MessageBoxButtonTypes = type("MessageBoxButtonTypes", (), {"YesNoButtonType": 3})
    fusion = types.ModuleType("adsk.fusion")
    fusion.SketchCircle = SketchCircle
    fusion.BRepEdge = type("BRepEdge", (), {})
    adsk = types.ModuleType("adsk")
    adsk.core, adsk.fusion = core, fusion
    sys.modules.update({"adsk": adsk, "adsk.core": core, "adsk.fusion": fusion})


def _load_addin():
    _install_stubs()
    if ADDIN not in sys.path:
        sys.path.insert(0, ADDIN)
    spec = importlib.util.spec_from_file_location(
        "hmrce_under_test", os.path.join(ADDIN, "HMRailingCoordsExport.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod._ui = UI()
    return mod


def _open_dialog(mod):
    cmd = Command()
    args = _Obj()
    args.command = cmd
    mod._CommandCreatedHandler().notify(args)
    assert mod._ui.messages == []
    return cmd


def _click(cmd, input_id):
    """A user click on a text click-button toggles its value, then inputChanged fires."""
    btn = cmd.commandInputs.itemById(input_id)
    btn.value = not btn.value
    args = _Obj()
    args.inputs = cmd.commandInputs
    args.input = btn
    cmd.inputChanged.fire(args)


@pytest.fixture
def dialog(tmp_path):
    mod = _load_addin()
    cmd = _open_dialog(mod)
    path = str(tmp_path / "railing-coordinates.csv")
    cmd.commandInputs.itemById(mod.IN_PATH).value = path
    circles = [SketchCircle(0, 0, 0), SketchCircle(10, 0, 0), SketchCircle(20, 0, 5),
               SketchCircle(30, 0, 5)]
    return mod, cmd, path, circles


@pytest.mark.parametrize("button", ["IN_GENERATE", "IN_MARK"])
def test_step_buttons_are_unpressed_text_buttons(dialog, button):
    mod, cmd, _, _ = dialog
    btn = cmd.commandInputs.itemById(getattr(mod, button))
    assert btn.isCheckBox is False
    assert btn.value is False, "button starts pressed, so the first click only un-presses it"


def test_step1_one_click_writes_csv_and_clears_selection(dialog):
    mod, cmd, path, circles = dialog
    sel = cmd.commandInputs.itemById(mod.IN_SELECT)
    sel.select(circles)
    _click(cmd, mod.IN_GENERATE)
    assert mod._ui.messages == []
    assert os.path.isfile(path), "one click on Step 1 did not write the CSV"
    rows = mod.coords_csv.read_csv_file(path)
    assert len(rows) == 4
    assert sel.selectionCount == 0, "one click on Step 1 did not clear the selection"


def test_step2_one_click_marks_grade_breaks(dialog):
    mod, cmd, path, circles = dialog
    sel = cmd.commandInputs.itemById(mod.IN_SELECT)
    sel.select(circles)
    _click(cmd, mod.IN_GENERATE)
    sel.select([circles[1]])
    _click(cmd, mod.IN_MARK)
    rows = mod.coords_csv.read_csv_file(path)
    flags = [str(r[3]) if isinstance(r, (list, tuple)) else str(r).split(",")[3] for r in rows]
    assert flags == ["1", "0", "1", "1"]
    assert sel.selectionCount == 0
