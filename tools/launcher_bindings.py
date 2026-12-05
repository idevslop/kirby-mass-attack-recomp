#!/usr/bin/env python3
"""NDS control bindings shared by the launcher UI and its remap dialog.

The runner accepts exactly twelve comma-separated integers in the order
Up, Down, Left, Right, A, B, X, Y, L, R, Start, Select. Keyboard rows are
SDL scancodes; gamepad rows are button+1 encodings or signed-axis codes
100..111. This module keeps parsing, formatting and the friendly names in
one place so the GUI never has to expose raw numbers.
"""

from __future__ import annotations

BUTTONS = (
    "Up",
    "Down",
    "Left",
    "Right",
    "A",
    "B",
    "X",
    "Y",
    "L",
    "R",
    "Start",
    "Select",
)

# Kirby Mass Attack is touch-screen controlled in normal play. The game only
# reads Start (pause) and L/R (sub-games); A+B+X+Y+L+R is the boot-time reset.
# The runner still consumes all twelve bindings, but the remap UI only exposes
# the three buttons that do something.
REMAP_INDICES = (8, 9, 10)

DEFAULT_KEYBOARD = (82, 81, 80, 79, 29, 27, 22, 4, 20, 26, 40, 42)
DEFAULT_PAD = (12, 13, 14, 15, 1, 2, 3, 4, 10, 11, 7, 5)


def _parse(text: str, default: tuple[int, ...], gamepad: bool) -> tuple[int, ...]:
    text = text.strip()
    if not text:
        return default
    parts = [part.strip() for part in text.split(",")]
    if len(parts) != len(BUTTONS):
        raise ValueError(f"expected {len(BUTTONS)} bindings")
    values = []
    for part in parts:
        try:
            value = int(part, 10)
        except ValueError as error:
            raise ValueError(f"not a number: {part!r}") from error
        if gamepad:
            valid = 0 <= value <= 26 or 100 <= value <= 111
        else:
            valid = 0 <= value < 512
        if not valid:
            raise ValueError(f"binding out of range: {value}")
        values.append(value)
    return tuple(values)


def parse_keyboard(text: str) -> tuple[int, ...]:
    return _parse(text, DEFAULT_KEYBOARD, gamepad=False)


def parse_pad(text: str) -> tuple[int, ...]:
    return _parse(text, DEFAULT_PAD, gamepad=True)


def format_bindings(values: tuple[int, ...] | list[int]) -> str:
    if len(values) != len(BUTTONS):
        raise ValueError(f"expected {len(BUTTONS)} bindings")
    return ",".join(str(int(value)) for value in values)


def save_text(values: tuple[int, ...], default: tuple[int, ...]) -> str:
    """Use an empty string for the default layout, matching the presets."""
    return "" if tuple(values) == tuple(default) else format_bindings(values)


def assign_binding(
    values: tuple[int, ...] | list[int], index: int, code: int
) -> tuple[int, ...]:
    """Bind one action, swapping with any other action that owns ``code``."""
    result = list(values)
    if not 0 <= index < len(result):
        raise IndexError(index)
    old = result[index]
    if code:
        for other, value in enumerate(result):
            if other != index and value == code:
                result[other] = old
                break
    result[index] = code
    return tuple(result)


def assign_remap_binding(
    values: tuple[int, ...] | list[int], index: int, code: int
) -> tuple[int, ...]:
    """Bind a visible action, swapping only with other visible actions.

    The launcher hides the unused D-pad/face/Select bindings. Assigning a key
    that one of those hidden actions already uses must not silently move the
    hidden binding (the boot-time reset combo still depends on A/B/X/Y).
    """
    result = list(values)
    if not 0 <= index < len(result):
        raise IndexError(index)
    old = result[index]
    if code:
        for other in REMAP_INDICES:
            if other != index and result[other] == code:
                result[other] = old
                break
    result[index] = code
    return tuple(result)


# SDL scancodes. These are physical key positions, which is what the runner
# stores, not the layout-dependent characters Tk reports in ``keysym``.
KEYBOARD_NAMES: dict[int, str] = {
    0: "Unbound",
    40: "Enter",
    41: "Esc",
    42: "Backspace",
    43: "Tab",
    44: "Space",
    45: "-",
    46: "=",
    47: "[",
    48: "]",
    49: "\\",
    50: "#",
    51: ";",
    52: "'",
    53: "`",
    54: ",",
    55: ".",
    56: "/",
    57: "Caps Lock",
    70: "Print Screen",
    71: "Scroll Lock",
    72: "Pause",
    73: "Insert",
    74: "Home",
    75: "Page Up",
    76: "Delete",
    77: "End",
    78: "Page Down",
    79: "Right",
    80: "Left",
    81: "Down",
    82: "Up",
    83: "Num Lock",
    84: "Num /",
    85: "Num *",
    86: "Num -",
    87: "Num +",
    88: "Num Enter",
    89: "Num 1",
    90: "Num 2",
    91: "Num 3",
    92: "Num 4",
    93: "Num 5",
    94: "Num 6",
    95: "Num 7",
    96: "Num 8",
    97: "Num 9",
    98: "Num 0",
    99: "Num .",
    100: "Non-US \\",
    101: "Menu",
    102: "Power",
    103: "Num =",
    116: "Execute",
    117: "Help",
    118: "Menu",
    119: "Select",
    120: "Stop",
    121: "Again",
    122: "Undo",
    123: "Cut",
    124: "Copy",
    125: "Paste",
    126: "Find",
    127: "Mute",
    128: "Volume Up",
    129: "Volume Down",
    133: "Num ,",
    224: "Left Ctrl",
    225: "Left Shift",
    226: "Left Alt",
    227: "Left GUI",
    228: "Right Ctrl",
    229: "Right Shift",
    230: "Right Alt",
    231: "Right GUI",
}

for _offset, _letter in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
    KEYBOARD_NAMES[4 + _offset] = _letter
for _offset, _digit in enumerate("123456789"):
    KEYBOARD_NAMES[30 + _offset] = _digit
KEYBOARD_NAMES[39] = "0"
for _number in range(1, 13):
    KEYBOARD_NAMES[57 + _number] = f"F{_number}"
for _number in range(13, 25):
    KEYBOARD_NAMES[91 + _number] = f"F{_number}"


KEYSYM_TO_SCANCODE: dict[str, int] = {
    "Return": 40,
    "KP_Enter": 88,
    "Escape": 41,
    "BackSpace": 42,
    "Tab": 43,
    "space": 44,
    "minus": 45,
    "equal": 46,
    "bracketleft": 47,
    "bracketright": 48,
    "backslash": 49,
    "semicolon": 51,
    "apostrophe": 52,
    "grave": 53,
    "comma": 54,
    "period": 55,
    "slash": 56,
    "Caps_Lock": 57,
    "Insert": 73,
    "Home": 74,
    "Prior": 75,
    "Delete": 76,
    "End": 77,
    "Next": 78,
    "Right": 79,
    "Left": 80,
    "Down": 81,
    "Up": 82,
    "Num_Lock": 83,
    "KP_Divide": 84,
    "KP_Multiply": 85,
    "KP_Subtract": 86,
    "KP_Add": 87,
    "KP_Decimal": 99,
    "KP_Separator": 133,
    "KP_Equal": 103,
    "Print": 70,
    "Scroll_Lock": 71,
    "Pause": 72,
    "Menu": 101,
    "Execute": 116,
    "Help": 117,
    "Select": 119,
    "Stop": 120,
    "Again": 121,
    "Undo": 122,
    "Cut": 123,
    "Copy": 124,
    "Paste": 125,
    "Find": 126,
    "Mute": 127,
    "VolumeUp": 128,
    "VolumeDown": 129,
    "Control_L": 224,
    "Shift_L": 225,
    "Alt_L": 226,
    "Super_L": 227,
    "Control_R": 228,
    "Shift_R": 229,
    "Alt_R": 230,
    "Super_R": 231,
    "Hyper_L": 224,
    "Hyper_R": 228,
    "Meta_L": 227,
    "Meta_R": 231,
    # Shifted number-row and punctuation keys map to their physical key.
    "exclam": 30,
    "at": 31,
    "numbersign": 32,
    "dollar": 33,
    "percent": 34,
    "asciicircum": 35,
    "ampersand": 36,
    "asterisk": 37,
    "parenleft": 38,
    "parenright": 39,
    "underscore": 45,
    "plus": 46,
    "braceleft": 47,
    "braceright": 48,
    "bar": 49,
    "colon": 51,
    "quotedbl": 52,
    "asciitilde": 53,
    "less": 54,
    "greater": 55,
    "question": 56,
}

for _number in range(1, 13):
    KEYSYM_TO_SCANCODE[f"F{_number}"] = 57 + _number
for _number in range(13, 25):
    KEYSYM_TO_SCANCODE[f"F{_number}"] = 91 + _number
for _number in range(1, 10):
    KEYSYM_TO_SCANCODE[f"KP_{_number}"] = 88 + _number
KEYSYM_TO_SCANCODE["KP_0"] = 98


def key_to_scancode(keysym: str) -> int | None:
    """Translate a Tk keysym into an SDL scancode, if it is representable."""
    if not keysym:
        return None
    if len(keysym) == 1:
        character = keysym.lower()
        if "a" <= character <= "z":
            return 4 + ord(character) - ord("a")
        if "0" <= character <= "9":
            return 30 + (int(character) - 1) % 10
    if keysym in KEYSYM_TO_SCANCODE:
        return KEYSYM_TO_SCANCODE[keysym]
    return None


def keyboard_name(code: int) -> str:
    return KEYBOARD_NAMES.get(code, f"Key {code}")


PAD_NAMES: dict[int, str] = {
    0: "Unbound",
    1: "A",
    2: "B",
    3: "X",
    4: "Y",
    5: "Back",
    6: "Guide",
    7: "Start",
    8: "Left Stick",
    9: "Right Stick",
    10: "LB",
    11: "RB",
    12: "D-Pad Up",
    13: "D-Pad Down",
    14: "D-Pad Left",
    15: "D-Pad Right",
    100: "Left Stick Left",
    101: "Left Stick Right",
    102: "Left Stick Up",
    103: "Left Stick Down",
    104: "Right Stick Left",
    105: "Right Stick Right",
    106: "Right Stick Up",
    107: "Right Stick Down",
    108: "LT (n/a)",
    109: "Left Trigger",
    110: "RT (n/a)",
    111: "Right Trigger",
}
for _code in range(16, 27):
    PAD_NAMES[_code] = f"Misc {_code - 15}"


def pad_name(code: int) -> str:
    return PAD_NAMES.get(code, f"Pad {code}")
