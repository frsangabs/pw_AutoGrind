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
        self.geometry("900x720")
        self.resizable(True, True)
        self.minsize(800, 600)

        self._build_ui()
        self._load_from_config()
        self._register_hotkeys()
        # Inicia polling da fila de log
        self._poll_queues()

    # ──────────────────────────────────────────────
    # Construção da UI
    # ──────────────────────────────────────────────

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(5, weight=1)

        # ── Cabeçalho ──
        header = ctk.CTkLabel(
            self,
            text="🗡️  Perfect World Classic — Grind Bot",
            font=ctk.CTkFont(size=20, weight="bold"),
        )
        header.grid(row=0, column=0, columnspan=2, pady=(12, 4), sticky="ew")

        # ── Seção Monstros (esquerda) ──
        self._build_monsters_section(row=1, col=0)

        # ── Seção Teclas (direita) ──
        self._build_keys_section(row=1, col=1)

        # ── Seção Loot + Temporização (esquerda) ──
        self._build_loot_timing_section(row=2, col=0)

        # ── Seção Regiões (direita) ──
        self._build_regions_section(row=2, col=1)

        # ── Seção Controle (largura total) ──
        self._build_control_section(row=3)

        # ── Status bar ──
        self._status_label = ctk.CTkLabel(
            self, text="Status: Aguardando", font=ctk.CTkFont(size=12),
            text_color="gray",
        )
        self._status_label.grid(row=4, column=0, columnspan=2, pady=(0, 4))

        # ── Seção Log (largura total) ──
        self._build_log_section(row=5)

    def _build_monsters_section(self, row: int, col: int) -> None:
        frame = ctk.CTkFrame(self)
        frame.grid(row=row, column=col, padx=8, pady=6, sticky="nsew")
        frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(frame, text="🐾 Monstros Permitidos", font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=0, columnspan=3, pady=(6, 2)
        )

        # Listbox de monstros
        list_frame = ctk.CTkFrame(frame, fg_color="transparent")
        list_frame.grid(row=1, column=0, columnspan=3, padx=6, pady=4, sticky="nsew")
        frame.grid_rowconfigure(1, weight=1)

        self._monsters_listbox = tk.Listbox(
            list_frame,
            bg="#2b2b2b", fg="white", selectbackground="#1f538d",
            font=("Arial", 11), height=8, borderwidth=0, highlightthickness=0,
        )
        scrollbar = tk.Scrollbar(list_frame, command=self._monsters_listbox.yview)
        self._monsters_listbox.configure(yscrollcommand=scrollbar.set)
        self._monsters_listbox.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Botões
        btn_frame = ctk.CTkFrame(frame, fg_color="transparent")
        btn_frame.grid(row=2, column=0, columnspan=3, pady=4)

        ctk.CTkButton(btn_frame, text="➕ Adicionar", width=110,
                      command=self._add_monster_manual).pack(side="left", padx=3)
        ctk.CTkButton(btn_frame, text="🗑️ Remover", width=110,
                      command=self._remove_monster).pack(side="left", padx=3)
        ctk.CTkButton(btn_frame, text="📷 Capturar Alvo", width=130,
                      command=self._capture_monster, fg_color="#1a7a3a").pack(side="left", padx=3)

    def _build_keys_section(self, row: int, col: int) -> None:
        frame = ctk.CTkFrame(self)
        frame.grid(row=row, column=col, padx=8, pady=6, sticky="nsew")
        frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(frame, text="⌨️ Configuração de Teclas", font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=0, columnspan=2, pady=(6, 4)
        )

        fields = [
            ("Tecla de Ataque:", "attack_key", "F1"),
            ("Tecla de Loot:", "loot_key", "F"),
            ("Iniciar Bot:", "start_key", "F8"),
            ("Parar Bot:", "stop_key", "F9"),
        ]

        self._key_entries: dict[str, ctk.CTkEntry] = {}
        for i, (label, key, default) in enumerate(fields, start=1):
            ctk.CTkLabel(frame, text=label, anchor="w").grid(
                row=i, column=0, padx=(10, 4), pady=3, sticky="w"
            )
            entry = ctk.CTkEntry(frame, width=90, placeholder_text=default)
            entry.grid(row=i, column=1, padx=(0, 10), pady=3, sticky="ew")
            self._key_entries[key] = entry

        # Info sobre TAB (fixo)
        ctk.CTkLabel(
            frame,
            text="ℹ️ Tecla de seleção de alvo: TAB (fixo)",
            text_color="gray", font=ctk.CTkFont(size=11),
        ).grid(row=len(fields) + 1, column=0, columnspan=2, pady=(2, 6))

        # Botão salvar teclas
        ctk.CTkButton(frame, text="💾 Salvar Teclas", command=self._save_keys).grid(
            row=len(fields) + 2, column=0, columnspan=2, pady=(2, 8)
        )

    def _build_loot_timing_section(self, row: int, col: int) -> None:
        frame = ctk.CTkFrame(self)
        frame.grid(row=row, column=col, padx=8, pady=6, sticky="nsew")
        frame.grid_columnconfigure(1, weight=1)

        # ── Loot ──
        ctk.CTkLabel(frame, text="🎒 Loot", font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=0, columnspan=2, pady=(6, 2)
        )

        self._collect_loot_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(frame, text="Coletar Loot", variable=self._collect_loot_var).grid(
            row=1, column=0, columnspan=2, padx=10, pady=2, sticky="w"
        )

        ctk.CTkLabel(frame, text="Tentativas de loot:", anchor="w").grid(
            row=2, column=0, padx=(10, 4), pady=3, sticky="w"
        )
        self._loot_attempts_entry = ctk.CTkEntry(frame, width=70, placeholder_text="5")
        self._loot_attempts_entry.grid(row=2, column=1, padx=(0, 10), pady=3, sticky="w")

        # ── Temporização ──
        ctk.CTkLabel(frame, text="⏱️ Temporização", font=ctk.CTkFont(weight="bold")).grid(
            row=3, column=0, columnspan=2, pady=(10, 2)
        )

        timing_fields = [
            ("Intervalo entre TABs (s):", "tab_interval", "0.3"),
            ("Tempo mínimo de combate (s):", "combat_wait", "1.0"),
            ("Intervalo de check HP (s):", "hp_check_interval", "0.2"),
            ("Timeout de combate (s):", "hp_timeout", "60"),
            ("Ciclos zero para morte:", "hp_dead_cycles", "5"),
        ]

        self._timing_entries: dict[str, ctk.CTkEntry] = {}
        for i, (label, key, default) in enumerate(timing_fields, start=4):
            ctk.CTkLabel(frame, text=label, anchor="w", font=ctk.CTkFont(size=11)).grid(
                row=i, column=0, padx=(10, 4), pady=2, sticky="w"
            )
            entry = ctk.CTkEntry(frame, width=70, placeholder_text=default)
            entry.grid(row=i, column=1, padx=(0, 10), pady=2, sticky="w")
            self._timing_entries[key] = entry

        ctk.CTkButton(frame, text="💾 Salvar Configurações", command=self._save_loot_timing).grid(
            row=4 + len(timing_fields), column=0, columnspan=2, pady=(6, 8)
        )

    def _build_regions_section(self, row: int, col: int) -> None:
        frame = ctk.CTkFrame(self)
        frame.grid(row=row, column=col, padx=8, pady=6, sticky="nsew")

        ctk.CTkLabel(frame, text="🖼️ Regiões da Tela", font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=0, pady=(6, 4)
        )

        # Região OCR
        ocr_btn = ctk.CTkButton(
            frame, text="📋 Definir Região OCR (Nome do Alvo)",
            command=self._select_ocr_region, width=260
        )
        ocr_btn.grid(row=1, column=0, padx=10, pady=4)

        self._ocr_region_label = ctk.CTkLabel(
            frame, text="Não configurada", text_color="orange", font=ctk.CTkFont(size=11)
        )
        self._ocr_region_label.grid(row=2, column=0, pady=(0, 6))

        # Região HP
        hp_btn = ctk.CTkButton(
            frame, text="❤️ Definir Região HP (Barra de Vida)",
            command=self._select_hp_region, width=260
        )
        hp_btn.grid(row=3, column=0, padx=10, pady=4)

        self._hp_region_label = ctk.CTkLabel(
            frame, text="Não configurada", text_color="orange", font=ctk.CTkFont(size=11)
        )
        self._hp_region_label.grid(row=4, column=0, pady=(0, 6))

        # Instrução
        ctk.CTkLabel(
            frame,
            text="💡 Clique no botão e arraste para\nseleionar a área na tela.",
            text_color="gray", font=ctk.CTkFont(size=11), justify="center"
        ).grid(row=5, column=0, pady=(4, 8))

    def _build_control_section(self, row: int) -> None:
        frame = ctk.CTkFrame(self)
        frame.grid(row=row, column=0, columnspan=2, padx=8, pady=6, sticky="ew")

        ctk.CTkLabel(frame, text="🎮 Controle", font=ctk.CTkFont(weight="bold")).pack(pady=(6, 2))

        btn_frame = ctk.CTkFrame(frame, fg_color="transparent")
        btn_frame.pack(pady=(2, 8))

        self._start_btn = ctk.CTkButton(
            btn_frame, text="▶️  INICIAR", width=160, height=40,
            fg_color="#1a7a3a", hover_color="#145c2c",
            font=ctk.CTkFont(size=15, weight="bold"),
            command=self.start_bot,
        )
        self._start_btn.pack(side="left", padx=10)

        self._stop_btn = ctk.CTkButton(
            btn_frame, text="⏹  PARAR", width=160, height=40,
            fg_color="#8b0000", hover_color="#660000",
            font=ctk.CTkFont(size=15, weight="bold"),
            command=self.stop_bot, state="disabled",
        )
        self._stop_btn.pack(side="left", padx=10)

    def _build_log_section(self, row: int) -> None:
        frame = ctk.CTkFrame(self)
        frame.grid(row=row, column=0, columnspan=2, padx=8, pady=(0, 8), sticky="nsew")
        frame.grid_rowconfigure(1, weight=1)
        frame.grid_columnconfigure(0, weight=1)

        header_frame = ctk.CTkFrame(frame, fg_color="transparent")
        header_frame.grid(row=0, column=0, sticky="ew", padx=6, pady=(4, 0))

        ctk.CTkLabel(header_frame, text="📋 Log em Tempo Real", font=ctk.CTkFont(weight="bold")).pack(
            side="left", padx=4
        )
        ctk.CTkButton(
            header_frame, text="🗑️ Limpar", width=80, height=24,
            command=self._clear_log
        ).pack(side="right", padx=4)

        self._log_text = tk.Text(
            frame, bg="#1c1c1c", fg="#d0d0d0", font=("Courier", 10),
            state="disabled", wrap="word", height=8,
            borderwidth=0, highlightthickness=0,
        )
        scrollbar = tk.Scrollbar(frame, command=self._log_text.yview)
        self._log_text.configure(yscrollcommand=scrollbar.set)
        self._log_text.grid(row=1, column=0, sticky="nsew", padx=(6, 0), pady=(2, 6))
        scrollbar.grid(row=1, column=1, sticky="ns", padx=(0, 6), pady=(2, 6))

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
            "attack_key": "F1", "loot_key": "F",
            "start_key": "F8", "stop_key": "F9",
        }
        for key, default in key_defaults.items():
            entry = self._key_entries[key]
            entry.delete(0, tk.END)
            entry.insert(0, self._cfg.get(key, default))

        # Loot
        self._collect_loot_var.set(self._cfg.get("collect_loot", True))
        self._loot_attempts_entry.delete(0, tk.END)
        self._loot_attempts_entry.insert(0, str(self._cfg.get("loot_attempts", 5)))

        # Temporização
        timing_defaults = {
            "tab_interval": 0.3, "combat_wait": 1.0,
            "hp_check_interval": 0.2, "hp_timeout": 60, "hp_dead_cycles": 5,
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
                text=f"x={ocr['x']} y={ocr['y']} w={ocr['width']} h={ocr['height']}",
                text_color="green",
            )
        else:
            self._ocr_region_label.configure(text="Não configurada", text_color="orange")

        if hp:
            self._hp_region_label.configure(
                text=f"x={hp['x']} y={hp['y']} w={hp['width']} h={hp['height']}",
                text_color="green",
            )
        else:
            self._hp_region_label.configure(text="Não configurada", text_color="orange")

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
        self._cfg.set_many(updates)
        self._register_hotkeys()
        self.log("Teclas salvas.")
        messagebox.showinfo("Salvo", "Configuração de teclas salva!", parent=self)

    def _save_loot_timing(self) -> None:
        updates: dict = {
            "collect_loot": self._collect_loot_var.get(),
        }
        try:
            updates["loot_attempts"] = int(self._loot_attempts_entry.get() or "5")
        except ValueError:
            updates["loot_attempts"] = 5

        float_fields = {
            "tab_interval": 0.3, "combat_wait": 1.0,
            "hp_check_interval": 0.2,
        }
        int_fields = {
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
        selector = RegionSelector()
        region = selector.select()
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
                self._status_label.configure(text=f"Status: {status}")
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
