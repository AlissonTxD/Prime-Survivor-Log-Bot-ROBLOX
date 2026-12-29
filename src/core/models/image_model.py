"""Model that captures the log area and prepares it for OCR."""

import logging
import os

import cv2
import mss
import numpy as np
from PIL import Image

from .base_model import BaseModel

SCALE = 3  # upscale factor
BLUR_SIGMA = 0.8  # light smoothing of the upscaled edges
PADDING = 20  # white border around the text
OCR_DPI = 300


def _ensure_parent_dir(path: str) -> None:
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)


def preprocess_for_ocr(bgr: np.ndarray) -> np.ndarray:
    """
    Turn light colored text on a dark background into black text on white.

    Args:
        bgr: Screenshot in BGR format.

    Returns:
        Binary image ready for OCR.
    """
    # Brightest channel: keeps white, yellow and red text equally bright
    value = bgr.max(axis=2)

    value = cv2.resize(
        value, None, fx=SCALE, fy=SCALE, interpolation=cv2.INTER_CUBIC
    )
    value = cv2.GaussianBlur(value, (0, 0), BLUR_SIGMA)

    # Inverted Otsu threshold: black text on a white background
    _, binary = cv2.threshold(
        value, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU
    )

    return cv2.copyMakeBorder(
        binary, PADDING, PADDING, PADDING, PADDING, cv2.BORDER_CONSTANT, value=255
    )


class ImageModel(BaseModel):
    """Capture a screen region and save the original and OCR images."""

    def generate_image_from_coords(self, cut_coords):
        """
        Capture the region and save both images.

        Args:
            cut_coords: (left, top, right, bottom) on the primary monitor.
        """
        try:
            left, top, right, bottom = cut_coords
            if right <= left or bottom <= top:
                raise ValueError("Invalid coordinates")

            with mss.mss() as sct:
                monitor = sct.monitors[1]  # primary monitor
                shot = sct.grab(
                    {
                        "left": monitor["left"] + left,
                        "top": monitor["top"] + top,
                        "width": right - left,
                        "height": bottom - top,
                    }
                )

            # mss returns BGRA: drop the alpha channel
            bgr = np.ascontiguousarray(np.array(shot)[:, :, :3])

            _ensure_parent_dir(self.main_image_path)
            Image.fromarray(bgr[:, :, ::-1]).save(self.main_image_path)
            logging.info(f"Original image saved to {self.main_image_path}")  # noqa: LOG015

            processed = preprocess_for_ocr(bgr)
            _ensure_parent_dir(self.subimage_path)
            Image.fromarray(processed).save(self.subimage_path, dpi=(OCR_DPI, OCR_DPI))
            logging.info(f"Processed image saved to {self.subimage_path}")  # noqa: LOG015

        except Exception as e:  # noqa: BLE001
            logging.error(f"Failed to generate image: {e}")  # noqa: LOG015