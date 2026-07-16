"""
config.py - Gerenciamento de configuração persistente via JSON.
Responsável por carregar e salvar todas as configurações do bot.
"""

import json
import os
from typing import Any

CONFIG_FILE = os.path.join(os.path.dirname(__file__), "config.json")

# Valores padrão de configuração
DEFAULT_CONFIG: dict[str, Any] = {
    "monsters": [],
    "attack_key": "F1",
    "loot_key": "F",
    "start_key": "F8",
    "stop_key": "F9",
    "select_target_key": "tab",   # tecla que seleciona o próximo alvo no jogo
    "start_delay": 3,             # segundos de contagem antes de iniciar (focar o jogo)
    "key_hold": 0.05,             # tempo que cada tecla fica pressionada (s)
    "use_keyboard_lib": True,     # usa a lib 'keyboard' (mais confiável em jogos)
    "collect_loot": True,
    "loot_attempts": 5,
    "loot_interval": 0.7,         # intervalo entre cada tentativa de loot (s)
    "loot_initial_delay": 0.6,    # espera após a morte para o loot cair no chão (s)
    "repeat_attack": False,       # se True, re-pressiona o ataque (desligue se a tecla já é macro)
    "prioritize_current_target": True,  # se já houver alvo vivo (atacante), ataca ele antes de dar TAB
    "target_alive_pixels": 3,     # nº mínimo de pixels de HP para considerar "alvo vivo selecionado"
    "tab_interval": 0.3,
    "combat_wait": 1.0,
    "attack_interval": 1.0,       # só usado quando repeat_attack=True
    "hp_check_interval": 0.2,
    "stuck_timeout": 15,          # segundos sem QUEDA de HP → troca de alvo
    "hp_change_tolerance": 5,     # variação de pixels que conta como "mudança"
    "hp_timeout": 45,
    "hp_dead_cycles": 5,
    "hp_smooth_samples": 3,       # nº de leituras p/ mediana (rejeita ruído/outliers)
    "hp_refill_jump": 25,         # salto de HP p/ cima que indica novo alvo (alvo anterior morreu)
    "hp_debug": True,             # loga os pixels de HP lidos (para depurar detecção)
    "ocr_region": None,   # {"x": 0, "y": 0, "width": 0, "height": 0}
    "hp_region": None,    # {"x": 0, "y": 0, "width": 0, "height": 0}
    # Barra de HP VERMELHA (padrão do alvo no PW). Vermelho usa duas faixas
    # de matiz porque "dá a volta" no HSV (perto de 0 e perto de 180).
    "hp_color_lower": [0, 120, 70],     # faixa 1 (vermelho perto de H=0)
    "hp_color_upper": [10, 255, 255],
    "hp_color_lower2": [170, 120, 70],  # faixa 2 (vermelho perto de H=180)
    "hp_color_upper2": [179, 255, 255],
}


class Config:
    """Gerencia carregamento e salvamento da configuração em JSON."""

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self.load()

    def load(self) -> None:
        """Carrega config.json; usa padrões se o arquivo não existir."""
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                # Mescla padrões com valores salvos (novos campos não quebram)
                self._data = {**DEFAULT_CONFIG, **loaded}
            except (json.JSONDecodeError, OSError):
                self._data = dict(DEFAULT_CONFIG)
        else:
            self._data = dict(DEFAULT_CONFIG)

    def save(self) -> None:
        """Persiste a configuração atual em config.json."""
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=2, ensure_ascii=False)
        except OSError as e:
            print(f"[Config] Erro ao salvar configuração: {e}")

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self._data[key] = value
        self.save()

    def set_many(self, updates: dict[str, Any]) -> None:
        """Atualiza múltiplos campos de uma vez e salva."""
        self._data.update(updates)
        self.save()

    # Atalhos para campos mais usados
    @property
    def monsters(self) -> list[str]:
        return self._data.get("monsters", [])

    @monsters.setter
    def monsters(self, value: list[str]) -> None:
        self._data["monsters"] = value
        self.save()

    @property
    def ocr_region(self) -> dict | None:
        return self._data.get("ocr_region")

    @property
    def hp_region(self) -> dict | None:
        return self._data.get("hp_region")
