"""
ui.py - Interface gráfica principal do bot usando CustomTkinter.
Organizada em seções: Monstros, Teclas, Loot, Temporização, Controle e Log.
"""

import logging
import queue
import threading
import tkinter as tk
from tkinter import messagebox, simpledialog
from typing import Optional
import time

import customtkinter as ctk
import numpy as np
import pyautogui

from config import Config
from utils import RegionSelector

logger = logging.getLogger("pw_bot.ui")

# Tema do CustomTkinter
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

# ── Paleta de cores da interface ───────────────────────────────────────────
COLOR_BG = "#13141a"            # fundo da janela
COLOR_CARD = "#1d1f27"          # fundo dos cartões/seções
COLOR_CARD_BORDER = "#2e313c"   # borda sutil dos cartões
COLOR_FIELD = "#14151b"         # fundo de campos/entradas/listas
COLOR_ACCENT = "#6c8cff"        # cor de destaque (títulos, botões)
COLOR_ACCENT_HOVER = "#5274ec"
COLOR_TEXT = "#e8eaf1"          # texto principal
COLOR_MUTED = "#9aa0ad"         # texto secundário/labels
COLOR_OK = "#34c178"            # verde (iniciar / ativo)
COLOR_OK_HOVER = "#2aa566"
COLOR_DANGER = "#e0524f"        # vermelho (parar)
COLOR_DANGER_HOVER = "#c5403d"
COLOR_WARN = "#f0a23b"          # laranja (avisos / não configurado)
COLOR_SELECT = "#2d4ea8"        # seleção na listbox


class BotUI(ctk.CTk):
    """
    Janela principal do bot.
    Toda atualização proveniente de threads externas é feita
    através de uma fila thread-safe + after() do Tk.
    """

    def __init__(self, config: Config) -> None:
        super().__init__()
        self._cfg = config
        self._bot = None          # GrindBot (importado em main para evitar circular)
        self._log_queue: queue.Queue[str] = queue.Queue()
        self._status_queue: queue.Queue[str] = queue.Queue()
        self._hotkey_handles: list = []

        self.title("PW Classic Bot v1.0 — Perfect World The Classic 1.2.6")
        # Janela principal compacta (config fica em janela separada).
        self.geometry("760x600")
        self.resizable(True, True)
        self.minsize(620, 520)
        self.configure(fg_color=COLOR_BG)

        self._build_ui()
        self._load_from_config()
        self._register_hotkeys()
        # Inicia polling da fila de log
        self._poll_queues()

    # ──────────────────────────────────────────────
    # Construção da UI
    # ──────────────────────────────────────────────

    def _card(self, parent=None) -> ctk.CTkFrame:
        """Cria um cartão (frame de seção) com visual consistente."""
        return ctk.CTkFrame(
            parent if parent is not None else self._content,
            corner_radius=14, fg_color=COLOR_CARD,
            border_width=1, border_color=COLOR_CARD_BORDER,
        )

    @staticmethod
    def _section_title(parent, text: str) -> ctk.CTkLabel:
        """Rótulo de título de seção (cor de destaque)."""
        return ctk.CTkLabel(
            parent, text=text, anchor="w",
            font=ctk.CTkFont(size=14, weight="bold"), text_color=COLOR_ACCENT,
        )

    @staticmethod
    def _field_label(parent, text: str) -> ctk.CTkLabel:
        """Rótulo de campo (texto secundário)."""
        return ctk.CTkLabel(
            parent, text=text, anchor="w",
            font=ctk.CTkFont(size=12), text_color=COLOR_MUTED,
        )

    def _entry(self, parent, width: int, placeholder: str) -> ctk.CTkEntry:
        """Campo de entrada com visual consistente."""
        return ctk.CTkEntry(
            parent, width=width, placeholder_text=placeholder, height=30,
            corner_radius=8, fg_color=COLOR_FIELD, border_color=COLOR_CARD_BORDER,
        )

    def _build_ui(self) -> None:
        # Janela principal compacta: captura de monstros, regiões, controle e
        # log. As configurações (teclas/loot/temporização) ficam numa janela
        # separada, aberta pelo botão "⚙ Configurações".
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        content = ctk.CTkFrame(self, fg_color=COLOR_BG, corner_radius=0)
        content.grid(row=0, column=0, sticky="nsew", padx=8, pady=4)
        content.grid_columnconfigure(0, weight=1, uniform="cols")
        content.grid_columnconfigure(1, weight=1, uniform="cols")
        content.grid_rowconfigure(5, weight=1)  # linha do log expande
        self._content = content

        # ── Cabeçalho + botão Configurações ──
        header_card = ctk.CTkFrame(content, fg_color="transparent")
        header_card.grid(row=0, column=0, columnspan=2, pady=(2, 6), sticky="ew")
        header_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            header_card,
            text="🗡  Perfect World Classic  ·  Grind Bot",
            font=ctk.CTkFont(size=18, weight="bold"), text_color=COLOR_TEXT,
        ).grid(row=0, column=0, sticky="w", padx=(4, 0))
        ctk.CTkButton(
            header_card, text="⚙ Configurações", width=150, height=34, corner_radius=8,
            fg_color=COLOR_CARD, hover_color=COLOR_CARD_BORDER, border_width=1,
            border_color=COLOR_CARD_BORDER, text_color=COLOR_TEXT,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._open_config_window,
        ).grid(row=0, column=1, sticky="e", padx=(0, 4))

        # ── Linha 1: Monstros | Regiões ──
        self._build_monsters_section(row=1, col=0)
        self._build_regions_section(row=1, col=1)

        # ── Linha 3: Controle (largura total) ──
        self._build_control_section(row=3)

        # ── Status bar ──
        self._status_label = ctk.CTkLabel(
            content, text="●  Status: Aguardando",
            font=ctk.CTkFont(size=13, weight="bold"), text_color=COLOR_MUTED,
            fg_color=COLOR_CARD, corner_radius=10, height=30,
        )
        self._status_label.grid(row=4, column=0, columnspan=2, pady=(2, 4),
                                padx=6, sticky="ew")

        # ── Log (largura total) ──
        self._build_log_section(row=5)

        # ── Janela de configurações (criada oculta; abre no botão) ──
        self._config_window = None
        self._build_config_window()

    def _build_monsters_section(self, row: int, col: int) -> None:
        frame = self._card()
        frame.grid(row=row, column=col, padx=5, pady=5, sticky="nsew")
        frame.grid_columnconfigure(0, weight=1)

        self._section_title(frame, "🐾  Monstros Permitidos").grid(
            row=0, column=0, columnspan=3, padx=12, pady=(8, 4), sticky="w"
        )

        # Listbox de monstros
        list_frame = ctk.CTkFrame(frame, fg_color=COLOR_FIELD, corner_radius=10)
        list_frame.grid(row=1, column=0, columnspan=3, padx=10, pady=2, sticky="nsew")
        frame.grid_rowconfigure(1, weight=1)

        self._monsters_listbox = tk.Listbox(
            list_frame,
            bg=COLOR_FIELD, fg=COLOR_TEXT, selectbackground=COLOR_SELECT,
            selectforeground="white", font=("Segoe UI", 10), height=6,
            borderwidth=0, highlightthickness=0, activestyle="none",
        )
        scrollbar = tk.Scrollbar(list_frame, command=self._monsters_listbox.yview)
        self._monsters_listbox.configure(yscrollcommand=scrollbar.set)
        self._monsters_listbox.pack(side="left", fill="both", expand=True, padx=5, pady=5)
        scrollbar.pack(side="right", fill="y")

        # Botões
        btn_frame = ctk.CTkFrame(frame, fg_color="transparent")
        btn_frame.grid(row=2, column=0, columnspan=3, pady=(4, 8))

        ctk.CTkButton(btn_frame, text="➕ Add", width=70, height=30, corner_radius=8,
                      fg_color=COLOR_ACCENT, hover_color=COLOR_ACCENT_HOVER,
                      command=self._add_monster_manual).pack(side="left", padx=3)
        ctk.CTkButton(btn_frame, text="🗑 Remover", width=92, height=30, corner_radius=8,
                      fg_color="transparent", border_width=1, border_color=COLOR_CARD_BORDER,
                      text_color=COLOR_TEXT, hover_color=COLOR_CARD,
                      command=self._remove_monster).pack(side="left", padx=3)
        ctk.CTkButton(btn_frame, text="📷 Capturar", width=104, height=30, corner_radius=8,
                      command=self._capture_monster, fg_color=COLOR_OK,
                      hover_color=COLOR_OK_HOVER).pack(side="left", padx=3)

    def _build_keys_section(self, parent, row: int, col: int) -> None:
        frame = self._card(parent)
        frame.grid(row=row, column=col, padx=5, pady=5, sticky="nsew")
        frame.grid_columnconfigure(1, weight=1)

        self._section_title(frame, "⌨  Teclas").grid(
            row=0, column=0, columnspan=2, padx=12, pady=(8, 4), sticky="w"
        )

        fields = [
            ("Selecionar Alvo:", "select_target_key", "tab"),
            ("Tecla de Ataque:", "attack_key", "F1"),
            ("Tecla de Loot:", "loot_key", "F"),
            ("Iniciar Bot:", "start_key", "F8"),
            ("Parar Bot:", "stop_key", "F9"),
        ]

        self._key_entries: dict[str, ctk.CTkEntry] = {}
        for i, (label, key, default) in enumerate(fields, start=1):
            self._field_label(frame, label).grid(
                row=i, column=0, padx=(12, 6), pady=2, sticky="w"
            )
            entry = self._entry(frame, 80, default)
            entry.grid(row=i, column=1, padx=(0, 12), pady=2, sticky="ew")
            self._key_entries[key] = entry

        # Repetir ataque (desligado se a tecla já for um macro)
        self._repeat_attack_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            frame, text="Repetir ataque (off se for macro)",
            variable=self._repeat_attack_var, command=self._on_repeat_attack_toggle,
            font=ctk.CTkFont(size=11), checkbox_width=18, checkbox_height=18,
            fg_color=COLOR_ACCENT, hover_color=COLOR_ACCENT_HOVER,
        ).grid(row=len(fields) + 1, column=0, columnspan=2, padx=12, pady=(6, 3), sticky="w")

        # Priorizar alvo atual (não dar TAB quando já há um atacante selecionado)
        self._prioritize_target_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            frame, text="Priorizar alvo atual (atacante)",
            variable=self._prioritize_target_var, command=self._on_prioritize_target_toggle,
            font=ctk.CTkFont(size=11), checkbox_width=18, checkbox_height=18,
            fg_color=COLOR_ACCENT, hover_color=COLOR_ACCENT_HOVER,
        ).grid(row=len(fields) + 2, column=0, columnspan=2, padx=12, pady=(0, 6), sticky="w")

        # Botão salvar teclas
        ctk.CTkButton(frame, text="💾 Salvar Teclas", command=self._save_keys, height=30,
                      corner_radius=8, fg_color=COLOR_ACCENT, hover_color=COLOR_ACCENT_HOVER).grid(
            row=len(fields) + 3, column=0, columnspan=2, padx=12, pady=(2, 10), sticky="ew"
        )

    def _build_timing_section(self, parent, row: int, col: int, colspan: int = 1) -> None:
        frame = self._card(parent)
        frame.grid(row=row, column=col, columnspan=colspan, padx=5, pady=5, sticky="nsew")
        # 4 colunas internas: rótulo | campo | rótulo | campo (campos em 2 colunas)
        frame.grid_columnconfigure(1, weight=1, uniform="tcol")
        frame.grid_columnconfigure(3, weight=1, uniform="tcol")

        self._section_title(frame, "⏱  Temporização").grid(
            row=0, column=0, columnspan=4, padx=12, pady=(8, 4), sticky="w"
        )

        timing_fields = [
            ("Espera ao iniciar (s):", "start_delay", "3"),
            ("Intervalo entre seleções (s):", "tab_interval", "0.3"),
            ("Tempo mín. de combate (s):", "combat_wait", "1.0"),
            ("Intervalo de ataque (s):", "attack_interval", "1.0"),
            ("Intervalo de check HP (s):", "hp_check_interval", "0.2"),
            ("Trocar alvo sem mudança (s):", "stuck_timeout", "10"),
            ("Timeout de combate (s):", "hp_timeout", "60"),
            ("Ciclos zero p/ morte:", "hp_dead_cycles", "5"),
        ]

        self._timing_entries: dict[str, ctk.CTkEntry] = {}
        for idx, (label, key, default) in enumerate(timing_fields):
            r = 1 + idx // 2
            c = (idx % 2) * 2
            self._field_label(frame, label).grid(
                row=r, column=c, padx=(12, 4), pady=2, sticky="w"
            )
            entry = self._entry(frame, 64, default)
            entry.grid(row=r, column=c + 1, padx=(0, 12), pady=2, sticky="ew")
            self._timing_entries[key] = entry

        save_row = 1 + (len(timing_fields) + 1) // 2
        ctk.CTkButton(frame, text="💾 Salvar", command=self._save_loot_timing, height=30,
                      corner_radius=8, fg_color=COLOR_ACCENT, hover_color=COLOR_ACCENT_HOVER).grid(
            row=save_row, column=0, columnspan=4, padx=12, pady=(8, 10), sticky="ew"
        )

    def _build_loot_section(self, parent, row: int, col: int) -> None:
        frame = self._card(parent)
        frame.grid(row=row, column=col, padx=5, pady=5, sticky="nsew")
        frame.grid_columnconfigure(1, weight=1)

        self._section_title(frame, "🎒  Loot").grid(
            row=0, column=0, columnspan=2, padx=12, pady=(8, 4), sticky="w"
        )
        # Obs.: o liga/desliga "Coletar Loot" fica na janela principal.

        loot_fields = [
            ("Tentativas de loot:", "loot_attempts", "5"),
            ("Intervalo entre loots (s):", "loot_interval", "0.7"),
            ("Espera p/ loot cair (s):", "loot_initial_delay", "0.6"),
        ]
        self._loot_entries: dict[str, ctk.CTkEntry] = {}
        for i, (label, key, default) in enumerate(loot_fields, start=1):
            self._field_label(frame, label).grid(
                row=i, column=0, padx=(12, 6), pady=2, sticky="w"
            )
            entry = self._entry(frame, 70, default)
            entry.grid(row=i, column=1, padx=(0, 12), pady=2, sticky="w")
            self._loot_entries[key] = entry

        ctk.CTkButton(frame, text="💾 Salvar", command=self._save_loot_timing, height=30,
                      corner_radius=8, fg_color=COLOR_ACCENT, hover_color=COLOR_ACCENT_HOVER).grid(
            row=1 + len(loot_fields), column=0, columnspan=2, padx=12, pady=(6, 10), sticky="ew"
        )

    def _build_regions_section(self, row: int, col: int, colspan: int = 1) -> None:
        frame = self._card()
        frame.grid(row=row, column=col, columnspan=colspan, padx=5, pady=5, sticky="nsew")
        frame.grid_columnconfigure(0, weight=1)

        self._section_title(frame, "🖼  Regiões da Tela").grid(
            row=0, column=0, padx=12, pady=(8, 4), sticky="w"
        )

        ctk.CTkButton(
            frame, text="📋 Região OCR (Nome do Alvo)",
            command=self._select_ocr_region, corner_radius=8, height=30,
            fg_color=COLOR_ACCENT, hover_color=COLOR_ACCENT_HOVER,
        ).grid(row=1, column=0, padx=12, pady=(2, 1), sticky="ew")

        self._ocr_region_label = ctk.CTkLabel(
            frame, text="Não configurada", text_color=COLOR_WARN, font=ctk.CTkFont(size=11)
        )
        self._ocr_region_label.grid(row=2, column=0, padx=12, pady=(0, 4))

        ctk.CTkButton(
            frame, text="❤️ Região HP (Barra de Vida)",
            command=self._select_hp_region, corner_radius=8, height=30,
            fg_color=COLOR_ACCENT, hover_color=COLOR_ACCENT_HOVER,
        ).grid(row=3, column=0, padx=12, pady=(2, 1), sticky="ew")

        self._hp_region_label = ctk.CTkLabel(
            frame, text="Não configurada", text_color=COLOR_WARN, font=ctk.CTkFont(size=11)
        )
        self._hp_region_label.grid(row=4, column=0, padx=12, pady=(0, 6))

        # Instrução
        ctk.CTkLabel(
            frame,
            text="💡 Clique e arraste para\nselecionar a área na tela.",
            text_color=COLOR_MUTED, font=ctk.CTkFont(size=11), justify="center",
        ).grid(row=5, column=0, padx=12, pady=(2, 10))

    def _build_control_section(self, row: int) -> None:
        frame = self._card()
        frame.grid(row=row, column=0, columnspan=2, padx=5, pady=5, sticky="ew")

        # Liga/desliga da coleta de loot (aplica na hora, sem precisar salvar)
        self._collect_loot_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            frame, text="Coletar Loot", variable=self._collect_loot_var,
            command=self._on_collect_loot_toggle, checkbox_width=18, checkbox_height=18,
            font=ctk.CTkFont(size=13), fg_color=COLOR_OK, hover_color=COLOR_OK_HOVER,
        ).pack(pady=(10, 0))

        btn_frame = ctk.CTkFrame(frame, fg_color="transparent")
        btn_frame.pack(pady=8)

        self._start_btn = ctk.CTkButton(
            btn_frame, text="▶  INICIAR", width=240, height=42, corner_radius=10,
            fg_color=COLOR_OK, hover_color=COLOR_OK_HOVER,
            font=ctk.CTkFont(size=15, weight="bold"),
            command=self.start_bot,
        )
        self._start_btn.pack(side="left", padx=10)

        self._stop_btn = ctk.CTkButton(
            btn_frame, text="⏹  PARAR", width=240, height=42, corner_radius=10,
            fg_color=COLOR_DANGER, hover_color=COLOR_DANGER_HOVER,
            font=ctk.CTkFont(size=15, weight="bold"),
            command=self.stop_bot, state="disabled",
        )
        self._stop_btn.pack(side="left", padx=10)

    def _build_log_section(self, row: int) -> None:
        frame = self._card()
        frame.grid(row=row, column=0, columnspan=2, padx=5, pady=(0, 5), sticky="nsew")
        frame.grid_rowconfigure(1, weight=1)
        frame.grid_columnconfigure(0, weight=1)

        header_frame = ctk.CTkFrame(frame, fg_color="transparent")
        header_frame.grid(row=0, column=0, sticky="ew", padx=12, pady=(6, 2))

        self._section_title(header_frame, "📋  Log em Tempo Real").pack(side="left", padx=2)
        ctk.CTkButton(
            header_frame, text="🗑 Limpar", width=84, height=24, corner_radius=8,
            fg_color="transparent", border_width=1, border_color=COLOR_CARD_BORDER,
            text_color=COLOR_TEXT, hover_color=COLOR_CARD,
            command=self._clear_log
        ).pack(side="right", padx=2)

        log_wrap = ctk.CTkFrame(frame, fg_color=COLOR_FIELD, corner_radius=10)
        log_wrap.grid(row=1, column=0, sticky="nsew", padx=12, pady=(2, 10))
        log_wrap.grid_rowconfigure(0, weight=1)
        log_wrap.grid_columnconfigure(0, weight=1)

        self._log_text = tk.Text(
            log_wrap, bg=COLOR_FIELD, fg="#c8ccd6", font=("Consolas", 10),
            state="disabled", wrap="word", height=6,
            borderwidth=0, highlightthickness=0, insertbackground=COLOR_TEXT,
            padx=8, pady=6,
        )
        scrollbar = tk.Scrollbar(log_wrap, command=self._log_text.yview)
        self._log_text.configure(yscrollcommand=scrollbar.set)
        self._log_text.grid(row=0, column=0, sticky="nsew", padx=(4, 0), pady=4)
        scrollbar.grid(row=0, column=1, sticky="ns", padx=(0, 4), pady=4)

    # ──────────────────────────────────────────────
    # Janela de configurações (Teclas / Loot / Temporização)
    # ──────────────────────────────────────────────

    def _build_config_window(self) -> None:
        """Cria a janela de configurações (oculta até o usuário abrir)."""
        win = ctk.CTkToplevel(self)
        win.title("Configurações — PW Classic Bot")
        win.geometry("820x540")
        win.minsize(720, 480)
        win.configure(fg_color=COLOR_BG)
        win.grid_columnconfigure(0, weight=1)
        win.grid_rowconfigure(0, weight=1)

        body = ctk.CTkFrame(win, fg_color=COLOR_BG, corner_radius=0)
        body.grid(row=0, column=0, sticky="nsew", padx=8, pady=8)
        body.grid_columnconfigure(0, weight=1, uniform="ccol")
        body.grid_columnconfigure(1, weight=1, uniform="ccol")

        # Linha 0: Teclas | Loot
        self._build_keys_section(body, row=0, col=0)
        self._build_loot_section(body, row=0, col=1)
        # Linha 1: Temporização (largo, campos em 2 colunas)
        self._build_timing_section(body, row=1, col=0, colspan=2)

        # Fechar apenas oculta a janela (preserva os campos/valores)
        win.protocol("WM_DELETE_WINDOW", self._on_config_close)
        win.withdraw()
        self._config_window = win

    def _open_config_window(self) -> None:
        """Mostra a janela de configurações."""
        win = self._config_window
        if win is None or not win.winfo_exists():
            self._build_config_window()
            win = self._config_window
        win.deiconify()
        win.lift()
        win.focus_force()

    def _on_config_close(self) -> None:
        """Oculta (em vez de destruir) a janela de configurações."""
        if self._config_window is not None and self._config_window.winfo_exists():
            self._config_window.withdraw()

    # ──────────────────────────────────────────────
    # Carregamento da configuração
    # ──────────────────────────────────────────────

    def _load_from_config(self) -> None:
        """Preenche a UI com os valores salvos na configuração."""
        # Monstros
        for monster in self._cfg.monsters:
            self._monsters_listbox.insert(tk.END, monster)

        # Teclas
        key_defaults = {
            "select_target_key": "tab", "attack_key": "F1", "loot_key": "F",
            "start_key": "F8", "stop_key": "F9",
        }
        for key, default in key_defaults.items():
            entry = self._key_entries[key]
            entry.delete(0, tk.END)
            entry.insert(0, self._cfg.get(key, default))

        # Repetir ataque (checkbox)
        self._repeat_attack_var.set(self._cfg.get("repeat_attack", False))
        # Priorizar alvo atual (checkbox)
        self._prioritize_target_var.set(self._cfg.get("prioritize_current_target", True))

        # Loot
        self._collect_loot_var.set(self._cfg.get("collect_loot", True))
        loot_defaults = {
            "loot_attempts": 5, "loot_interval": 0.7, "loot_initial_delay": 0.6,
        }
        for key, default in loot_defaults.items():
            entry = self._loot_entries[key]
            entry.delete(0, tk.END)
            entry.insert(0, str(self._cfg.get(key, default)))

        # Temporização
        timing_defaults = {
            "start_delay": 3, "tab_interval": 0.3, "combat_wait": 1.0,
            "attack_interval": 1.0, "hp_check_interval": 0.2, "stuck_timeout": 10,
            "hp_timeout": 60, "hp_dead_cycles": 5,
        }
        for key, default in timing_defaults.items():
            entry = self._timing_entries[key]
            entry.delete(0, tk.END)
            entry.insert(0, str(self._cfg.get(key, default)))

        # Regiões
        self._refresh_region_labels()

    def _refresh_region_labels(self) -> None:
        ocr = self._cfg.ocr_region
        hp = self._cfg.hp_region

        if ocr:
            self._ocr_region_label.configure(
                text=f"✓ x={ocr['x']} y={ocr['y']} w={ocr['width']} h={ocr['height']}",
                text_color=COLOR_OK,
            )
        else:
            self._ocr_region_label.configure(text="Não configurada", text_color=COLOR_WARN)

        if hp:
            self._hp_region_label.configure(
                text=f"✓ x={hp['x']} y={hp['y']} w={hp['width']} h={hp['height']}",
                text_color=COLOR_OK,
            )
        else:
            self._hp_region_label.configure(text="Não configurada", text_color=COLOR_WARN)

    # ──────────────────────────────────────────────
    # Ações de monstros
    # ──────────────────────────────────────────────

    def _add_monster_manual(self) -> None:
        name = simpledialog.askstring("Adicionar Monstro", "Nome do monstro:", parent=self)
        if name and name.strip():
            self._monsters_listbox.insert(tk.END, name.strip())
            self._save_monsters()
            self.log(f"Monstro adicionado manualmente: {name.strip()}")

    def _remove_monster(self) -> None:
        sel = self._monsters_listbox.curselection()
        if not sel:
            messagebox.showinfo("Aviso", "Selecione um monstro para remover.", parent=self)
            return
        name = self._monsters_listbox.get(sel[0])
        self._monsters_listbox.delete(sel[0])
        self._save_monsters()
        self.log(f"Monstro removido: {name}")

    def _capture_monster(self) -> None:
        """Captura o nome do monstro atualmente selecionado via OCR."""
        ocr_region = self._cfg.ocr_region
        if not ocr_region:
            messagebox.showwarning(
                "Região OCR",
                "Configure primeiro a região OCR (Nome do Alvo).",
                parent=self,
            )
            return

        from ocr import OCREngine
        engine = OCREngine()
        raw = engine.read_text(ocr_region)

        if not raw:
            messagebox.showwarning("OCR", "Nenhum texto encontrado na região OCR.", parent=self)
            return

        confirm = messagebox.askyesno(
            "Confirmar Monstro",
            f"Texto lido pelo OCR:\n\n'{raw}'\n\nAdicionar à lista?",
            parent=self,
        )
        if confirm:
            self._monsters_listbox.insert(tk.END, raw.strip())
            self._save_monsters()
            self.log(f"Monstro capturado via OCR: {raw.strip()}")

    def _save_monsters(self) -> None:
        items = list(self._monsters_listbox.get(0, tk.END))
        self._cfg.monsters = items

    # ──────────────────────────────────────────────
    # Ações de teclas e temporização
    # ──────────────────────────────────────────────

    def _save_keys(self) -> None:
        updates = {}
        for key, entry in self._key_entries.items():
            val = entry.get().strip()
            if val:
                updates[key] = val
        updates["repeat_attack"] = self._repeat_attack_var.get()
        updates["prioritize_current_target"] = self._prioritize_target_var.get()
        self._cfg.set_many(updates)
        self._register_hotkeys()
        self.log("Teclas salvas.")
        messagebox.showinfo("Salvo", "Configuração de teclas salva!", parent=self)
        # Fecha a janela de opções logo após o OK do aviso (senão ela ficaria
        # atrás da janela principal).
        self._on_config_close()

    def _on_collect_loot_toggle(self) -> None:
        """Aplica imediatamente a opção de coletar loot, sem precisar salvar."""
        enabled = self._collect_loot_var.get()
        self._cfg.set("collect_loot", enabled)
        self.log(f"Coletar loot {'ATIVADO' if enabled else 'DESATIVADO'}.")

    def _on_repeat_attack_toggle(self) -> None:
        """Aplica imediatamente a opção de repetir ataque."""
        enabled = self._repeat_attack_var.get()
        self._cfg.set("repeat_attack", enabled)
        self.log(f"Repetir ataque {'ATIVADO' if enabled else 'DESATIVADO (macro)'}.")

    def _on_prioritize_target_toggle(self) -> None:
        """Aplica imediatamente a opção de priorizar o alvo atual."""
        enabled = self._prioritize_target_var.get()
        self._cfg.set("prioritize_current_target", enabled)
        self.log(f"Priorizar alvo atual {'ATIVADO' if enabled else 'DESATIVADO'}.")

    def _save_loot_timing(self) -> None:
        updates: dict = {
            "collect_loot": self._collect_loot_var.get(),
        }
        try:
            updates["loot_attempts"] = int(self._loot_entries["loot_attempts"].get() or "5")
        except ValueError:
            updates["loot_attempts"] = 5

        for key, default in {"loot_interval": 0.7, "loot_initial_delay": 0.6}.items():
            try:
                updates[key] = float(self._loot_entries[key].get() or str(default))
            except ValueError:
                updates[key] = default

        float_fields = {
            "tab_interval": 0.3, "combat_wait": 1.0,
            "attack_interval": 1.0, "hp_check_interval": 0.2,
        }
        int_fields = {
            "start_delay": 3, "stuck_timeout": 10,
            "hp_timeout": 60, "hp_dead_cycles": 5,
        }
        for key, default in float_fields.items():
            try:
                updates[key] = float(self._timing_entries[key].get() or str(default))
            except ValueError:
                updates[key] = default

        for key, default in int_fields.items():
            try:
                updates[key] = int(self._timing_entries[key].get() or str(default))
            except ValueError:
                updates[key] = default

        self._cfg.set_many(updates)
        self.log("Configurações de loot e temporização salvas.")
        messagebox.showinfo("Salvo", "Configurações salvas!", parent=self)
        # Fecha a janela de opções logo após o OK do aviso (senão ela ficaria
        # atrás da janela principal).
        self._on_config_close()

    # ──────────────────────────────────────────────
    # Seleção de regiões
    # ──────────────────────────────────────────────

    def _select_ocr_region(self) -> None:
        self._run_region_selector("ocr_region", "Região OCR (Nome do Alvo)")

    def _select_hp_region(self) -> None:
        self._run_region_selector("hp_region", "Região HP (Barra de Vida)")

    def _run_region_selector(self, config_key: str, label: str) -> None:
        messagebox.showinfo(
            "Selecionar Região",
            f"A janela sumirá. Arraste para selecionar: {label}\n\nPressione ESC para cancelar.",
            parent=self,
        )
        self.withdraw()
        self.after(300, lambda: self._do_region_select(config_key, label))

    def _do_region_select(self, config_key: str, label: str) -> None:
        region = None
        try:
            selector = RegionSelector(parent=self)
            region = selector.select()
        finally:
            # Sempre restaura a janela principal, mesmo se a seleção falhar.
            self.deiconify()
            self.lift()
            self.focus_force()
        if region:
            self._cfg.set(config_key, region)
            self._refresh_region_labels()
            self.log(f"Região '{label}' configurada: {region}")
        else:
            self.log(f"Seleção de região '{label}' cancelada.")

    # ──────────────────────────────────────────────
    # Controle do bot
    # ──────────────────────────────────────────────

    def set_bot(self, bot) -> None:
        """Injeta a instância do GrindBot (chamado em main.py)."""
        self._bot = bot

    def start_bot(self) -> None:
        if self._bot and not self._bot.is_running():
            self._start_btn.configure(state="disabled")
            self._stop_btn.configure(state="normal")
            self._bot.start()

    def stop_bot(self) -> None:
        if self._bot and self._bot.is_running():
            self._bot.stop()
            self._start_btn.configure(state="normal")
            self._stop_btn.configure(state="disabled")

    def _toggle_bot(self) -> None:
        if self._bot:
            if self._bot.is_running():
                self.stop_bot()
            else:
                self.start_bot()

    # ──────────────────────────────────────────────
    # Hotkeys globais
    # ──────────────────────────────────────────────

    def _register_hotkeys(self) -> None:
        """Registra as hotkeys de iniciar/parar via biblioteca keyboard."""
        try:
            import keyboard
            # Remove hotkeys anteriores
            for handle in self._hotkey_handles:
                try:
                    keyboard.remove_hotkey(handle)
                except Exception:
                    pass
            self._hotkey_handles.clear()

            start_key = self._cfg.get("start_key", "F8")
            stop_key = self._cfg.get("stop_key", "F9")

            h1 = keyboard.add_hotkey(start_key, self.start_bot, suppress=False)
            h2 = keyboard.add_hotkey(stop_key, self.stop_bot, suppress=False)
            self._hotkey_handles = [h1, h2]
            self.log(f"Hotkeys registradas: Iniciar={start_key} | Parar={stop_key}")
        except Exception as e:
            self.log(f"Aviso: Não foi possível registrar hotkeys: {e}")

    # ──────────────────────────────────────────────
    # Log thread-safe
    # ──────────────────────────────────────────────

    def log(self, message: str) -> None:
        """Adiciona mensagem ao log (thread-safe via queue)."""
        import datetime
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        self._log_queue.put(f"[{timestamp}] {message}")

    def update_status(self, status: str) -> None:
        """Atualiza o label de status (thread-safe via queue)."""
        self._status_queue.put(status)

    def _poll_queues(self) -> None:
        """Drena as filas e atualiza a UI — roda no thread principal via after()."""
        # Log
        try:
            while True:
                msg = self._log_queue.get_nowait()
                self._log_text.configure(state="normal")
                self._log_text.insert(tk.END, msg + "\n")
                self._log_text.see(tk.END)
                self._log_text.configure(state="disabled")
        except queue.Empty:
            pass

        # Status
        try:
            while True:
                status = self._status_queue.get_nowait()
                # Cor do badge conforme o estado (apenas visual)
                if status == "Rodando":
                    color = COLOR_OK
                elif status in ("Erro", "Parado (FailSafe)"):
                    color = COLOR_DANGER
                elif status == "Parado":
                    color = COLOR_WARN
                else:
                    color = COLOR_MUTED
                self._status_label.configure(text=f"●  Status: {status}", text_color=color)
                if status == "Rodando":
                    self._start_btn.configure(state="disabled")
                    self._stop_btn.configure(state="normal")
                elif status in ("Parado", "Erro", "Parado (FailSafe)"):
                    self._start_btn.configure(state="normal")
                    self._stop_btn.configure(state="disabled")
        except queue.Empty:
            pass

        self.after(100, self._poll_queues)

    def _clear_log(self) -> None:
        self._log_text.configure(state="normal")
        self._log_text.delete("1.0", tk.END)
        self._log_text.configure(state="disabled")
