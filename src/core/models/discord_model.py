"""Model that sends log alerts to a Discord webhook."""

import base64
import json
import logging
from pathlib import Path

import requests

from .base_model import BaseModel

REQUEST_TIMEOUT_SECONDS = 15
DISCORD_CONTENT_LIMIT = 2000


class DiscordModel(BaseModel):
    """Configure a Discord webhook and send messages through it."""

    def __init__(self, webhook_url):
        super().__init__()
        project_path = Path(__file__).resolve().parents[2]
        self.webhook_url = webhook_url
        self.webhook_name = "Prime Survivor Log Bot"
        self.avatar_path = project_path / "assets" / "log_bot_logo.png"

    def config_webhook_profile(self) -> bool:
        """Set the webhook name and avatar."""
        try:
            image_base64 = base64.b64encode(self.avatar_path.read_bytes()).decode()

            response = requests.patch(
                self.webhook_url,
                json={
                    "name": self.webhook_name,
                    "avatar": f"data:image/png;base64,{image_base64}",
                },
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
            response.raise_for_status()

            self.log("Webhook profile configured.")
            return True

        except (OSError, requests.RequestException) as error:
            logging.error(f"Failed to configure webhook: {error}")  # noqa: LOG015
            return False

    def send_msg(self, text, identifier) -> bool:
        """
        Send the alert text with the log image in a single message.

        If the image cannot be read, the text is still sent.
        """
        content = f"# server: {identifier}: {text}"[:DISCORD_CONTENT_LIMIT]

        try:
            try:
                image = Path(self.main_image_path).read_bytes()
            except OSError as error:
                logging.error(f"Failed to read log image: {error}")  # noqa: LOG015
                image = None

            if image is None:
                response = requests.post(
                    self.webhook_url,
                    json={"content": content},
                    timeout=REQUEST_TIMEOUT_SECONDS,
                )
            else:
                response = requests.post(
                    self.webhook_url,
                    data={"payload_json": json.dumps({"content": content})},
                    files={"files[0]": ("main_image.png", image, "image/png")},
                    timeout=REQUEST_TIMEOUT_SECONDS,
                )
            response.raise_for_status()

            self.log("Message sent to Discord.")
            return True

        except requests.RequestException as error:
            logging.error(f"Failed to send message to Discord: {error}")  # noqa: LOG015
            return False
