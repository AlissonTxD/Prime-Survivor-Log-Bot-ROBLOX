"""ViewModel that monitors the in-game log and sends Discord alerts."""

import re
import threading
import traceback
from pathlib import Path
from time import monotonic

from src.core.config.config_controller import ConfigController
from src.core.models.discord_model import DiscordModel
from src.core.models.image_model import ImageModel
from src.core.models.ocr_model import OcrModel
from src.core.models.validation_model import ValidationModel
from src.core.services.ctypes_services import CtypesServices

# Time from the start of one check to the start of the next
CHECK_INTERVAL_SECONDS = 7

LOG_KEY = "l"
LOG_CLOSE_DELAY_SECONDS = 1
LOG_LOAD_DELAY_SECONDS = 3

FOOD_INTERVAL_SECONDS = 10 * 60
FOOD_KEYS = ("zero", "nine")
FOOD_KEY_DELAY_SECONDS = 1

# Time without new events before the alert level goes back to zero
ALERT_RESET_SECONDS = 10 * 60
HERE_THRESHOLD = 3
EVERYONE_THRESHOLD = 5

# Resolved from this file, so it also works inside the PyInstaller executable
ALARM_PATH = Path(__file__).resolve().parents[2] / "assets" / "alarm.wav"
EVENT_PATTERN = re.compile(
    r"Day (\d+), (\d{2}:\d{2}:\d{2}): (.*)", flags=re.IGNORECASE
)


class LogBotViewModel:
    """Run the log monitoring loop in a background thread."""

    def __init__(self, check_interval: float = CHECK_INTERVAL_SECONDS):
        """
        Args:
            check_interval: Seconds per cycle, including log refresh and OCR.
        """
        self.__load_models()
        self.ctypes_service = CtypesServices()

        self.check_interval = check_interval
        self.event_counter = 0
        self.last_event_time = 0.0
        self.events: set[str] = set()
        self.testmode = False

        self.stop_event = threading.Event()
        self.log_bot_thread = None
        self.food_thread = None
        # Stops both threads from sending keys at the same time
        self.input_lock = threading.Lock()

    def start_log_bot(self, cutcoords, api, identifier, test_mode: bool = False):
        """Start monitoring, unless it is already running."""
        running = self.log_bot_thread and self.log_bot_thread.is_alive()
        if running and not self.stop_event.is_set():
            return

        self.testmode = test_mode

        # A new event per run, so an old thread can never be revived
        self.stop_event = threading.Event()
        self.log_bot_thread = threading.Thread(
            target=self.run,
            args=(cutcoords, api, identifier, self.stop_event),
            daemon=True,
        )
        self.food_thread = threading.Thread(
            target=self.__feed_loop, args=(self.stop_event,), daemon=True
        )
        self.log_bot_thread.start()
        self.food_thread.start()

    def stop_log_bot(self):
        """Stop monitoring and clear the alert state."""
        print("Stopping Log Bot...")
        self.stop_event.set()

        for thread in (self.log_bot_thread, self.food_thread):
            if thread is not None:
                thread.join(timeout=2)
        self.log_bot_thread = None
        self.food_thread = None

        self.ctypes_service.stop_sound()
        self.event_counter = 0
        self.events.clear()

    def run(self, coords, webhook, identifier, stop_event):
        """Check the log every cycle until stop_event is set."""
        self.discord = DiscordModel(webhook)
        self.discord.config_webhook_profile()

        while not stop_event.is_set():
            cycle_start = monotonic()

            try:
                self.__check_log(coords, identifier, stop_event)
            except Exception:
                # Keep monitoring even if one cycle fails
                traceback.print_exc()

            elapsed = monotonic() - cycle_start
            stop_event.wait(max(0, self.check_interval - elapsed))

        print("Log Bot stopped.")

    def __check_log(self, coords, identifier, stop_event):
        """Run one cycle: refresh, read, validate and notify."""
        with self.input_lock:
            if not self.__refresh_log(stop_event):
                return

        self.image.generate_image_from_coords(coords)
        text = self.ocr.read_img_ocr()

        # Stop may have been pressed while the OCR was running
        if stop_event.is_set():
            return

        self.__reset_alert_level_if_quiet()

        if self.testmode:
            self.__notify(text, identifier)
        elif not self.validation.validate_log(text):
            print("Invalid log")
        elif not self.__register_new_event(text):
            print("Valid log, but not new")
        else:
            self.__notify(text, identifier)

    def __refresh_log(self, stop_event) -> bool:
        """
        Close and reopen the log.

        Returns:
            False if Stop was pressed during the refresh.
        """
        self.ctypes_service.press(LOG_KEY, hold=0.1)
        if stop_event.wait(LOG_CLOSE_DELAY_SECONDS):
            return False

        self.ctypes_service.press(LOG_KEY, hold=0.1)
        return not stop_event.wait(LOG_LOAD_DELAY_SECONDS)

    def __register_new_event(self, text) -> bool:
        """Store the event and return True if it was not seen before."""
        match = EVENT_PATTERN.match(text)
        if not match:
            return False

        event_id = f"{match.group(1)} {match.group(2)}"
        if event_id in self.events:
            return False

        self.events.add(event_id)
        print(f"New event: {event_id}")
        return True

    def __notify(self, text, identifier):
        """Send the event to Discord, escalating as events pile up."""
        # Count of earlier events since the last quiet period
        level = self.event_counter
        self.event_counter += 1
        self.last_event_time = monotonic()

        if level >= EVERYONE_THRESHOLD:
            self.__play_alarm()
            text = f"@everyone {text}"
        elif level >= HERE_THRESHOLD:
            text = f"@here {text}"

        if self.testmode:
            text = f"[TEST {self.event_counter}] {text}"

        self.discord.send_msg(text, identifier)

    def __play_alarm(self):
        """Play the alarm without blocking the Discord message if it fails."""
        try:
            self.ctypes_service.play_sound(ALARM_PATH)
        except (OSError, RuntimeError):
            traceback.print_exc()

    def __feed_loop(self, stop_event):
        """Press the food keys periodically until stop_event is set."""
        while not stop_event.wait(FOOD_INTERVAL_SECONDS):
            try:
                self.__feed(stop_event)
            except Exception:  # noqa: BLE001
                traceback.print_exc()

    def __feed(self, stop_event):
        """Press each food key once."""
        with self.input_lock:
            for key in FOOD_KEYS:
                if stop_event.is_set():
                    return
                self.ctypes_service.press(key, hold=0.1)
                stop_event.wait(FOOD_KEY_DELAY_SECONDS)

    def __reset_alert_level_if_quiet(self):
        """Reset the alert level after a period without new events."""
        if monotonic() - self.last_event_time >= ALERT_RESET_SECONDS:
            self.event_counter = 0

    def __load_models(self):
        self.config = ConfigController()
        self.image = ImageModel()
        self.ocr = OcrModel()
        self.validation = ValidationModel()