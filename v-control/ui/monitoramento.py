import queue
import time
import cv2
from PIL import Image
import customtkinter as ctk

from ui.theme import CORES, FONT_FAMILY, criar_avatar_ctk


class CameraCard(ctk.CTkFrame):
    """Card visual de uma câmera ao vivo com badge de função (Entrada / Saída), FPS e disparo manual."""

    def __init__(self, master, cam_id: str, rotulo: str, badge_texto: str, badge_cor: str, on_ler_agora):
        super().__init__(master, fg_color=CORES["bg_card"], corner_radius=14, border_width=1, border_color=CORES["border"])
        self.cam_id = cam_id
        self.rotulo = rotulo
        self._ctk_img = None

        # Cabeçalho do card de vídeo
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(12, 8))

        self.badge = ctk.CTkLabel(
            top,
            text=badge_texto,
            fg_color=badge_cor,
            text_color="#FFFFFF",
            corner_radius=8,
            font=(FONT_FAMILY, 11, "bold"),
            padx=10,
            pady=3,
        )
        self.badge.pack(side="left")

        self.lbl_rotulo = ctk.CTkLabel(top, text=rotulo, font=(FONT_FAMILY, 13, "bold"), text_color=CORES["text"])
        self.lbl_rotulo.pack(side="left", padx=(10, 8))

        self.btn_ler = ctk.CTkButton(
            top,
            text="Ler Placa Agora",
            width=120,
            height=28,
            corner_radius=8,
            fg_color=CORES["accent"],
            hover_color=CORES["accent_hover"],
            font=(FONT_FAMILY, 12, "bold"),
            command=lambda: on_ler_agora(self.cam_id),
        )
        self.btn_ler.pack(side="right")

        self.lbl_fps = ctk.CTkLabel(top, text="Conectando...", font=(FONT_FAMILY, 11), text_color=CORES["text_muted"])
        self.lbl_fps.pack(side="right", padx=(0, 10))

        # Área do vídeo
        self.video_box = ctk.CTkFrame(self, fg_color="#050810", corner_radius=10)
        self.video_box.pack(fill="both", expand=True, padx=14, pady=(0, 10))

        self.lbl_video = ctk.CTkLabel(
            self.video_box,
            text="Aguardando sinal de vídeo da câmera...",
            text_color="#94A3B8",
            font=(FONT_FAMILY, 13),
        )
        self.lbl_video.pack(fill="both", expand=True, padx=4, pady=4)

        # Rodapé de status da câmera
        footer = ctk.CTkFrame(self, fg_color=CORES["bg_card_alt"], corner_radius=8)
        footer.pack(fill="x", padx=14, pady=(0, 12))

        self.lbl_status = ctk.CTkLabel(
            footer,
            text="Monitorando — aguardando aproximação de veículo",
            font=(FONT_FAMILY, 12, "bold"),
            text_color=CORES["text_muted"],
            anchor="w",
        )
        self.lbl_status.pack(side="left", padx=10, pady=6)

        self.lbl_latencia = ctk.CTkLabel(footer, text="", font=(FONT_FAMILY, 11), text_color=CORES["text_muted"])
        self.lbl_latencia.pack(side="right", padx=10, pady=6)

    def atualizar_frame(self, frame_bgr, tamanho_exibicao):
        w, h = tamanho_exibicao
        frame_res = cv2.resize(frame_bgr, (w, h), interpolation=cv2.INTER_LINEAR)
        rgb = cv2.cvtColor(frame_res, cv2.COLOR_BGR2RGB)
        pil_img = Image.fromarray(rgb)
        self._ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(w, h))
        self.lbl_video.configure(image=self._ctk_img, text="")

    def mostrar_offline(self, msg="Câmera offline — tentando reconectar..."):
        self._ctk_img = None
        self.lbl_video.configure(image="", text=msg)
        self.lbl_fps.configure(text="Offline", text_color=CORES["danger"])
        self.lbl_status.configure(text="Sem sinal de vídeo", text_color=CORES["danger"])


class MonitoramentoView(ctk.CTkFrame):
    """Tela principal ao vivo adaptativa para Caso 1 (1 Câmera) ou Caso 2 (2 Câmeras: Entrada + Saída)."""

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.cam_cards = {}
        self.cam_states = {}  # cam_id -> dict de estado LPR
        self.fila_lpr = queue.Queue()
        self.fotos_refs = []
        self.placa_painel_atual = None
        self.ultimo_registro_placa = {}  # (placa, tipo) -> timestamp
        self._loop_id = None

        self._construir_kpis()

        self.body = ctk.CTkFrame(self, fg_color="transparent")
        self.body.pack(fill="both", expand=True, pady=(12, 0))
        self.body.grid_columnconfigure(0, weight=7)
        self.body.grid_columnconfigure(1, weight=3)
        self.body.grid_rowconfigure(0, weight=1)

        self.cameras_container = ctk.CTkFrame(self.body, fg_color="transparent")
        self.cameras_container.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        self._construir_painel_condutores()
        self.reconstruir_cameras()
        self.atualizar_kpis()

    def _construir_kpis(self):
        self.kpi_bar = ctk.CTkFrame(self, fg_color="transparent")
        self.kpi_bar.pack(fill="x")
        for col in range(4):
            self.kpi_bar.grid_columnconfigure(col, weight=1)

        self.kpi_labels = {}
        definicoes = [
            ("total_hoje", "ACESSOS HOJE", CORES["accent"]),
            ("entradas", "ENTRADAS HOJE", CORES["success"]),
            ("saidas", "SAÍDAS HOJE", CORES["blue"]),
            ("visitantes", "VISITANTES HOJE", CORES["warning"]),
        ]
        for idx, (chave, titulo, cor) in enumerate(definicoes):
            card = ctk.CTkFrame(self.kpi_bar, fg_color=CORES["bg_card"], corner_radius=12, border_width=1, border_color=CORES["border"])
            card.grid(row=0, column=idx, sticky="ew", padx=(0 if idx == 0 else 8, 0))
            ctk.CTkLabel(card, text=titulo, font=(FONT_FAMILY, 10.5, "bold"), text_color=CORES["text_muted"]).pack(anchor="w", padx=14, pady=(10, 0))
            lbl = ctk.CTkLabel(card, text="0", font=(FONT_FAMILY, 24, "bold"), text_color=cor)
            lbl.pack(anchor="w", padx=14, pady=(0, 10))
            self.kpi_labels[chave] = lbl

    def _construir_painel_condutores(self):
        self.painel_dir = ctk.CTkFrame(self.body, fg_color=CORES["bg_card"], corner_radius=14, border_width=1, border_color=CORES["border"])
        self.painel_dir.grid(row=0, column=1, sticky="nsew")

        header = ctk.CTkFrame(self.painel_dir, fg_color="transparent")
        header.pack(fill="x", padx=16, pady=(14, 6))

        ctk.CTkLabel(header, text="CONDUTORES AUTORIZADOS", font=(FONT_FAMILY, 14, "bold"), text_color=CORES["accent"]).pack(anchor="w")
        ctk.CTkLabel(
            header,
            text="Conferência visual em tempo real do veículo identificado:",
            font=(FONT_FAMILY, 11.5),
            text_color=CORES["text_muted"],
        ).pack(anchor="w", pady=(2, 0))

        self.box_placa_destaque = ctk.CTkFrame(self.painel_dir, fg_color=CORES["bg_card_alt"], corner_radius=10)
        self.box_placa_destaque.pack(fill="x", padx=16, pady=(6, 10))

        self.lbl_placa_grande = ctk.CTkLabel(self.box_placa_destaque, text="AGUARDANDO VEÍCULO", font=(FONT_FAMILY, 19, "bold"), text_color=CORES["text_muted"])
        self.lbl_placa_grande.pack(pady=(10, 2))

        self.lbl_origem_mov = ctk.CTkLabel(self.box_placa_destaque, text="Nenhuma leitura ativa no momento", font=(FONT_FAMILY, 11.5), text_color=CORES["text_muted"])
        self.lbl_origem_mov.pack(pady=(0, 10))

        self.scroll_condutores = ctk.CTkScrollableFrame(self.painel_dir, fg_color="transparent")
        self.scroll_condutores.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self._renderizar_condutores(None)

    def reconstruir_cameras(self):
        for w in self.cameras_container.winfo_children():
            w.destroy()
        self.cam_cards.clear()
        self.cam_states.clear()

        streams = self.app.cameras
        qtd = len(streams)
        self.cameras_container.grid_rowconfigure(0, weight=1)
        for c in range(2):
            self.cameras_container.grid_columnconfigure(c, weight=1 if c < qtd else 0)

        for idx, (cam_id, stream) in enumerate(streams.items()):
            if stream.tipo_movimento_fixo == "ENTRADA":
                badge_txt, badge_cor = "ENTRADA", "#059669"
            elif stream.tipo_movimento_fixo == "SAÍDA":
                badge_txt, badge_cor = "SAÍDA", "#0284C7"
            else:
                badge_txt, badge_cor = "ENTRADA / SAÍDA", "#0D9488"

            card = CameraCard(
                self.cameras_container,
                cam_id=cam_id,
                rotulo=stream.rotulo,
                badge_texto=badge_txt,
                badge_cor=badge_cor,
                on_ler_agora=self.disparar_leitura_manual,
            )
            padx = (0, 8) if (qtd == 2 and idx == 0) else ((8, 0) if (qtd == 2 and idx == 1) else (0, 0))
            card.grid(row=0, column=idx, sticky="nsew", padx=padx)
            self.cam_cards[cam_id] = card
            self.cam_states[cam_id] = {
                "em_andamento": False,
                "ultimo_disparo": 0.0,
                "forcar_agora": False,
                "placa": "",
                "confianca": 0.0,
                "bbox_norm": None,
                "expira_em": 0.0,
                "latencia_ms": 0.0,
            }

    def atualizar_kpis(self):
        stats = self.app.db.estatisticas_hoje()
        for k, lbl in self.kpi_labels.items():
            lbl.configure(text=str(stats.get(k, 0)))

    def disparar_leitura_manual(self, cam_id: str = None):
        if cam_id and cam_id in self.cam_states:
            self.cam_states[cam_id]["forcar_agora"] = True
        else:
            for st in self.cam_states.values():
                st["forcar_agora"] = True

    def iniciar_loop(self):
        if self._loop_id is None:
            self._tick()

    def parar_loop(self):
        if self._loop_id is not None:
            self.after_cancel(self._loop_id)
            self._loop_id = None

    def _executar_lpr_worker(self, cam_id: str, frame_bgr):
        cfg = self.app.cfg
        res = self.app.lpr.analisar_frame(frame_bgr, conf_yolo=cfg.confianca_yolo, conf_ocr=cfg.confianca_ocr)
        res["cam_id"] = cam_id
        self.fila_lpr.put(res)

    def _processar_fila_lpr(self, agora: float):
        try:
            while True:
                res = self.fila_lpr.get_nowait()
                cid = res["cam_id"]
                if cid not in self.cam_states:
                    continue
                st = self.cam_states[cid]
                st["em_andamento"] = False
                st["latencia_ms"] = res["latencia_ms"]

                if res["placa"]:
                    placa = res["placa"]
                    conf = res["confianca"]
                    st["placa"] = placa
                    st["confianca"] = conf
                    st["bbox_norm"] = res["bbox_norm"]
                    st["expira_em"] = agora + float(self.app.cfg.tempo_exibicao_placa_seg)
                    self._tratar_placa_identificada(cid, placa, conf, agora)
        except queue.Empty:
            pass

    def _tratar_placa_identificada(self, cam_id: str, placa: str, confianca: float, agora: float):
        stream = self.app.cameras.get(cam_id)
        if not stream:
            return
        condutores = self.app.db.buscar_condutores_por_placa(placa)
        if condutores:
            nomes = ", ".join(c[0] for c in condutores)
            unidade = condutores[0][1]
            veiculo = f" ({condutores[0][2]})" if condutores[0][2] else ""
            vinculo = f"Unidade {unidade}{veiculo} | {nomes}"
            categoria = "MORADOR"
        else:
            vinculo = "Visitante / Veículo não cadastrado"
            categoria = "VISITANTE"

        tipo_chave = stream.tipo_movimento_fixo or "AUTO"
        chave_cd = (placa, tipo_chave)
        ultimo_t = self.ultimo_registro_placa.get(chave_cd, 0.0)
        tipo_final = stream.tipo_movimento_fixo

        if agora - ultimo_t >= float(self.app.cfg.cooldown_registro_seg):
            tipo_final = self.app.db.registrar_movimento(
                placa=placa,
                vinculo=vinculo,
                categoria=categoria,
                camera=stream.rotulo,
                confianca=confianca,
                tipo_fixo=stream.tipo_movimento_fixo,
            )
            self.ultimo_registro_placa[chave_cd] = agora
            self.atualizar_kpis()
        elif not tipo_final:
            tipo_final = self.app.db.inferir_tipo_movimento(placa)

        self._renderizar_condutores({
            "placa": placa,
            "condutores": condutores,
            "tipo": tipo_final,
            "camera": stream.rotulo,
            "confianca": confianca,
            "categoria": categoria,
        })

    def _renderizar_condutores(self, dados):
        for w in self.scroll_condutores.winfo_children():
            w.destroy()
        self.fotos_refs.clear()

        if not dados:
            self.placa_painel_atual = None
            self.lbl_placa_grande.configure(text="AGUARDANDO VEÍCULO", text_color=CORES["text_muted"])
            self.lbl_origem_mov.configure(text="Detecção pronta • Aproxime uma placa ou clique em 'Ler Placa Agora'", text_color=CORES["text_muted"])
            box = ctk.CTkFrame(self.scroll_condutores, fg_color=CORES["bg_card_alt"], corner_radius=12)
            box.pack(fill="both", expand=True, padx=4, pady=8)
            ctk.CTkLabel(
                box,
                text="Nenhum veículo em validação.\n\nQuando uma placa for reconhecida,\nas fotos dos condutores autorizados\naparecerão aqui automaticamente.",
                font=(FONT_FAMILY, 13),
                text_color=CORES["text_muted"],
                justify="center",
            ).pack(expand=True, padx=16, pady=48)
            return

        placa = dados["placa"]
        condutores = dados["condutores"]
        tipo = dados["tipo"]
        cam = dados["camera"]
        conf_pct = int(round(dados["confianca"] * 100))

        self.placa_painel_atual = placa
        cor_placa = CORES["success"] if condutores else CORES["warning"]
        self.lbl_placa_grande.configure(text=f"{placa}  •  {tipo}", text_color=cor_placa)
        self.lbl_origem_mov.configure(text=f"{cam}  |  Confiança OCR: {conf_pct}%", text_color=CORES["text"])

        if not condutores:
            alerta = ctk.CTkFrame(self.scroll_condutores, fg_color=CORES["bg_card_alt"], corner_radius=12, border_width=2, border_color=CORES["warning"])
            alerta.pack(fill="x", padx=4, pady=8)
            ctk.CTkLabel(alerta, text="VEÍCULO VISITANTE / NÃO CADASTRADO", font=(FONT_FAMILY, 13, "bold"), text_color=CORES["warning"]).pack(padx=14, pady=(16, 6))
            ctk.CTkLabel(
                alerta,
                text="Nenhum condutor autorizado encontrado para esta placa.\nRealize a identificação na portaria antes de liberar o acesso.",
                font=(FONT_FAMILY, 12),
                text_color=CORES["text"],
                wraplength=260,
                justify="center",
            ).pack(padx=14, pady=(0, 16))
            return

        for nome, unidade, veiculo, telefone, foto_path in condutores:
            card = ctk.CTkFrame(self.scroll_condutores, fg_color=CORES["bg_card_alt"], corner_radius=12, border_width=1, border_color=CORES["success"])
            card.pack(fill="x", padx=4, pady=6)

            caminho_abs = self.app.db.resolver_caminho_foto(foto_path)
            avatar = criar_avatar_ctk(caminho_abs, tamanho=(84, 84), cor_borda="#10B981")
            self.fotos_refs.append(avatar)

            ctk.CTkLabel(card, image=avatar, text="").pack(side="left", padx=12, pady=12)

            info = ctk.CTkFrame(card, fg_color="transparent")
            info.pack(side="left", fill="both", expand=True, padx=(0, 12), pady=10)
            ctk.CTkLabel(info, text="CONDUTOR AUTORIZADO", font=(FONT_FAMILY, 10, "bold"), text_color=CORES["success"]).pack(anchor="w")
            ctk.CTkLabel(info, text=nome, font=(FONT_FAMILY, 14, "bold"), text_color=CORES["text"], wraplength=180, justify="left").pack(anchor="w", pady=(2, 2))
            det = f"Unidade: {unidade}" + (f" • {veiculo}" if veiculo else "")
            ctk.CTkLabel(info, text=det, font=(FONT_FAMILY, 11.5), text_color=CORES["text_muted"], wraplength=180, justify="left").pack(anchor="w")
            if telefone:
                ctk.CTkLabel(info, text=f"Tel: {telefone}", font=(FONT_FAMILY, 11), text_color=CORES["text_muted"]).pack(anchor="w", pady=(2, 0))

    def _tick(self):
        # Só atualiza vídeo se esta tela estiver visível
        if self.app.tela_ativa != "monitoramento":
            self._loop_id = self.after(180, self._tick)
            return

        agora = time.time()
        self._processar_fila_lpr(agora)

        cfg = self.app.cfg
        qtd = len(self.app.cameras)
        tam_exib = (680, 440) if qtd == 1 else (410, 310)

        alguma_placa_ativa = False
        for cam_id, stream in self.app.cameras.items():
            card = self.cam_cards.get(cam_id)
            st = self.cam_states.get(cam_id)
            if not card or not st:
                continue

            online, frame, fps_real, mov_pct = stream.obter_estado()
            if not online or frame is None:
                card.mostrar_offline()
                continue

            card.lbl_fps.configure(text=f"{fps_real:.0f} FPS", text_color=CORES["success"])

            # Verifica se há placa válida em exibição nesta câmera
            if st["placa"] and agora < st["expira_em"]:
                alguma_placa_ativa = True
                if st["bbox_norm"]:
                    h_f, w_f = frame.shape[:2]
                    x1, y1, x2, y2 = st["bbox_norm"]
                    p1 = (int(x1 * w_f), int(y1 * h_f))
                    p2 = (int(x2 * w_f), int(y2 * h_f))
                    cv2.rectangle(frame, p1, p2, (16, 185, 129), 3)
                    cv2.putText(frame, f"{st['placa']} ({int(st['confianca']*100)}%)", (p1[0], max(28, p1[1] - 10)),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.85, (16, 185, 129), 2)
                card.lbl_status.configure(text=f"Placa confirmada: {st['placa']}", text_color=CORES["success"])
            else:
                if st["placa"]:
                    st["placa"] = ""
                    st["bbox_norm"] = None

                # Decide se dispara inferência LPR
                pode_disparar = (
                    self.app.lpr.pronto
                    and not st["em_andamento"]
                    and (agora - st["ultimo_disparo"] >= float(cfg.intervalo_leitura_seg))
                )
                deve_disparar = st["forcar_agora"] or (
                    cfg.modo_deteccao == "continuo"
                    or (cfg.modo_deteccao == "movimento" and mov_pct >= float(cfg.sensibilidade_movimento))
                )

                if pode_disparar and deve_disparar:
                    st["forcar_agora"] = False
                    st["em_andamento"] = True
                    st["ultimo_disparo"] = agora
                    card.lbl_status.configure(text="Analisando placa (YOLO + OCR)...", text_color=CORES["warning"])
                    self.app.lpr.executor.submit(self._executar_lpr_worker, cam_id, frame.copy())
                elif not self.app.lpr.pronto:
                    card.lbl_status.configure(text="Carregando modelos de IA...", text_color=CORES["warning"])
                elif not st["em_andamento"]:
                    modo_txt = "Movimento" if cfg.modo_deteccao == "movimento" else ("Contínuo" if cfg.modo_deteccao == "continuo" else "Manual")
                    card.lbl_status.configure(text=f"Pronto ({modo_txt} | mov: {mov_pct:.1f}%)", text_color=CORES["text_muted"])

            if st["latencia_ms"] > 0:
                card.lbl_latencia.configure(text=f"LPR: {st['latencia_ms']:.0f} ms")

            card.atualizar_frame(frame, tam_exib)

        if not alguma_placa_ativa and self.placa_painel_atual is not None:
            self._renderizar_condutores(None)

        self._loop_id = self.after(45, self._tick)
