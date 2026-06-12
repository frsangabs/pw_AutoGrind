"""
bot.py - Lógica principal do bot de grind.
Roda em thread separada para não bloquear a interface.
"""

import logging
import threading
import time
from typing import Callable, Optional

import pyautogui

from config import Config
from hp_detector import HPDetector
from ocr import OCREngine

logger = logging.getLogger("pw_bot.bot")

# Desativa as verificações de segurança do pyautogui (pausa entre ações)
pyautogui.PAUSE = 0.05
pyautogui.FAILSAFE = True  # Mover mouse para canto superior esquerdo = emergência


class GrindBot:
    """
    Executa o ciclo de grind em uma thread dedicada.
    Comunica-se com a UI através de callbacks thread-safe.
    """

    def __init__(
        self,
        config: Config,
        log_callback: Callable[[str], None],
        status_callback: Callable[[str], None],
    ) -> None:
        self._cfg = config
        self._log = log_callback          # fn(mensagem) → adiciona ao log da UI
        self._status = status_callback    # fn(status) → atualiza label de status
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._ocr = OCREngine()
        self._hp_detector = HPDetector(config)

    # ──────────────────────────────────────────────
    # Controle público
    # ──────────────────────────────────────────────

    def start(self) -> None:
        """Inicia o bot em thread separada."""
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True, name="GrindBotThread")
        self._thread.start()
        self._log("Bot iniciado")
        self._status("Rodando")

    def stop(self) -> None:
        """Sinaliza parada do bot."""
        if not self._running:
            return
        self._running = False
        self._log("Bot parado")
        self._status("Parado")

    def is_running(self) -> bool:
        return self._running

    # ──────────────────────────────────────────────
    # Loop principal
    # ──────────────────────────────────────────────

    def _run_loop(self) -> None:
        """Ciclo principal do bot."""
        ocr_region = self._cfg.ocr_region
        hp_region = self._cfg.hp_region

        if not ocr_region:
            self._log("ERRO: Região OCR não configurada. Configure antes de iniciar.")
            self._running = False
            self._status("Erro")
            return

        if not hp_region:
            self._log("AVISO: Região HP não configurada. Detecção de morte desativada.")

        self._log("Iniciando ciclo de busca...")

        while self._running:
            try:
                self._cycle(ocr_region, hp_region)
            except pyautogui.FailSafeException:
                self._log("FAILSAFE ativado (mouse no canto). Bot parado.")
                self._running = False
                self._status("Parado (FailSafe)")
                break
            except Exception as e:
                logger.exception(f"Erro no ciclo principal: {e}")
                self._log(f"Erro inesperado: {e}")
                self._sleep(1.0)

        self._status("Parado")

    def _cycle(self, ocr_region: dict, hp_region: Optional[dict]) -> None:
        """Um ciclo completo: TAB → OCR → combate → loot."""

        # 1. Pressiona TAB para selecionar próximo alvo
        self._press_key("tab")
        tab_interval = self._cfg.get("tab_interval", 0.3)
        if self._sleep(tab_interval):
            return  # Bot parado durante sleep

        # 2. OCR para ler o nome do alvo
        raw_name = self._ocr.read_text(ocr_region)
        if not raw_name:
            self._log("OCR: nenhum texto encontrado, continuando...")
            return

        normalized = self._ocr.normalize_name(raw_name)

        # 3. Compara com lista de monstros permitidos
        if not self._is_allowed(normalized):
            self._log(f"Monstro ignorado: {raw_name.strip()}")
            return

        # 4. Monstro encontrado → combate
        self._log(f"Monstro encontrado: {raw_name.strip()}")
        self._engage(hp_region)

    def _engage(self, hp_region: Optional[dict]) -> None:
        """Executa a sequência de combate: ataque → monitorar HP → loot."""

        attack_key = self._cfg.get("attack_key", "F1")
        combat_wait = self._cfg.get("combat_wait", 1.0)

        # Pressiona tecla de ataque
        self._press_key(attack_key)
        self._log(f"Atacando (tecla: {attack_key})")

        # Aguarda tempo mínimo antes de verificar HP
        if self._sleep(combat_wait):
            return

        # Monitorar HP até morte ou timeout
        if hp_region:
            self._monitor_until_dead(hp_region)
        else:
            # Sem região HP: espera tempo fixo como fallback
            self._log("Sem região HP configurada, aguardando 5 segundos...")
            self._sleep(5.0)

        if not self._running:
            return

        # Loot
        if self._cfg.get("collect_loot", True):
            self._do_loot()

    def _monitor_until_dead(self, hp_region: dict) -> None:
        """Monitora a barra de HP até o alvo morrer ou timeout."""
        self._hp_detector.reset()
        timeout = self._cfg.get("hp_timeout", 60)
        check_interval = self._cfg.get("hp_check_interval", 0.2)
        started = time.time()
        hp_detected_once = False

        self._log("Monitorando HP do alvo...")

        while self._running:
            elapsed = time.time() - started

            if elapsed >= timeout:
                self._log(f"Timeout de {timeout}s atingido. Alvo considerado travado.")
                return

            alive, pixel_count = self._hp_detector.check_alive(hp_region)

            if pixel_count > 0:
                hp_detected_once = True

            if hp_detected_once and not alive:
                self._log("Alvo morto!")
                return

            if self._sleep(check_interval):
                return  # Bot parado

    def _do_loot(self) -> None:
        """Executa as tentativas de loot após a morte do monstro."""
        loot_key = self._cfg.get("loot_key", "F")
        attempts = self._cfg.get("loot_attempts", 5)

        self._log(f"Executando loot ({attempts} tentativas, tecla: {loot_key})")

        for i in range(attempts):
            if not self._running:
                return
            self._press_key(loot_key)
            self._log(f"  Loot tentativa {i + 1}/{attempts}")
            self._sleep(0.3)

        self._log("Loot concluído")

    # ──────────────────────────────────────────────
    # Helpers internos
    # ──────────────────────────────────────────────

    def _is_allowed(self, normalized_name: str) -> bool:
        """Verifica se o nome normalizado está na lista de monstros permitidos."""
        monsters: list[str] = self._cfg.monsters
        for monster in monsters:
            if self._ocr.normalize_name(monster) in normalized_name or \
               normalized_name in self._ocr.normalize_name(monster):
                return True
        return False

    def _press_key(self, key: str) -> None:
        """Envia pressionamento de tecla via pyautogui."""
        try:
            pyautogui.press(key.lower())
        except Exception as e:
            logger.error(f"Erro ao pressionar tecla '{key}': {e}")

    def _sleep(self, seconds: float) -> bool:
        """
        Dorme por `seconds` em fatias pequenas, verificando se o bot parou.
        Retorna True se o bot foi parado durante o sleep.
        """
        interval = 0.05
        elapsed = 0.0
        while elapsed < seconds and self._running:
            time.sleep(min(interval, seconds - elapsed))
            elapsed += interval
        return not self._running
