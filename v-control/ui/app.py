import customtkinter as ctk

from config import AppConfig
from database import DatabaseManager
from camera_manager import CameraStream
from lpr_engine import LPREngine
from ui.theme import CORES, FONT_FAMILY
from ui.monitoramento import MonitoramentoView
from ui.historico import HistoricoView
from ui.moradores import MoradoresView
from ui.configuracoes import ConfiguracoesView


class VControlCommercialApp(ctk.CTk):
    """Aplicação comercial V-Control em CustomTkinter com suporte a 1 ou 2 câmeras (Entrada/Saída)."""

    def __init__(self):
        super().__init__()
        self.cfg = AppConfig.carregar()
        ctk.set_appearance_mode(self.cfg.tema_aparencia)
        ctk.set_default_color_theme("blue")

        self.title("V-Control — Controle de Acesso Veicular Inteligente")
        self.geometry("1320x820")
        self.minsize(1160, 740)
        self.configure(fg_color=CORES["bg_app"])

        self.db = DatabaseManager()
        self.lpr = LPREngine(self.db.placas_cache)
        self.cameras = {}
        self.tela_ativa = "monitoramento"
        self.nav_buttons = {}

        self._iniciar_cameras()
        self._construir_layout()

        # Carrega e aquece os modelos IA em background sem travar a abertura da interface
        self.lpr.inicializar_async(on_ready=self._ao_ia_pronta)

        # Atalho de teclado [Espaço] para disparar leitura instantânea no Monitoramento
        self.bind("<space>", self._atalho_espaco)
        self.protocol("WM_DELETE_WINDOW", self.ao_fechar)

        self.mostrar_tela("monitoramento")
        self.views["monitoramento"].iniciar_loop()

    def _iniciar_cameras(self):
        for stream in self.cameras.values():
            stream.parar()
        self.cameras.clear()

        w, h = self.cfg.parse_resolucao()
        if self.cfg.modo_operacao == "duplo":
            rotulo1 = self.cfg.cam1_rotulo or "Portão de Entrada"
            rotulo2 = self.cfg.cam2_rotulo or "Portão de Saída"
            self.cameras["cam1"] = CameraStream(
                "cam1", rotulo1, self.cfg.cam1_tipo, self.cfg.cam1_fonte, w, h, self.cfg.fps_alvo, tipo_movimento_fixo="ENTRADA"
            )
            self.cameras["cam2"] = CameraStream(
                "cam2", rotulo2, self.cfg.cam2_tipo, self.cfg.cam2_fonte, w, h, self.cfg.fps_alvo, tipo_movimento_fixo="SAÍDA"
            )
        else:
            rotulo1 = self.cfg.cam1_rotulo or "Portão Principal (Entrada / Saída)"
            self.cameras["cam1"] = CameraStream(
                "cam1", rotulo1, self.cfg.cam1_tipo, self.cfg.cam1_fonte, w, h, self.cfg.fps_alvo, tipo_movimento_fixo=None
            )

        for stream in self.cameras.values():
            stream.iniciar()

    def _construir_layout(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # --- SIDEBAR LATERAL ---
        self.sidebar = ctk.CTkFrame(self, width=230, fg_color=CORES["bg_sidebar"], corner_radius=0, border_width=1, border_color=CORES["border"])
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)

        brand = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        brand.pack(fill="x", padx=20, pady=(24, 18))
        ctk.CTkLabel(brand, text="V-CONTROL", font=(FONT_FAMILY, 24, "bold"), text_color=CORES["accent"]).pack(anchor="w")
        ctk.CTkLabel(brand, text="Edição Comercial • LPR", font=(FONT_FAMILY, 11.5), text_color=CORES["text_muted"]).pack(anchor="w")

        itens_nav = [
            ("monitoramento", "Monitoramento Ao Vivo"),
            ("historico", "Histórico de Acessos"),
            ("moradores", "Moradores e Condutores"),
            ("configuracoes", "Configurações"),
        ]
        for chave, texto in itens_nav:
            btn = ctk.CTkButton(
                self.sidebar,
                text=texto,
                height=42,
                corner_radius=10,
                anchor="w",
                font=(FONT_FAMILY, 13, "bold"),
                fg_color="transparent",
                text_color=CORES["text"],
                hover_color=CORES["bg_card_alt"],
                command=lambda k=chave: self.mostrar_tela(k),
            )
            btn.pack(fill="x", padx=14, pady=4)
            self.nav_buttons[chave] = btn

        # Rodapé da sidebar (status do motor IA e modo de câmeras)
        status_box = ctk.CTkFrame(self.sidebar, fg_color=CORES["bg_card_alt"], corner_radius=10)
        status_box.pack(side="bottom", fill="x", padx=14, pady=16)

        self.lbl_modo_sidebar = ctk.CTkLabel(status_box, text=self._texto_modo(), font=(FONT_FAMILY, 11, "bold"), text_color=CORES["accent"])
        self.lbl_modo_sidebar.pack(anchor="w", padx=12, pady=(10, 2))

        self.lbl_ia_status = ctk.CTkLabel(status_box, text="IA: Carregando modelos...", font=(FONT_FAMILY, 10.5), text_color=CORES["warning"], wraplength=180, justify="left")
        self.lbl_ia_status.pack(anchor="w", padx=12, pady=(0, 10))

        # --- ÁREA PRINCIPAL ---
        self.main_area = ctk.CTkFrame(self, fg_color="transparent")
        self.main_area.grid(row=0, column=1, sticky="nsew", padx=20, pady=16)
        self.main_area.grid_rowconfigure(1, weight=1)
        self.main_area.grid_columnconfigure(0, weight=1)

        # Header superior
        header = ctk.CTkFrame(self.main_area, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 12))

        self.lbl_titulo_pagina = ctk.CTkLabel(header, text="Monitoramento Ao Vivo", font=(FONT_FAMILY, 22, "bold"), text_color=CORES["text"])
        self.lbl_titulo_pagina.pack(side="left")

        self.lbl_condominio = ctk.CTkLabel(header, text=self.cfg.nome_condominio, font=(FONT_FAMILY, 13, "bold"), text_color=CORES["text_muted"])
        self.lbl_condominio.pack(side="right")

        # Container de views
        self.content = ctk.CTkFrame(self.main_area, fg_color="transparent")
        self.content.grid(row=1, column=0, sticky="nsew")
        self.content.grid_rowconfigure(0, weight=1)
        self.content.grid_columnconfigure(0, weight=1)

        self.views = {
            "monitoramento": MonitoramentoView(self.content, self),
            "historico": HistoricoView(self.content, self),
            "moradores": MoradoresView(self.content, self),
            "configuracoes": ConfiguracoesView(self.content, self),
        }
        for v in self.views.values():
            v.grid(row=0, column=0, sticky="nsew")

    def _texto_modo(self) -> str:
        return "Modo: 2 Câmeras (Entrada + Saída)" if self.cfg.modo_operacao == "duplo" else "Modo: 1 Câmera (Entrada/Saída)"

    def _ao_ia_pronta(self, ok: bool, erro: str):
        def _atualizar_ui():
            if ok:
                self.lbl_ia_status.configure(
                    text=f"IA Pronta: YOLO ({self.lpr.backend_yolo}) + fast-plate-ocr",
                    text_color=CORES["success"],
                )
            else:
                self.lbl_ia_status.configure(text=f"Erro IA: {erro[:65]}", text_color=CORES["danger"])
        self.after(0, _atualizar_ui)

    def mostrar_tela(self, chave: str):
        self.tela_ativa = chave
        titulos = {
            "monitoramento": "Monitoramento Ao Vivo",
            "historico": "Histórico de Acessos",
            "moradores": "Moradores e Condutores",
            "configuracoes": "Configurações do Sistema",
        }
        self.lbl_titulo_pagina.configure(text=titulos.get(chave, "V-Control"))

        for k, btn in self.nav_buttons.items():
            if k == chave:
                btn.configure(fg_color=CORES["accent"], text_color="#FFFFFF", hover_color=CORES["accent_hover"])
            else:
                btn.configure(fg_color="transparent", text_color=CORES["text"], hover_color=CORES["bg_card_alt"])

        self.views[chave].tkraise()
        if chave == "historico":
            self.views["historico"].atualizar()
        elif chave == "moradores":
            self.views["moradores"].atualizar()
        elif chave == "monitoramento":
            self.views["monitoramento"].atualizar_kpis()

    def aplicar_configuracoes(self):
        ctk.set_appearance_mode(self.cfg.tema_aparencia)
        self.lbl_condominio.configure(text=self.cfg.nome_condominio)
        self.lbl_modo_sidebar.configure(text=self._texto_modo())
        self._iniciar_cameras()
        self.views["monitoramento"].reconstruir_cameras()
        self.views["historico"].atualizar()

    def _atalho_espaco(self, event):
        if self.tela_ativa == "monitoramento":
            # Não dispara se o foco estiver num campo de texto
            foco = self.focus_get()
            if foco and foco.winfo_class() in ("Entry", "Text"):
                return
            self.views["monitoramento"].disparar_leitura_manual()

    def ao_fechar(self):
        self.views["monitoramento"].parar_loop()
        for stream in self.cameras.values():
            stream.parar()
        self.lpr.encerrar()
        self.destroy()
