from tkinter import messagebox
import customtkinter as ctk
from ui.theme import CORES, FONT_FAMILY


class ConfiguracoesView(ctk.CTkScrollableFrame):
    """Tela comercial de configurações: Caso 1 (1 Câmera) vs Caso 2 (2 Câmeras), USB/RTSP, LPR e Tema."""

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        cfg = self.app.cfg

        # --- CARD 1: CENÁRIO DE PORTARIA (CASO 1 vs CASO 2) ---
        c1 = self._card("CENÁRIO DE CÂMERAS E PORTARIA", "Escolha se o condomínio opera com 1 portão (Entrada/Saída) ou 2 portões dedicados (Entrada + Saída):")

        self.var_modo = ctk.StringVar(value=cfg.modo_operacao)
        row_modo = ctk.CTkFrame(c1, fg_color="transparent")
        row_modo.pack(fill="x", padx=16, pady=(4, 14))

        ctk.CTkRadioButton(
            row_modo,
            text="Caso 1 — Portão Único (1 Câmera faz Entrada / Saída)",
            variable=self.var_modo,
            value="unico",
            font=(FONT_FAMILY, 13, "bold"),
            command=self._atualizar_visibilidade_cam2,
        ).pack(side="left", padx=(0, 28))

        ctk.CTkRadioButton(
            row_modo,
            text="Caso 2 — Portão Duplo (Câmera 1 = Entrada | Câmera 2 = Saída)",
            variable=self.var_modo,
            value="duplo",
            font=(FONT_FAMILY, 13, "bold"),
            command=self._atualizar_visibilidade_cam2,
        ).pack(side="left")

        # --- CARD 2: CÂMERA 1 ---
        self.card_cam1 = self._card("CÂMERA 1 (ENTRADA / SAÍDA OU ENTRADA DEDICADA)", "Aceita índice USB local (ex.: 0) ou endereço de câmera IP/RTSP (ex.: rtsp://usuario:senha@192.168.1.10:554/...)")
        self.cam1_tipo, self.cam1_fonte, self.cam1_rotulo = self._campos_camera(
            self.card_cam1, cfg.cam1_tipo, cfg.cam1_fonte, cfg.cam1_rotulo
        )

        # --- CARD 3: CÂMERA 2 (ATIVA NO CASO 2) ---
        self.card_cam2 = self._card("CÂMERA 2 (SAÍDA DEDICADA — ATIVA NO CASO 2)", "Configure a segunda câmera quando o modo Portão Duplo estiver selecionado:")
        self.cam2_tipo, self.cam2_fonte, self.cam2_rotulo = self._campos_camera(
            self.card_cam2, cfg.cam2_tipo, cfg.cam2_fonte, cfg.cam2_rotulo
        )

        # --- CARD 4: PARÂMETROS DE VÍDEO, IA E CONDÔMINIO ---
        c4 = self._card("PARÂMETROS DE VISÃO COMPUTACIONAL E IDENTIDADE", "Ajuste o equilíbrio entre velocidade e precisão para o seu Mini PC:")

        grid = ctk.CTkFrame(c4, fg_color="transparent")
        grid.pack(fill="x", padx=16, pady=(4, 14))
        grid.grid_columnconfigure(1, weight=1)
        grid.grid_columnconfigure(3, weight=1)

        # Nome do condomínio
        ctk.CTkLabel(grid, text="Nome do Condomínio:", font=(FONT_FAMILY, 12, "bold")).grid(row=0, column=0, sticky="w", pady=6, padx=(0, 10))
        self.ent_condominio = ctk.CTkEntry(grid, height=34)
        self.ent_condominio.insert(0, cfg.nome_condominio)
        self.ent_condominio.grid(row=0, column=1, columnspan=3, sticky="ew", pady=6)

        # Resolução
        ctk.CTkLabel(grid, text="Resolução de Captura:", font=(FONT_FAMILY, 12, "bold")).grid(row=1, column=0, sticky="w", pady=6, padx=(0, 10))
        self.combo_res = ctk.CTkOptionMenu(grid, values=["640x480", "1280x720", "1920x1080"], height=34)
        self.combo_res.set(cfg.resolucao if cfg.resolucao in ("640x480", "1280x720", "1920x1080") else "1280x720")
        self.combo_res.grid(row=1, column=1, sticky="ew", pady=6, padx=(0, 20))

        # Modo de Detecção
        ctk.CTkLabel(grid, text="Disparo da Leitura LPR:", font=(FONT_FAMILY, 12, "bold")).grid(row=1, column=2, sticky="w", pady=6, padx=(0, 10))
        self.mapa_det = {
            "Automático (Movimento)": "movimento",
            "Contínuo": "continuo",
            "Manual (Botão)": "manual",
        }
        inv_det = {v: k for k, v in self.mapa_det.items()}
        self.combo_det = ctk.CTkOptionMenu(grid, values=list(self.mapa_det.keys()), height=34)
        self.combo_det.set(inv_det.get(cfg.modo_deteccao, "Automático (Movimento)"))
        self.combo_det.grid(row=1, column=3, sticky="ew", pady=6)

        # Confiança OCR
        ctk.CTkLabel(grid, text="Confiança Mínima OCR:", font=(FONT_FAMILY, 12, "bold")).grid(row=2, column=0, sticky="w", pady=6, padx=(0, 10))
        box_conf = ctk.CTkFrame(grid, fg_color="transparent")
        box_conf.grid(row=2, column=1, sticky="ew", pady=6, padx=(0, 20))
        self.lbl_conf_val = ctk.CTkLabel(box_conf, text=f"{int(round(cfg.confianca_ocr * 100))}%", width=44, font=(FONT_FAMILY, 12, "bold"), text_color=CORES["accent"])
        self.lbl_conf_val.pack(side="right")
        self.slider_conf = ctk.CTkSlider(
            box_conf, from_=20, to=95, number_of_steps=15,
            command=lambda v: self.lbl_conf_val.configure(text=f"{int(round(v))}%"),
        )
        self.slider_conf.set(int(round(cfg.confianca_ocr * 100)))
        self.slider_conf.pack(side="left", fill="x", expand=True, padx=(0, 8))

        # Tema
        ctk.CTkLabel(grid, text="Aparência da Interface:", font=(FONT_FAMILY, 12, "bold")).grid(row=2, column=2, sticky="w", pady=6, padx=(0, 10))
        self.combo_tema = ctk.CTkOptionMenu(grid, values=["Dark", "Light"], height=34)
        self.combo_tema.set(cfg.tema_aparencia if cfg.tema_aparencia in ("Dark", "Light") else "Dark")
        self.combo_tema.grid(row=2, column=3, sticky="ew", pady=6)

        # Cooldown de registro
        ctk.CTkLabel(grid, text="Cooldown entre registros (s):", font=(FONT_FAMILY, 12, "bold")).grid(row=3, column=0, sticky="w", pady=6, padx=(0, 10))
        self.ent_cooldown = ctk.CTkEntry(grid, height=34, width=100)
        self.ent_cooldown.insert(0, str(cfg.cooldown_registro_seg))
        self.ent_cooldown.grid(row=3, column=1, sticky="w", pady=6)

        # Botão salvar
        barra = ctk.CTkFrame(self, fg_color="transparent")
        barra.pack(fill="x", pady=(6, 20))

        ctk.CTkButton(
            barra,
            text="Salvar e Aplicar Configurações",
            width=240,
            height=40,
            corner_radius=10,
            fg_color=CORES["accent"],
            hover_color=CORES["accent_hover"],
            font=(FONT_FAMILY, 13, "bold"),
            command=self.salvar,
        ).pack(side="left")

        self.lbl_feedback = ctk.CTkLabel(barra, text="As configurações são gravadas automaticamente em vcontrol_config.json.", font=(FONT_FAMILY, 12), text_color=CORES["text_muted"])
        self.lbl_feedback.pack(side="left", padx=16)

        self._atualizar_visibilidade_cam2()

    def _card(self, titulo: str, subtitulo: str):
        card = ctk.CTkFrame(self, fg_color=CORES["bg_card"], corner_radius=14, border_width=1, border_color=CORES["border"])
        card.pack(fill="x", pady=(0, 14))
        ctk.CTkLabel(card, text=titulo, font=(FONT_FAMILY, 13, "bold"), text_color=CORES["accent"]).pack(anchor="w", padx=16, pady=(14, 2))
        ctk.CTkLabel(card, text=subtitulo, font=(FONT_FAMILY, 11.5), text_color=CORES["text_muted"]).pack(anchor="w", padx=16, pady=(0, 8))
        return card

    def _campos_camera(self, parent, tipo_init, fonte_init, rotulo_init):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=(2, 14))

        seg_tipo = ctk.CTkSegmentedButton(row, values=["USB Local", "IP / RTSP"], height=34)
        seg_tipo.set("IP / RTSP" if tipo_init == "rtsp" else "USB Local")
        seg_tipo.pack(side="left", padx=(0, 12))

        ent_fonte = ctk.CTkEntry(row, placeholder_text="Índice USB (0, 1) ou URL rtsp://...", width=360, height=34)
        ent_fonte.insert(0, str(fonte_init))
        ent_fonte.pack(side="left", fill="x", expand=True, padx=(0, 12))

        ent_rotulo = ctk.CTkEntry(row, placeholder_text="Rótulo do portão", width=240, height=34)
        ent_rotulo.insert(0, str(rotulo_init))
        ent_rotulo.pack(side="left")
        return seg_tipo, ent_fonte, ent_rotulo

    def _atualizar_visibilidade_cam2(self):
        ativo = self.var_modo.get() == "duplo"
        estado = "normal" if ativo else "disabled"
        self.cam2_tipo.configure(state=estado)
        self.cam2_fonte.configure(state=estado)
        self.cam2_rotulo.configure(state=estado)

    def salvar(self):
        cfg = self.app.cfg
        cfg.modo_operacao = self.var_modo.get()
        cfg.cam1_tipo = "rtsp" if self.cam1_tipo.get() == "IP / RTSP" else "usb"
        cfg.cam1_fonte = self.cam1_fonte.get().strip() or "0"
        cfg.cam1_rotulo = self.cam1_rotulo.get().strip() or ("Portão de Entrada" if cfg.modo_operacao == "duplo" else "Portão Principal (Entrada / Saída)")

        cfg.cam2_tipo = "rtsp" if self.cam2_tipo.get() == "IP / RTSP" else "usb"
        cfg.cam2_fonte = self.cam2_fonte.get().strip() or "1"
        cfg.cam2_rotulo = self.cam2_rotulo.get().strip() or "Portão de Saída"

        cfg.nome_condominio = self.ent_condominio.get().strip() or "V-Control Portaria Inteligente"
        cfg.resolucao = self.combo_res.get()
        cfg.modo_deteccao = self.mapa_det.get(self.combo_det.get(), "movimento")
        cfg.confianca_ocr = round(float(self.slider_conf.get()) / 100.0, 2)
        cfg.tema_aparencia = self.combo_tema.get()

        try:
            cfg.cooldown_registro_seg = max(5, min(600, int(self.ent_cooldown.get())))
        except Exception:
            cfg.cooldown_registro_seg = 45

        cfg.salvar()
        self.app.aplicar_configuracoes()
        self.lbl_feedback.configure(text="Configurações aplicadas e salvas com sucesso!", text_color=CORES["success"])
        messagebox.showinfo("V-Control", "Configurações salvas e aplicadas com sucesso!")
