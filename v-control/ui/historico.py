from tkinter import ttk, filedialog, messagebox
import customtkinter as ctk
from ui.theme import CORES, FONT_FAMILY


class HistoricoView(ctk.CTkFrame):
    """Histórico comercial de acessos com busca, filtro Entrada/Saída e exportação para CSV."""

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app

        # Barra de filtros
        top = ctk.CTkFrame(self, fg_color=CORES["bg_card"], corner_radius=12, border_width=1, border_color=CORES["border"])
        top.pack(fill="x", pady=(0, 12))

        self.ent_busca = ctk.CTkEntry(top, placeholder_text="Buscar por placa, morador, unidade, câmera ou data...", width=360, height=36)
        self.ent_busca.pack(side="left", padx=14, pady=12)
        self.ent_busca.bind("<KeyRelease>", lambda e: self.atualizar())

        self.seg_tipo = ctk.CTkSegmentedButton(
            top,
            values=["TODOS", "ENTRADA", "SAÍDA"],
            command=lambda _: self.atualizar(),
            height=34,
        )
        self.seg_tipo.set("TODOS")
        self.seg_tipo.pack(side="left", padx=8, pady=12)

        ctk.CTkButton(
            top,
            text="Exportar CSV",
            width=130,
            height=34,
            fg_color=CORES["blue"],
            hover_color=CORES["blue_hover"],
            font=(FONT_FAMILY, 12, "bold"),
            command=self.exportar_csv,
        ).pack(side="right", padx=14, pady=12)

        ctk.CTkButton(
            top,
            text="Atualizar",
            width=100,
            height=34,
            fg_color=CORES["accent"],
            hover_color=CORES["accent_hover"],
            font=(FONT_FAMILY, 12, "bold"),
            command=self.atualizar,
        ).pack(side="right", padx=(0, 6), pady=12)

        # Container da tabela
        self.card_tabela = ctk.CTkFrame(self, fg_color=CORES["bg_card"], corner_radius=14, border_width=1, border_color=CORES["border"])
        self.card_tabela.pack(fill="both", expand=True)

        self._configurar_estilo_treeview()

        colunas = ("ID", "Placa", "Movimento", "Data", "Horario", "Camera", "Confianca", "Categoria", "Vinculo")
        self.tree = ttk.Treeview(self.card_tabela, columns=colunas, show="headings", style="VControl.Treeview")

        specs = {
            "ID": ("ID", 52, "center"),
            "Placa": ("Placa", 100, "center"),
            "Movimento": ("Movimento", 96, "center"),
            "Data": ("Data", 96, "center"),
            "Horario": ("Horário", 86, "center"),
            "Camera": ("Câmera / Portão", 180, "w"),
            "Confianca": ("OCR", 72, "center"),
            "Categoria": ("Tipo", 96, "center"),
            "Vinculo": ("Vínculo / Condutor", 300, "w"),
        }
        for col, (titulo, larg, anchor) in specs.items():
            self.tree.heading(col, text=titulo)
            self.tree.column(col, width=larg, anchor=anchor)

        sb = ttk.Scrollbar(self.card_tabela, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True, padx=(12, 0), pady=12)
        sb.pack(side="right", fill="y", padx=(0, 8), pady=12)

        self.atualizar()

    def _configurar_estilo_treeview(self):
        modo_escuro = ctk.get_appearance_mode().lower() == "dark"
        bg = "#131C31" if modo_escuro else "#FFFFFF"
        fg = "#F8FAFC" if modo_escuro else "#0F172A"
        hd_bg = "#1E293B" if modo_escuro else "#E2E8F0"
        sel_bg = "#0D9488"

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("VControl.Treeview", background=bg, foreground=fg, fieldbackground=bg, rowheight=32, borderwidth=0, font=(FONT_FAMILY, 10))
        style.configure("VControl.Treeview.Heading", background=hd_bg, foreground=fg, relief="flat", font=(FONT_FAMILY, 10, "bold"))
        style.map("VControl.Treeview", background=[("selected", sel_bg)], foreground=[("selected", "#FFFFFF")])

    def atualizar(self):
        self._configurar_estilo_treeview()
        for item in self.tree.get_children():
            self.tree.delete(item)

        filtro_txt = self.ent_busca.get()
        filtro_tipo = self.seg_tipo.get()
        linhas = self.app.db.listar_registros(filtro_texto=filtro_txt, filtro_tipo=filtro_tipo)
        for row in linhas:
            id_r, placa, tipo, data, hora, camera, conf, cat, vinculo = row
            self.tree.insert("", "end", values=(id_r, placa, tipo, data, hora, camera, f"{conf * 100:.0f}%", cat, vinculo))

    def exportar_csv(self):
        caminho = filedialog.asksaveasfilename(
            title="Exportar Histórico de Acessos",
            defaultextension=".csv",
            filetypes=[("Planilha CSV", "*.csv")],
            initialfile="historico_vcontrol.csv",
        )
        if not caminho:
            return
        qtd = self.app.db.exportar_registros_csv(caminho, filtro_texto=self.ent_busca.get(), filtro_tipo=self.seg_tipo.get())
        messagebox.showinfo("Exportação Concluída", f"{qtd} registro(s) exportado(s) com sucesso para:\n{caminho}")
