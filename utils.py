"""
utils.py - Funções utilitárias gerais do projeto.
Inclui seletor visual de região de tela e helpers de imagem.
"""

import tkinter as tk
from tkinter import simpledialog
from typing import Optional
import time


class RegionSelector:
    """
    Abre uma janela transparente sobre a tela inteira para o usuário
    desenhar um retângulo com o mouse. Retorna (x, y, w, h) ou None.
    """

    def __init__(self, parent: Optional[tk.Misc] = None) -> None:
        self.parent = parent
        self.start_x: int = 0
        self.start_y: int = 0
        self.end_x: int = 0
        self.end_y: int = 0
        self.result: Optional[dict] = None
        self._rect_id: int | None = None

    def select(self) -> Optional[dict]:
        """Exibe a janela de seleção e retorna a região ou None se cancelado."""
        # IMPORTANTE: quando há uma janela principal (parent), usamos um
        # Toplevel + wait_window em vez de um novo tk.Tk()/mainloop().
        # Criar um segundo root Tk com mainloop aninhado corrompe o estado
        # do interpretador Tcl e faz a janela principal nunca mais voltar.
        owns_root = self.parent is None
        if owns_root:
            root = tk.Tk()
        else:
            root = tk.Toplevel(self.parent)
        root.attributes("-fullscreen", True)
        root.attributes("-alpha", 0.25)
        root.attributes("-topmost", True)
        root.configure(bg="black")
        root.title("Selecione a região - Arraste e solte")

        canvas = tk.Canvas(root, cursor="crosshair", bg="black", highlightthickness=0)
        canvas.pack(fill=tk.BOTH, expand=True)

        label = tk.Label(
            root,
            text="Arraste para selecionar a região | ESC para cancelar",
            fg="white",
            bg="black",
            font=("Arial", 14, "bold"),
        )
        label.place(relx=0.5, rely=0.02, anchor="n")

        selector = self

        def on_press(event: tk.Event) -> None:
            selector.start_x = event.x_root
            selector.start_y = event.y_root
            if selector._rect_id:
                canvas.delete(selector._rect_id)

        def on_drag(event: tk.Event) -> None:
            if selector._rect_id:
                canvas.delete(selector._rect_id)
            selector._rect_id = canvas.create_rectangle(
                selector.start_x, selector.start_y,
                event.x_root, event.y_root,
                outline="red", width=2, fill="red",
            )

        def on_release(event: tk.Event) -> None:
            selector.end_x = event.x_root
            selector.end_y = event.y_root
            x1 = min(selector.start_x, selector.end_x)
            y1 = min(selector.start_y, selector.end_y)
            x2 = max(selector.start_x, selector.end_x)
            y2 = max(selector.start_y, selector.end_y)
            w = x2 - x1
            h = y2 - y1
            if w > 5 and h > 5:
                selector.result = {"x": x1, "y": y1, "width": w, "height": h}
            root.destroy()

        def on_escape(event: tk.Event) -> None:
            selector.result = None
            root.destroy()

        canvas.bind("<ButtonPress-1>", on_press)
        canvas.bind("<B1-Motion>", on_drag)
        canvas.bind("<ButtonRelease-1>", on_release)
        root.bind("<Escape>", on_escape)

        if owns_root:
            root.mainloop()
        else:
            # Garante foco/captura de eventos do overlay e bloqueia até fechar,
            # sem iniciar um segundo mainloop.
            try:
                root.grab_set()
            except tk.TclError:
                pass
            root.focus_force()
            self.parent.wait_window(root)
        return self.result


def region_to_tuple(region: dict) -> tuple[int, int, int, int]:
    """Converte dicionário de região para tupla (x, y, w, h)."""
    return (region["x"], region["y"], region["width"], region["height"])


def sleep_interruptible(seconds: float, stop_flag_fn) -> bool:
    """
    Dorme por `seconds` mas pode ser interrompido.
    stop_flag_fn deve retornar True quando o bot parar.
    Retorna True se interrompido, False se dormiu completamente.
    """
    interval = 0.05
    elapsed = 0.0
    while elapsed < seconds:
        if stop_flag_fn():
            return True
        time.sleep(min(interval, seconds - elapsed))
        elapsed += interval
    return False


def clamp(value: float, minimum: float, maximum: float) -> float:
    """Limita value entre minimum e maximum."""
    return max(minimum, min(maximum, value))
