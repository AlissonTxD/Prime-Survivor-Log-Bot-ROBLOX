import logging
import re

from .base_model import BaseModel


class ValidationModel(BaseModel):

    def validate_log(self, text):
        try:
            match = re.match(
                r"Day\s+\d+,\s+\d{2}:\d{2}:\d{2}:\s*(.*)",
                text,
                flags=re.IGNORECASE
            )

            if not match:
                logging.warning(  # noqa: LOG015
                    f"Invalid log format: {text}"
                )
                return False

            message = match.group(1).strip()
            message_lower = message.lower()

            # Eventos de dinos que devem ser ignorados
            ignore_words = [
                "baby",
                "juvenile",
                "adolescent",
                "decay",
                "karkinos",
                "kairuku",
                "mantis"
            ]

            # Regra 1: Kill de jogadores
            is_player_kill = bool(re.match(r"^kill\b", message, re.IGNORECASE))

            # Regra 2: Perda de tame
            is_tame_lost = (
                "tame lost" in message_lower
                and "killed by" in message_lower
                and not any(
                    word in message_lower
                    for word in ignore_words
                )
            )

            # Regra 3: Estruturas destruídas
            is_destroyed = (
                "destroyed your" in message_lower
            )

            # Regra 4: Sensor de inimigos
            is_sensor = (
                "triggered" in message_lower
                and "enemy" in message_lower
            )

            if (
                is_player_kill
                or is_tame_lost
                or is_destroyed
                or is_sensor
            ):
                self.log(f"Valid Event: {text}")
                return True

            self.log(f"Ignored Event: {text}")
            return False

        except Exception as e:  # noqa: BLE001
            logging.error(f"Erro validando log: {e}")  # noqa: LOG015
            return False
