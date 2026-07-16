"""
hp_detector.py - Detecção visual da barra de HP do alvo.
Analisa pixels de cor da região configurada para determinar se o alvo está vivo.
"""

import logging
from typing import Optional

import cv2
import numpy as np
import pyautogui

logger = logging.getLogger("pw_bot.hp_detector")


class HPDetector:
    """
    Monitora a barra de HP do alvo capturando continuamente
    a região configurada e analisando pixels coloridos.

    Estratégia:
    - Converte a imagem para HSV
    - Conta pixels dentro do range de cor da barra de HP
    - Considera morto quando pixel_count ≈ 0 por N ciclos consecutivos
    """

    def __init__(self, config) -> None:
        self._cfg = config
        # Contador de ciclos consecutivos sem HP detectado
        self._zero_cycles: int = 0
        # Pixel count da última leitura
        self._last_pixel_count: int = 0

    def _get_hp_pixels(self, region: dict) -> int:
        """
        Captura a região da barra de HP e conta pixels dentro
        da faixa de cor configurada (HSV).
        Retorna o número de pixels encontrados.
        """
        try:
            screenshot = pyautogui.screenshot(
                region=(
                    region["x"],
                    region["y"],
                    region["width"],
                    region["height"],
                )
            )
            frame = np.array(screenshot)
            frame_bgr = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
            frame_hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)

            lower = np.array(self._cfg.get("hp_color_lower", [0, 120, 70]), dtype=np.uint8)
            upper = np.array(self._cfg.get("hp_color_upper", [10, 255, 255]), dtype=np.uint8)
            mask = cv2.inRange(frame_hsv, lower, upper)

            # Faixa secundária opcional — necessária para o VERMELHO, que dá a
            # volta no matiz HSV (fica tanto perto de 0 quanto perto de 180).
            lower2 = self._cfg.get("hp_color_lower2")
            upper2 = self._cfg.get("hp_color_upper2")
            if lower2 is not None and upper2 is not None:
                mask2 = cv2.inRange(
                    frame_hsv,
                    np.array(lower2, dtype=np.uint8),
                    np.array(upper2, dtype=np.uint8),
                )
                mask = cv2.bitwise_or(mask, mask2)

            pixel_count = int(cv2.countNonZero(mask))
            return pixel_count

        except Exception as e:
            logger.error(f"Erro ao capturar HP: {e}")
            return -1  # -1 indica erro de captura

    def reset(self) -> None:
        """Reinicia o contador de ciclos zero (novo alvo)."""
        self._zero_cycles = 0
        self._last_pixel_count = 0

    def check_alive(self, region: dict) -> tuple[bool, int]:
        """
        Verifica se o alvo ainda está vivo com base na barra de HP.

        Retorna:
            (alive: bool, pixel_count: int)
            alive=True  → alvo ainda vivo
            alive=False → alvo morto (pixels zero por N ciclos)
        """
        dead_cycles_needed: int = self._cfg.get("hp_dead_cycles", 5)
        pixel_count = self._get_hp_pixels(region)

        if pixel_count < 0:
            # Erro de captura: assume vivo para não interromper indevidamente
            return True, 0

        self._last_pixel_count = pixel_count

        if pixel_count <= 2:
            # Barra vazia ou quase vazia
            self._zero_cycles += 1
        else:
            # Barra com HP → reseta contador
            self._zero_cycles = 0

        if self._zero_cycles >= dead_cycles_needed:
            return False, pixel_count

        return True, pixel_count

    def get_hp_percentage_estimate(self, region: dict, max_pixels: Optional[int] = None) -> float:
        """
        Estima percentual de HP baseado nos pixels atuais vs máximo.
        Se max_pixels não for fornecido, usa a primeira leitura como referência.
        Retorna valor entre 0.0 e 1.0.
        """
        current = self._get_hp_pixels(region)
        if current <= 0 or max_pixels is None or max_pixels <= 0:
            return 1.0
        return min(1.0, current / max_pixels)

    def capture_preview(self, region: dict) -> Optional[np.ndarray]:
        """
        Captura a região da barra de HP e retorna como BGR para exibição.
        Útil para debug visual.
        """
        try:
            screenshot = pyautogui.screenshot(
                region=(
                    region["x"],
                    region["y"],
                    region["width"],
                    region["height"],
                )
            )
            frame = np.array(screenshot)
            return cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
        except Exception as e:
            logger.error(f"Erro ao capturar preview HP: {e}")
            return None
