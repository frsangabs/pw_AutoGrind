"""
bot.py - Lógica principal do bot de grind.
Roda em thread separada para não bloquear a interface.
"""

import logging
import threading
import time
from typing import Callable, Optional

import pyautogui

# A biblioteca 'keyboard' envia teclas de forma mais confiável em jogos
# (usa scancodes de hardware). Importação tolerante a falhas.
try:
    import keyboard as _keyboard
except Exception:  # pragma: no cover
    _keyboard = None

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

        # Contagem regressiva para o usuário focar a janela do JOGO.
        # Sem isso, se o bot for iniciado pelo botão, o foco fica na janela
        # do bot e as teclas (TAB/ataque) não chegam ao jogo.
        start_delay = self._cfg.get("start_delay", 3)
        if start_delay and start_delay > 0:
            for remaining in range(int(start_delay), 0, -1):
                if not self._running:
                    self._status("Parado")
                    return
                self._log(f"⚠️ Clique na janela do JOGO! Iniciando em {remaining}...")
                if self._sleep(1.0):
                    self._status("Parado")
                    return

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
        """Um ciclo completo: (alvo atual?) → TAB → OCR → combate → loot."""

        # 0. Se já houver um alvo VIVO selecionado (ex.: um monstro que começou
        #    a nos atacar e o jogo o auto-selecionou), engaja nele em vez de dar
        #    TAB e correr atrás de outro enquanto apanha.
        if (
            self._cfg.get("prioritize_current_target", True)
            and hp_region
            and self._has_live_target(hp_region)
        ):
            raw_current = self._ocr.read_text(ocr_region)
            if raw_current and self._is_allowed(self._ocr.normalize_name(raw_current)):
                self._log(f"Alvo já ativo (provável atacante): {raw_current.strip()}")
                self._engage(hp_region)
                return

        # 1. Pressiona a tecla de seleção de alvo (TAB por padrão)
        select_key = self._cfg.get("select_target_key", "tab")
        self._press_key(select_key)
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
        attack_interval = self._cfg.get("attack_interval", 1.0)
        # Se a tecla de ataque já for um macro com repetição, basta apertar uma
        # vez. Mantemos a repetição como opção para quem usa uma skill simples.
        repeat_attack = self._cfg.get("repeat_attack", False)

        # Confirma se o alvo estava VIVO logo antes de atacar. Isso permite
        # reconhecer mortes muito rápidas (quando o monstro morre durante o
        # combat_wait, antes do monitor chegar a ver a barra com HP) como
        # "morte" de verdade — senão o loot seria pulado e o bot esperaria
        # o stuck_timeout à toa.
        was_alive = bool(hp_region) and self._has_live_target(hp_region)

        # Primeiro ataque (inicia o macro / dispara a skill)
        self._press_key(attack_key)
        self._log(f"Atacando (tecla: {attack_key})")

        # Aguarda tempo mínimo antes de verificar HP
        if self._sleep(combat_wait):
            return

        # Monitorar HP até morte, estagnação ou timeout
        result = "dead"
        if hp_region:
            # Só passa attack_key adiante se a repetição estiver ligada
            result = self._monitor_until_dead(
                hp_region,
                attack_key if repeat_attack else None,
                assume_was_alive=was_alive,
            )
        else:
            # Sem região HP: fallback por tempo fixo
            self._log("Sem região HP configurada, aguardando combate por 5s...")
            if repeat_attack:
                end = time.time() + 5.0
                while self._running and time.time() < end:
                    self._press_key(attack_key)
                    if self._sleep(attack_interval):
                        return
            else:
                if self._sleep(5.0):
                    return

        if not self._running:
            return

        # Loot — apenas se o alvo realmente morreu
        if result == "dead":
            if self._cfg.get("collect_loot", True):
                self._do_loot()
            else:
                self._log("Coleta de loot DESATIVADA — pulando loot.")
        else:
            # Alvo travado/timeout → o ciclo seguinte dará TAB no próximo monstro
            self._log("Trocando de alvo (sem coletar loot)...")

    def _monitor_until_dead(
        self,
        hp_region: dict,
        attack_key: Optional[str] = None,
        assume_was_alive: bool = False,
    ) -> str:
        """
        Monitora a barra de HP até o alvo morrer, estagnar ou dar timeout,
        re-pressionando a tecla de ataque continuamente.

        O watchdog de "travado" considera PROGRESSO apenas quando o HP CAI
        (a barra encolhe). Pequenas oscilações para cima/ruído não resetam o
        cronômetro — assim, um alvo que não está tomando dano (fora de alcance
        ou alvo errado) é abandonado após stuck_timeout segundos.

        assume_was_alive: se True, considera que o alvo já estava vivo antes do
        ataque. Assim, se a barra já aparecer zerada (morte instantânea), a
        morte é reconhecida mesmo sem o monitor ter visto a barra com HP.

        Robustez contra ruído: o watchdog usa uma MEDIANA das últimas leituras
        (hp_smooth_samples). Assim, um único frame espúrio — número de dano
        flutuante, partícula ou cast bar cobrindo a barra por um instante — não
        "pina" o mínimo num piso inalcançável (bug que fazia o bot abandonar
        alvo vivo por falso "travado").

        Novo alvo automático: no PW, quando o alvo morre a barra dele some; se
        outro monstro já está batendo, o jogo seleciona esse novo alvo sozinho
        e a barra "reenche" de repente. Como o HP de um mesmo monstro nunca
        sobe, um salto grande para cima (após já termos causado dano) só é
        possível porque o alvo anterior morreu — então tratamos como morte e o
        ciclo seguinte engaja o novo atacante (via prioritize_current_target).

        Retorna:
            "dead"    → alvo morreu (ou novo atacante assumiu o alvo)
            "stuck"   → HP não caiu por stuck_timeout (troca de alvo)
            "timeout" → timeout máximo de combate atingido
            "stopped" → bot foi parado durante o monitoramento
        """
        self._hp_detector.reset()
        timeout = self._cfg.get("hp_timeout", 60)
        check_interval = self._cfg.get("hp_check_interval", 0.2)
        stuck_timeout = self._cfg.get("stuck_timeout", 10)
        tolerance = self._cfg.get("hp_change_tolerance", 5)
        attack_interval = self._cfg.get("attack_interval", 1.0)
        empty_pixels = self._cfg.get("target_alive_pixels", 3)
        smooth_samples = max(1, int(self._cfg.get("hp_smooth_samples", 3)))
        refill_jump = self._cfg.get("hp_refill_jump", 25)
        started = time.time()
        # Se já sabíamos que o alvo estava vivo, consideramos o HP "já visto":
        # assim uma morte instantânea (barra some antes da 1ª leitura) ainda
        # é reconhecida como morte.
        hp_detected_once = assume_was_alive

        # Janela de leituras recentes para a mediana (rejeita outliers de 1 frame).
        recent: list[int] = []
        # Watchdog: menor HP já visto (= mais dano) e maior HP já visto (barra
        # cheia do alvo atual). Progresso só quando o HP atinge um novo mínimo.
        min_pixels: Optional[int] = None
        peak_pixels = 0
        last_progress_time = time.time()
        last_attack = time.time()
        last_debug = time.time()

        self._log("Monitorando HP do alvo...")

        while self._running:
            elapsed = time.time() - started

            if elapsed >= timeout:
                self._log(
                    f"Timeout de {timeout:.0f}s (pico={peak_pixels}, min={min_pixels}). "
                    "Alvo considerado travado."
                )
                return "timeout"

            # Re-pressiona a tecla de ataque periodicamente
            if attack_key and (time.time() - last_attack) >= attack_interval:
                self._press_key(attack_key)
                last_attack = time.time()

            alive, pixel_count = self._hp_detector.check_alive(hp_region)

            # Mediana das últimas leituras: imune a uma única leitura espúria.
            recent.append(pixel_count)
            if len(recent) > smooth_samples:
                recent.pop(0)
            smooth = int(sorted(recent)[len(recent) // 2])

            # Diagnóstico: mostra o HP lido a cada ~3s para depurar detecção.
            if self._cfg.get("hp_debug", True) and (time.time() - last_debug) >= 3.0:
                self._log(
                    f"[HP] atual={pixel_count} suav={smooth} "
                    f"min={min_pixels} pico={peak_pixels}"
                )
                last_debug = time.time()

            if smooth > empty_pixels:
                hp_detected_once = True
                if smooth > peak_pixels:
                    peak_pixels = smooth

                # Novo alvo auto-selecionado: já causamos dano real (min bem
                # abaixo do pico) e a barra saltou de volta para cima → o alvo
                # anterior morreu e o jogo assumiu outro atacante.
                damaged = (
                    min_pixels is not None
                    and min_pixels <= (peak_pixels - refill_jump)
                )
                if damaged and smooth >= (min_pixels + refill_jump):
                    self._log("Alvo morto (novo atacante já selecionado pelo jogo).")
                    return "dead"

                # Progresso = HP atingiu novo mínimo (barra encolheu).
                if min_pixels is None or smooth < (min_pixels - tolerance):
                    min_pixels = smooth
                    last_progress_time = time.time()

            # Sem progresso por stuck_timeout → alvo inalcançável/errado/sem HP
            if (time.time() - last_progress_time) >= stuck_timeout:
                if peak_pixels <= empty_pixels:
                    # Nunca vimos HP: região/cor da barra provavelmente erradas.
                    self._log(
                        f"HP NUNCA detectado em {stuck_timeout:.0f}s (pico={peak_pixels}). "
                        "Verifique a Região HP e a faixa de cor da barra do alvo."
                    )
                else:
                    self._log(
                        f"HP sem cair por {stuck_timeout:.0f}s "
                        f"(pico={peak_pixels}, min={min_pixels}) — trocando de alvo."
                    )
                return "stuck"

            # Morte normal: a barra sumiu (alvo morreu e nada reassumiu o alvo).
            if hp_detected_once and not alive:
                self._log("Alvo morto!")
                return "dead"

            if self._sleep(check_interval):
                return "stopped"  # Bot parado

        return "stopped"

    def _do_loot(self) -> None:
        """Executa as tentativas de loot após a morte do monstro."""
        loot_key = self._cfg.get("loot_key", "F")
        attempts = self._cfg.get("loot_attempts", 5)
        loot_interval = self._cfg.get("loot_interval", 0.7)
        initial_delay = self._cfg.get("loot_initial_delay", 0.6)

        # Espera o loot cair no chão antes de tentar coletar
        if initial_delay > 0:
            self._log(f"Aguardando {initial_delay:.1f}s para o loot cair...")
            if self._sleep(initial_delay):
                return

        self._log(
            f"Executando loot ({attempts} tentativas, tecla: {loot_key}, "
            f"intervalo: {loot_interval:.1f}s)"
        )

        for i in range(attempts):
            if not self._running:
                return
            self._press_key(loot_key)
            self._log(f"  Loot tentativa {i + 1}/{attempts}")
            if self._sleep(loot_interval):
                return

        self._log("Loot concluído")

    # ──────────────────────────────────────────────
    # Helpers internos
    # ──────────────────────────────────────────────

    def _has_live_target(self, hp_region: dict) -> bool:
        """
        Retorna True se a barra de HP do alvo atual mostra vida — ou seja,
        há um alvo VIVO já selecionado (não um cadáver nem 'nenhum alvo').
        Usado para não dar TAB quando um monstro já está nos atacando.
        """
        try:
            pixels = self._hp_detector._get_hp_pixels(hp_region)
        except Exception:
            return False
        threshold = self._cfg.get("target_alive_pixels", 3)
        return pixels >= threshold

    def _is_allowed(self, normalized_name: str) -> bool:
        """Verifica se o nome normalizado está na lista de monstros permitidos."""
        monsters: list[str] = self._cfg.monsters
        for monster in monsters:
            if self._ocr.normalize_name(monster) in normalized_name or \
               normalized_name in self._ocr.normalize_name(monster):
                return True
        return False

    def _press_key(self, key: str) -> None:
        """
        Envia um pressionamento de tecla de forma compatível com jogos.

        Estratégia:
          1. Usa a biblioteca 'keyboard' (scancodes de hardware) — funciona
             em muito mais jogos que o pyautogui.
          2. Fallback para pyautogui com keyDown/keyUp + tempo de hold
             (alguns jogos ignoram pressionamentos instantâneos).
        """
        key = (key or "").strip()
        if not key:
            return

        hold = self._cfg.get("key_hold", 0.05)
        use_kb = self._cfg.get("use_keyboard_lib", True)
        low = key.lower()

        # 1) Biblioteca keyboard
        if use_kb and _keyboard is not None:
            try:
                _keyboard.press(low)
                time.sleep(hold)
                _keyboard.release(low)
                return
            except Exception as e:
                logger.warning(f"'keyboard' falhou para '{key}', usando pyautogui: {e}")

        # 2) Fallback: pyautogui com hold explícito
        try:
            pyautogui.keyDown(low)
            time.sleep(hold)
            pyautogui.keyUp(low)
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
