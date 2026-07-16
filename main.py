"""
main.py - Ponto de entrada da aplicação.
Inicializa configuração, UI e o bot, injetando as dependências.
"""

import logging
import sys
import os

# ── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("pw_bot.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger("pw_bot.main")

# ── Importações do projeto ────────────────────────────────────────────────────
from config import Config
from bot import GrindBot
from ui import BotUI


def main() -> None:
    logger.info("Iniciando Perfect World Classic Bot...")

    # Carrega configuração persistente
    config = Config()

    # Zera a lista de monstros permitidos a cada inicialização.
    # O usuário deve capturar o(s) monstro(s) na hora de ligar o bot.
    config.monsters = []
    logger.info("Lista de monstros zerada na inicialização.")

    # Cria interface gráfica
    app = BotUI(config)

    # Cria bot com callbacks para a UI (thread-safe)
    bot = GrindBot(
        config=config,
        log_callback=app.log,
        status_callback=app.update_status,
    )

    # Injeta o bot na UI (para os botões Iniciar/Parar)
    app.set_bot(bot)

    # Mensagem inicial no log
    app.log("Sistema iniciado. Configure as regiões antes de usar.")
    app.log("⚠️ Lista de monstros zerada — capture o(s) alvo(s) antes de iniciar.")

    if not config.ocr_region:
        app.log("⚠️  ATENÇÃO: Região OCR não configurada! Configure antes de iniciar o bot.")
    if not config.hp_region:
        app.log("⚠️  ATENÇÃO: Região HP não configurada! Detecção de morte desativada.")

    # Inicia o loop principal da interface
    try:
        app.mainloop()
    except KeyboardInterrupt:
        logger.info("Interrompido pelo usuário.")
    finally:
        if bot.is_running():
            bot.stop()
        logger.info("Aplicação encerrada.")


if __name__ == "__main__":
    main()
