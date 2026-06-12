"""
ocr.py - Módulo de reconhecimento óptico de caracteres (OCR).
Responsável por capturar a região do nome do alvo e interpretar o texto.
"""

import logging
from typing import Optional

import cv2
import numpy as np
import pyautogui
import pytesseract
from PIL import Image

logger = logging.getLogger("pw_bot.ocr")


class OCREngine:
    """
    Captura uma região da tela, pré-processa a imagem e executa OCR
    para extrair o nome do alvo selecionado.
    """

    def __init__(self, tesseract_cmd: Optional[str] = None) -> None:
        pytesseract.pytesseract.tesseract_cmd = r"D:\Tesseract-OCR\tesseract.exe"
        self._ocr_config = "--psm 7 -l eng"

    def capture_region(self, region: dict) -> Optional[np.ndarray]:
        """
        Captura a região especificada e retorna como array NumPy BGR.
        region: {"x": int, "y": int, "width": int, "height": int}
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
            # PIL → NumPy → BGR
            frame = np.array(screenshot)
            frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
            return frame
        except Exception as e:
            logger.error(f"Erro ao capturar região: {e}")
            return None

    def preprocess(self, image: np.ndarray) -> np.ndarray:
        """
        Pré-processa a imagem para maximizar a precisão do OCR.
        Passos:
          1. Converter para escala de cinza
          2. Redimensionar 2× (melhora OCR em textos pequenos)
          3. Gaussian blur leve (remove ruído)
          4. Threshold adaptativo (binariza texto)
          5. Dilatação suave (espessa as letras)
        """
        # 1. Escala de cinza
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

        # 2. Redimensionar 2×
        h, w = gray.shape
        resized = cv2.resize(gray, (w * 2, h * 2), interpolation=cv2.INTER_CUBIC)

        # 3. Blur suave para reduzir ruído
        blurred = cv2.GaussianBlur(resized, (3, 3), 0)

        # 4. Threshold adaptativo — lida bem com fundos variados
        thresh = cv2.adaptiveThreshold(
            blurred, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY_INV,
            11, 2,
        )

        # 5. Dilatação mínima para tornar letras mais grossas
        kernel = np.ones((2, 2), np.uint8)
        dilated = cv2.dilate(thresh, kernel, iterations=1)

        return dilated

    def read_text(self, region: dict) -> str:
        """
        Captura a região, pré-processa e executa OCR.
        Retorna a string encontrada (stripped) ou "" em caso de falha.
        """
        frame = self.capture_region(region)
        if frame is None:
            return ""

        try:
            processed = self.preprocess(frame)
            # Converte de volta para PIL para o pytesseract
            pil_image = Image.fromarray(processed)
            raw_text: str = pytesseract.image_to_string(pil_image, config=self._ocr_config)
            return raw_text.strip()
        except pytesseract.TesseractNotFoundError:
            logger.error(
                "Tesseract não encontrado. Instale-o e configure o caminho no config."
            )
            return ""
        except Exception as e:
            logger.error(f"Erro no OCR: {e}")
            return ""

    def read_text_from_frame(self, frame: np.ndarray) -> str:
        """
        Executa OCR diretamente em um frame já capturado.
        Útil para captura de monstro selecionado (preview na UI).
        """
        try:
            processed = self.preprocess(frame)
            pil_image = Image.fromarray(processed)
            raw_text: str = pytesseract.image_to_string(pil_image, config=self._ocr_config)
            return raw_text.strip()
        except Exception as e:
            logger.error(f"Erro no OCR (frame): {e}")
            return ""

    def normalize_name(self, name: str) -> str:
        """
        Normaliza o nome lido pelo OCR para comparação com a lista.
        Remove caracteres estranhos, espaços duplos, etc.
        """
        # Remove caracteres não alfanuméricos, espaços, acentos comuns
        import re
        cleaned = re.sub(r"[^\w\sÀ-ÿ]", "", name)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        return cleaned.lower()
