from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal
from xml.etree import ElementTree as ET

BindingType = Literal[
    "key_tap",
    "key_hold",
    "key_combo_tap",
    "key_combo_hold",
    "mouse_button_tap",
    "mouse_button_hold",
    "scroll",
    "special_tap",
]
Direction = Literal["up", "down", "left", "right"]
ACTION_TYPES = (
    "key_tap",
    "key_hold",
    "key_combo_tap",
    "key_combo_hold",
    "mouse_button_tap",
    "mouse_button_hold",
    "scroll",
    "special_tap",
)
KEY_OPTIONS = (
    "enter",
    "escape",
    "space",
    "tab",
    "delete",
    "left",
    "up",
    "right",
    "down",
    "f",
    "g",
    "h",
    "m",
    "p",
    "r",
    "s",
    "v",
    "z",
    "shift",
    "control",
    "alt",
    "meta",
    "command",
)
MOUSE_BUTTON_OPTIONS = ("left", "middle", "right")
SPECIAL_ACTION_OPTIONS = ("system_menu",)

SDL_NAME = "SDL GameController"
SDL_UNIQUE_ID = "sdlgamecontroller"
AM_APP_VERSION = "3.5.1"
AM_CONFIG_VERSION = "19"
STICK_DIRECTION_INDEX = {"up": 1, "right": 3, "down": 5, "left": 7}
STICK_MOUSE_CODE = {"up": 1, "down": 2, "left": 3, "right": 4}
DPAD_DIRECTION_INDEX = {"up": 1, "down": 2, "left": 4, "right": 8}
BUTTON_INDEX = {
    "a": 1,
    "b": 2,
    "x": 3,
    "y": 4,
    "lb": 5,
    "rb": 6,
    "back": 7,
    "start": 8,
    "guide": 9,
    "left_stick_press": 10,
    "right_stick_press": 11,
}
TRIGGER_INDEX = {"left": 5, "right": 6}
QT_KEY_MAP = {
    "enter": "0x1000004",
    "escape": "0x1000000",
    "tab": "0x1000001",
    "delete": "0x1000007",
    "space": "0x20",
    "left": "0x1000012",
    "up": "0x1000013",
    "right": "0x1000014",
    "down": "0x1000015",
    "shift": "0x1000020",
    "control": "0x1000021",
    "meta": "0x1000022",
    "alt": "0x1000023",
    "f": "0x46",
    "g": "0x47",
    "h": "0x48",
    "m": "0x4d",
    "p": "0x50",
    "r": "0x52",
    "s": "0x53",
    "v": "0x56",
    "z": "0x5a",
}
MAC_KEYCODE_MAP = {
    "enter": 36,
    "escape": 53,
    "tab": 48,
    "delete": 51,
    "space": 49,
    "f": 3,
    "g": 5,
    "h": 4,
    "m": 46,
    "p": 35,
    "r": 15,
    "s": 1,
    "v": 9,
    "z": 6,
    "left": 123,
    "right": 124,
    "down": 125,
    "up": 126,
    "shift": 56,
    "control": 59,
    "alt": 58,
    "command": 55,
    "meta": 55,
}
MOUSE_BUTTON_MAP = {"left": 1, "middle": 2, "right": 3, "wheel_up": 4, "wheel_down": 5}


@dataclass(slots=True)
class ActionBinding:
    type: BindingType
    label: str
    key: str | None = None
    keys: list[str] | None = None
    mouse_button: str | None = None
    delta_y: int | None = None
    threshold: float | None = None
    special: str | None = None


@dataclass(slots=True)
class StickMoveBinding:
    mode: Literal["mouse_move"]
    deadzone: float
    multiplier: float
    sensitivity: int


@dataclass(slots=True)
class RightStickBinding:
    deadzone: float
    up: ActionBinding
    down: ActionBinding
    left: ActionBinding
    right: ActionBinding


@dataclass(slots=True)
class TriggerBindings:
    left: ActionBinding
    right: ActionBinding


@dataclass(slots=True)
class AppBindings:
    schema_version: int
    app_name: str
    display_name: str
    notes: str
    left_stick: StickMoveBinding
    right_stick: RightStickBinding
    triggers: TriggerBindings
    buttons: dict[str, ActionBinding]
    dpad: dict[str, ActionBinding]


def load_bindings(config_path: Path) -> AppBindings:
    data = json.loads(config_path.read_text())
    return AppBindings(
        schema_version=data["schema_version"],
        app_name=data["app_name"],
        display_name=data["display_name"],
        notes=data.get("notes", ""),
        left_stick=StickMoveBinding(**data["left_stick"]),
        right_stick=RightStickBinding(
            deadzone=data["right_stick"]["deadzone"],
            up=_load_action(data["right_stick"]["up"]),
            down=_load_action(data["right_stick"]["down"]),
            left=_load_action(data["right_stick"]["left"]),
            right=_load_action(data["right_stick"]["right"]),
        ),
        triggers=TriggerBindings(
            left=_load_action(data["triggers"]["left"]),
            right=_load_action(data["triggers"]["right"]),
        ),
        buttons={name: _load_action(binding) for name, binding in data["buttons"].items()},
        dpad={name: _load_action(binding) for name, binding in data["dpad"].items()},
    )


def _load_action(data: dict) -> ActionBinding:
    keys = data.get("keys")
    key = data.get("key")
    if keys is None and key is not None:
        keys = [key]
    return ActionBinding(
        type=data["type"],
        label=data["label"],
        key=key,
        keys=keys,
        mouse_button=data.get("mouse_button"),
        delta_y=data.get("delta_y"),
        threshold=data.get("threshold"),
        special=data.get("special"),
    )


def bindings_to_json_dict(bindings: AppBindings) -> dict:
    return asdict(bindings)


def save_bindings(bindings: AppBindings, output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(bindings_to_json_dict(bindings), indent=2) + "\n")
    return output_path


def write_macos_runtime_config(bindings: AppBindings, output_path: Path) -> Path:
    output_path.write_text(json.dumps(bindings_to_json_dict(bindings), indent=2) + "\n")
    return output_path


def write_antimicrox_profile(
    bindings: AppBindings,
    output_path: Path,
    *,
    target_platform: str,
) -> Path:
    root = ET.Element(
        "gamecontroller",
        {"configversion": AM_CONFIG_VERSION, "appversion": AM_APP_VERSION},
    )

    ET.SubElement(root, "sdlname").text = SDL_NAME
    ET.SubElement(root, "uniqueID").text = SDL_UNIQUE_ID
    ET.SubElement(root, "stickAxisAssociation", {"index": "1", "xAxis": "1", "yAxis": "2"})
    ET.SubElement(root, "stickAxisAssociation", {"index": "2", "xAxis": "3", "yAxis": "4"})

    vdpad = ET.SubElement(root, "vdpadButtonAssociations", {"index": "1"})
    ET.SubElement(vdpad, "vdpadButtonAssociation", {"axis": "0", "button": "12", "direction": "1"})
    ET.SubElement(vdpad, "vdpadButtonAssociation", {"axis": "0", "button": "13", "direction": "4"})
    ET.SubElement(vdpad, "vdpadButtonAssociation", {"axis": "0", "button": "14", "direction": "8"})
    ET.SubElement(vdpad, "vdpadButtonAssociation", {"axis": "0", "button": "15", "direction": "2"})

    names = ET.SubElement(root, "names")
    ET.SubElement(names, "controlstickname", {"index": "1"}).text = "Left Stick"
    ET.SubElement(names, "controlstickname", {"index": "2"}).text = "Right Stick"

    sets = ET.SubElement(root, "sets")
    set1 = ET.SubElement(sets, "set", {"index": "1"})

    _add_mouse_stick(
        set1,
        index=1,
        sensitivity=bindings.left_stick.sensitivity,
        directions=("up", "right", "down", "left"),
    )
    _add_key_stick(
        set1,
        index=2,
        actions={
            "up": bindings.right_stick.up,
            "right": bindings.right_stick.right,
            "down": bindings.right_stick.down,
            "left": bindings.right_stick.left,
        },
        target_platform=target_platform,
    )
    _add_dpad(set1, bindings.dpad, target_platform=target_platform)
    _add_trigger(set1, TRIGGER_INDEX["left"], bindings.triggers.left, target_platform=target_platform)
    _add_trigger(set1, TRIGGER_INDEX["right"], bindings.triggers.right, target_platform=target_platform)

    for button_name, binding in bindings.buttons.items():
        index = BUTTON_INDEX.get(button_name)
        if index is None:
            continue
        _add_button(set1, index, binding, target_platform=target_platform)

    xml = ET.tostring(root, encoding="unicode")
    output_path.write_text('<?xml version="1.0" encoding="UTF-8"?>\n' + xml + "\n")
    return output_path


def _add_mouse_stick(
    parent: ET.Element,
    *,
    index: int,
    sensitivity: int,
    directions: tuple[Direction, Direction, Direction, Direction],
) -> None:
    stick = ET.SubElement(parent, "stick", {"index": str(index)})
    ET.SubElement(stick, "calibrated").text = "false"
    ET.SubElement(stick, "summary").text = ""
    ET.SubElement(stick, "diagonalRange").text = "65"

    for direction in directions:
        stickbutton = ET.SubElement(
            stick, "stickbutton", {"index": str(STICK_DIRECTION_INDEX[direction])}
        )
        ET.SubElement(stickbutton, "mousespeedx").text = str(sensitivity)
        ET.SubElement(stickbutton, "mousespeedy").text = str(sensitivity)
        ET.SubElement(stickbutton, "mouseacceleration").text = "linear"
        slots = ET.SubElement(stickbutton, "slots")
        slot = ET.SubElement(slots, "slot")
        ET.SubElement(slot, "code").text = str(STICK_MOUSE_CODE[direction])
        ET.SubElement(slot, "mode").text = "mousemovement"


def _add_key_stick(
    parent: ET.Element,
    *,
    index: int,
    actions: dict[Direction, ActionBinding],
    target_platform: str,
) -> None:
    stick = ET.SubElement(parent, "stick", {"index": str(index)})
    ET.SubElement(stick, "calibrated").text = "false"
    ET.SubElement(stick, "summary").text = ""
    ET.SubElement(stick, "diagonalRange").text = "65"

    for direction in ("up", "right", "down", "left"):
        action = resolve_special_action(actions[direction], target_platform)
        stickbutton = ET.SubElement(
            stick, "stickbutton", {"index": str(STICK_DIRECTION_INDEX[direction])}
        )
        _append_action_slots(ET.SubElement(stickbutton, "slots"), action)


def _add_dpad(parent: ET.Element, actions: dict[str, ActionBinding], *, target_platform: str) -> None:
    dpad = ET.SubElement(parent, "dpad", {"index": "1"})
    for direction in ("up", "down", "left", "right"):
        action = resolve_special_action(actions[direction], target_platform)
        button = ET.SubElement(dpad, "dpadbutton", {"index": str(DPAD_DIRECTION_INDEX[direction])})
        _append_action_slots(ET.SubElement(button, "slots"), action)


def _add_trigger(parent: ET.Element, index: int, binding: ActionBinding, *, target_platform: str) -> None:
    action = resolve_special_action(binding, target_platform)
    trigger = ET.SubElement(parent, "trigger", {"index": str(index)})
    ET.SubElement(trigger, "deadZone").text = "2000"
    ET.SubElement(trigger, "center_value").text = "0"
    ET.SubElement(trigger, "min_value").text = "-32767"
    ET.SubElement(trigger, "max_value").text = "32767"
    ET.SubElement(trigger, "throttle").text = "positivehalf"
    triggerbutton = ET.SubElement(trigger, "triggerbutton", {"index": "2"})
    _append_action_slots(ET.SubElement(triggerbutton, "slots"), action)


def _add_button(parent: ET.Element, index: int, binding: ActionBinding, *, target_platform: str) -> None:
    action = resolve_special_action(binding, target_platform)
    button = ET.SubElement(parent, "button", {"index": str(index)})
    _append_action_slots(ET.SubElement(button, "slots"), action)


def _append_action_slots(slots: ET.Element, action: ActionBinding) -> None:
    if action.type == "scroll":
        button_name = "wheel_up" if (action.delta_y or 0) > 0 else "wheel_down"
        slot = ET.SubElement(slots, "slot")
        ET.SubElement(slot, "code").text = str(MOUSE_BUTTON_MAP[button_name])
        ET.SubElement(slot, "mode").text = "mousebutton"
        return

    if action.type in {"mouse_button_tap", "mouse_button_hold"}:
        slot = ET.SubElement(slots, "slot")
        ET.SubElement(slot, "code").text = str(MOUSE_BUTTON_MAP[action.mouse_button or "left"])
        ET.SubElement(slot, "mode").text = "mousebutton"
        return

    for key_name in action_keys(action):
        slot = ET.SubElement(slots, "slot")
        ET.SubElement(slot, "code").text = qt_keycode_for_name(key_name)
        ET.SubElement(slot, "mode").text = "keyboard"


def action_keys(action: ActionBinding) -> list[str]:
    if action.keys:
        return action.keys
    if action.key:
        return [action.key]
    raise ValueError(f"Action {action.label!r} does not contain a key binding")


def resolve_special_action(action: ActionBinding, target_platform: str) -> ActionBinding:
    if action.type != "special_tap":
        return action

    if action.special == "system_menu":
        if target_platform == "darwin":
            return ActionBinding(
                type="key_combo_tap",
                label=action.label,
                keys=["command", "space"],
            )
        return ActionBinding(type="key_tap", label=action.label, keys=["meta"])

    raise ValueError(f"Unsupported special action {action.special!r}")


def qt_keycode_for_name(key_name: str) -> str:
    try:
        return QT_KEY_MAP[key_name]
    except KeyError as exc:
        raise ValueError(f"Unsupported Qt key {key_name!r}") from exc


def mac_keycodes_for_action(action: ActionBinding) -> list[int]:
    resolved = resolve_special_action(action, "darwin")
    return [mac_keycode_for_name(key_name) for key_name in action_keys(resolved)]


def mac_keycode_for_name(key_name: str) -> int:
    try:
        return MAC_KEYCODE_MAP[key_name]
    except KeyError as exc:
        raise ValueError(f"Unsupported macOS key {key_name!r}") from exc
