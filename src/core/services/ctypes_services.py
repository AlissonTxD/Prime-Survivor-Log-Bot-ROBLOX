"""Keyboard, mouse and audio control on Windows using only ctypes."""

import ctypes
import time
from ctypes import wintypes
from pathlib import Path

# Pointer-sized unsigned integer (ULONG_PTR in the Windows API)
ULONG_PTR = wintypes.WPARAM


class MOUSEINPUT(ctypes.Structure):
    """Win32 MOUSEINPUT structure."""

    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    """Win32 KEYBDINPUT structure."""

    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class INPUTUNION(ctypes.Union):
    """Union of the input types accepted by SendInput."""

    _fields_ = [
        ("mi", MOUSEINPUT),
        ("ki", KEYBDINPUT),
    ]


class INPUT(ctypes.Structure):
    """Win32 INPUT structure."""

    _fields_ = [
        ("type", wintypes.DWORD),
        ("union", INPUTUNION),
    ]


class CtypesServices:
    """Control the keyboard, mouse and audio playback on Windows."""

    INPUT_MOUSE = 0
    INPUT_KEYBOARD = 1

    MOUSEEVENTF_MOVE = 0x0001
    MOUSEEVENTF_LEFTDOWN = 0x0002
    MOUSEEVENTF_LEFTUP = 0x0004
    MOUSEEVENTF_RIGHTDOWN = 0x0008
    MOUSEEVENTF_RIGHTUP = 0x0010
    MOUSEEVENTF_WHEEL = 0x0800
    MOUSEEVENTF_ABSOLUTE = 0x8000

    WHEEL_DELTA = 120

    KEYEVENTF_EXTENDEDKEY = 0x0001
    KEYEVENTF_KEYUP = 0x0002
    KEYEVENTF_UNICODE = 0x0004
    KEYEVENTF_SCANCODE = 0x0008

    MAPVK_VK_TO_VSC_EX = 4

    SM_CXSCREEN = 0
    SM_CYSCREEN = 1

    SND_ASYNC = 0x0001
    SND_NODEFAULT = 0x0002
    SND_LOOP = 0x0008
    SND_FILENAME = 0x00020000

    DEFAULT_KEYMAP: dict[str, int] = {  # noqa: RUF012
        "tab": 0x09,
        "escape": 0x1B,
        "return": 0x0D,
        "enter": 0x0D,
        "leftcontrol": 0xA2,
        "leftshift": 0xA0,
        "leftalt": 0xA4,
        "rightalt": 0xA5,
        "spacebar": 0x20,
        "hyphen": 0xBD,
        "tilde": 0xC0,
        "backspace": 0x08,
        "zero": 0x30,
        "one": 0x31,
        "two": 0x32,
        "three": 0x33,
        "four": 0x34,
        "five": 0x35,
        "six": 0x36,
        "seven": 0x37,
        "eight": 0x38,
        "nine": 0x39,
        "thumbmousebutton": 0x05,
        "thumbmousebutton2": 0x06,
        **{chr(code).lower(): code for code in range(0x41, 0x5B)},  # a-z
        **{f"f{n}": 0x6F + n for n in range(1, 13)},  # f1-f12
    }

    def __init__(self, keymap: dict[str, int] | None = None) -> None:
        """
        Load the Windows libraries and build the keymap.

        Args:
            keymap: Extra or replacement entries (key name -> virtual-key code).
        """
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.winmm = ctypes.WinDLL("winmm")
        self._declare_signatures()

        self.keymap = dict(self.DEFAULT_KEYMAP)
        if keymap:
            self.keymap.update({k.lower(): v for k, v in keymap.items()})

    def _declare_signatures(self) -> None:
        """Declare argument and return types of the Windows functions used."""
        self.user32.SendInput.argtypes = [
            wintypes.UINT,
            ctypes.POINTER(INPUT),
            ctypes.c_int,
        ]
        self.user32.SendInput.restype = wintypes.UINT

        self.user32.MapVirtualKeyW.argtypes = [wintypes.UINT, wintypes.UINT]
        self.user32.MapVirtualKeyW.restype = wintypes.UINT

        self.user32.GetSystemMetrics.argtypes = [ctypes.c_int]
        self.user32.GetSystemMetrics.restype = ctypes.c_int

        self.user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
        self.user32.SetCursorPos.restype = wintypes.BOOL

        self.winmm.PlaySoundW.argtypes = [
            wintypes.LPCWSTR,
            wintypes.HMODULE,
            wintypes.DWORD,
        ]
        self.winmm.PlaySoundW.restype = wintypes.BOOL

    # ------------------------------------------------------------------ input

    def _send_input(self, inp: INPUT) -> None:
        """
        Send a single input event.

        Raises:
            OSError: If Windows did not accept the event.
        """
        sent = self.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))
        if sent != 1:
            raise ctypes.WinError(ctypes.get_last_error())

    def _send_keyboard(self, vk: int, scan: int, flags: int) -> None:
        """Send a raw keyboard event."""
        ki = KEYBDINPUT(vk, scan, flags, 0, 0)
        self._send_input(INPUT(self.INPUT_KEYBOARD, INPUTUNION(ki=ki)))

    def _send_mouse(self, dx: int, dy: int, flags: int, data: int = 0) -> None:
        """Send a raw mouse event."""
        mi = MOUSEINPUT(dx, dy, data & 0xFFFFFFFF, flags, 0, 0)
        self._send_input(INPUT(self.INPUT_MOUSE, INPUTUNION(mi=mi)))

    # --------------------------------------------------------------- keyboard

    def add_key(self, name: str, vk_code: int) -> None:
        """Add or replace a key in the keymap."""
        self.keymap[name.lower()] = vk_code

    def _send_key(self, key: str, keyup: bool) -> None:
        """Send a key by scan code, which many games require."""
        vk = self.keymap[key.lower()]
        scan = self.user32.MapVirtualKeyW(vk, self.MAPVK_VK_TO_VSC_EX)
        flags = self.KEYEVENTF_KEYUP if keyup else 0

        if not scan:  # no scan code, fall back to the virtual-key code
            self._send_keyboard(vk, 0, flags)
            return

        flags |= self.KEYEVENTF_SCANCODE
        if scan >> 8 == 0xE0:
            flags |= self.KEYEVENTF_EXTENDEDKEY
        self._send_keyboard(0, scan & 0xFF, flags)

    def key_down(self, key: str) -> None:
        """Press a key and keep it held."""
        self._send_key(key, keyup=False)

    def key_up(self, key: str) -> None:
        """Release a key."""
        self._send_key(key, keyup=True)

    def press(self, key: str, hold: float = 0.02) -> None:
        """
        Press and release a key.

        Args:
            key: Key name from the keymap.
            hold: Seconds to keep the key held.
        """
        self.combo(key, hold=hold)

    def combo(self, *keys: str, hold: float = 0.02) -> None:
        """
        Press several keys together and release them in reverse order.

        Args:
            keys: Key names from the keymap.
            hold: Seconds to keep the keys held.
        """
        pressed: list[str] = []
        try:
            for key in keys:
                self.key_down(key)
                pressed.append(key)
            time.sleep(hold)
        finally:
            for key in reversed(pressed):
                self.key_up(key)

    def _type_unicode(self, char: str) -> None:
        """Type any character, regardless of the keyboard layout."""
        data = char.encode("utf-16-le")
        for i in range(0, len(data), 2):
            unit = int.from_bytes(data[i : i + 2], "little")
            self._send_keyboard(0, unit, self.KEYEVENTF_UNICODE)
            self._send_keyboard(
                0, unit, self.KEYEVENTF_UNICODE | self.KEYEVENTF_KEYUP
            )

    def write_text(self, text: str, interval: float = 0.02) -> None:
        """
        Type a text, one character at a time.

        ASCII letters, digits and spaces are sent as key presses (with Shift
        for uppercase, assuming Caps Lock is off). Other characters, such as
        accents and punctuation, are sent as Unicode.

        Args:
            text: Text to type.
            interval: Seconds to wait between characters.
        """
        digits = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]

        for ch in text:
            if ch == " ":
                self.press("spacebar")
            elif ch == "\n":
                self.press("enter")
            elif ch == "\t":
                self.press("tab")
            elif ch.isascii() and ch.isdigit():
                self.press(digits[int(ch)])
            elif ch.isascii() and ch.isalpha():
                if ch.isupper():
                    self.combo("leftshift", ch.lower())
                else:
                    self.press(ch)
            else:
                self._type_unicode(ch)
            time.sleep(interval)

    # ------------------------------------------------------------------ mouse

    def move_mouse_relative(self, dx: int, dy: int, delay: float = 0.5) -> None:
        """Move the mouse relative to its current position."""
        self._send_mouse(dx, dy, self.MOUSEEVENTF_MOVE)
        time.sleep(delay)

    def move_mouse_absolute(self, x: int, y: int, delay: float = 0.5) -> None:
        """Move the mouse to a pixel position on the primary screen."""
        screen_w = self.user32.GetSystemMetrics(self.SM_CXSCREEN) - 1
        screen_h = self.user32.GetSystemMetrics(self.SM_CYSCREEN) - 1

        abs_x = int(x * 65535 / max(screen_w, 1))
        abs_y = int(y * 65535 / max(screen_h, 1))

        self._send_mouse(
            abs_x, abs_y, self.MOUSEEVENTF_MOVE | self.MOUSEEVENTF_ABSOLUTE
        )
        time.sleep(delay)

    def set_cursor_pos(self, x: int, y: int) -> None:
        """Place the cursor at a screen position."""
        self.user32.SetCursorPos(int(x), int(y))

    def left_click(self) -> None:
        """Click the left mouse button."""
        self._send_mouse(0, 0, self.MOUSEEVENTF_LEFTDOWN)
        self._send_mouse(0, 0, self.MOUSEEVENTF_LEFTUP)
        time.sleep(0.1)

    def right_click(self) -> None:
        """Click the right mouse button."""
        self._send_mouse(0, 0, self.MOUSEEVENTF_RIGHTDOWN)
        self._send_mouse(0, 0, self.MOUSEEVENTF_RIGHTUP)
        time.sleep(0.1)

    def scroll_mouse(
        self, direction: str, clicks: int = 1, interval: float = 0.05
    ) -> None:
        """
        Scroll the mouse wheel.

        Args:
            direction: "up" or "down".
            clicks: Number of scroll clicks.
            interval: Seconds to wait between clicks.

        Raises:
            ValueError: If the direction is invalid.
        """
        direction = direction.lower()
        if direction not in ("up", "down"):
            raise ValueError("direction must be 'up' or 'down'")

        delta = self.WHEEL_DELTA if direction == "up" else -self.WHEEL_DELTA

        for _ in range(clicks):
            self._send_mouse(0, 0, self.MOUSEEVENTF_WHEEL, delta)
            time.sleep(interval)

    # ------------------------------------------------------------------ audio

    def play_sound(self, path: str | Path, loop: bool = False) -> None:
        """
        Play a WAV file in the background.

        The sound stops if the program exits.

        Args:
            path: Path to the .wav file.
            loop: Repeat until stop_sound() is called.

        Raises:
            FileNotFoundError: If the file does not exist.
            RuntimeError: If Windows could not play the file.
        """
        sound_path = Path(path).resolve()
        if not sound_path.is_file():
            raise FileNotFoundError(f"Audio file not found: {sound_path}")

        flags = self.SND_FILENAME | self.SND_ASYNC | self.SND_NODEFAULT
        if loop:
            flags |= self.SND_LOOP

        if not self.winmm.PlaySoundW(str(sound_path), None, flags):
            raise RuntimeError(f"Could not play audio file: {sound_path}")

    def stop_sound(self) -> None:
        """Stop the sound started by play_sound()."""
        self.winmm.PlaySoundW(None, None, 0)