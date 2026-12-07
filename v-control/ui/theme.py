from pathlib import Path
from PIL import Image, ImageDraw, ImageOps
import customtkinter as ctk

# Paleta adaptativa (Light, Dark) compatível com CustomTkinter
CORES = {
    "bg_app": ("#F1F5F9", "#0B1120"),
    "bg_sidebar": ("#FFFFFF", "#0F172A"),
    "bg_card": ("#FFFFFF", "#131C31"),
    "bg_card_alt": ("#F8FAFC", "#1E293B"),
    "border": ("#CBD5E1", "#24324A"),
    "text": ("#0F172A", "#F8FAFC"),
    "text_muted": ("#64748B", "#94A3B8"),
    "accent": ("#0D9488", "#14B8A6"),
    "accent_hover": ("#0F766E", "#0D9488"),
    "blue": ("#0284C7", "#38BDF8"),
    "blue_hover": ("#0369A1", "#0284C7"),
    "success": ("#059669", "#10B981"),
    "warning": ("#D97706", "#F59E0B"),
    "danger": ("#DC2626", "#EF4444"),
    "danger_hover": ("#B91C1C", "#DC2626"),
}

FONT_FAMILY = "Segoe UI"


def criar_avatar_ctk(foto_path: Path = None, tamanho=(96, 96), cor_borda="#14B8A6") -> ctk.CTkImage:
    """Cria uma imagem de condutor com cantos arredondados e borda sutil em CTkImage."""
    w, h = tamanho
    img = None
    if foto_path and Path(foto_path).exists():
        try:
            img = Image.open(foto_path).convert("RGBA")
            img = ImageOps.fit(img, tamanho, Image.Resampling.LANCZOS)
        except Exception:
            img = None

    if img is None:
        img = Image.new("RGBA", tamanho, "#1E293B")
        draw = ImageDraw.Draw(img)
        cx = w // 2
        draw.ellipse((cx - int(w * 0.17), int(h * 0.18), cx + int(w * 0.17), int(h * 0.52)), fill="#64748B")
        draw.pieslice((cx - int(w * 0.34), int(h * 0.56), cx + int(w * 0.34), int(h * 1.15)), start=180, end=360, fill="#64748B")

    # Máscara arredondada
    mask = Image.new("L", tamanho, 0)
    mdraw = ImageDraw.Draw(mask)
    mdraw.rounded_rectangle((0, 0, w - 1, h - 1), radius=14, fill=255)
    out = Image.new("RGBA", tamanho, (0, 0, 0, 0))
    out.paste(img, (0, 0), mask)

    bdraw = ImageDraw.Draw(out)
    bdraw.rounded_rectangle((1, 1, w - 2, h - 2), radius=14, outline=cor_borda, width=2)
    return ctk.CTkImage(light_image=out, dark_image=out, size=tamanho)
