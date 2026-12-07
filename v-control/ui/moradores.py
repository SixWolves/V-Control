import re
from pathlib import Path
from tkinter import ttk, filedialog, messagebox
import customtkinter as ctk
from ui.theme import CORES, FONT_FAMILY, criar_avatar_ctk


class MoradoresView(ctk.CTkFrame):
    """CRUD completo de Moradores e Condutores Autorizados com foto, múltiplos condutores por placa e busca."""

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.id_em_edicao = None
        self.foto_temp = ""
        self._avatar_ref = None
        self.padrao_antigo = re.compile(r"^[A-Z]{3}[0-9]{4}$")
        self.padrao_mercosul = re.compile(r"^[A-Z]{3}[0-9][A-Z][0-9]{2}$")

        # Formulário superior
        form = ctk.CTkFrame(self, fg_color=CORES["bg_card"], corner_radius=14, border_width=1, border_color=CORES["border"])
        form.pack(fill="x", pady=(0, 12))

        self.lbl_form_titulo = ctk.CTkLabel(
            form,
            text="CADASTRO DE MORADORES E CONDUTORES AUTORIZADOS (DUPLO CLIQUE NA TABELA PARA EDITAR)",
            font=(FONT_FAMILY, 12, "bold"),
            text_color=CORES["accent"],
        )
        self.lbl_form_titulo.pack(anchor="w", padx=16, pady=(12, 8))

        conteudo = ctk.CTkFrame(form, fg_color="transparent")
        conteudo.pack(fill="x", padx=16, pady=(0, 14))

        # Prévia da foto
        foto_col = ctk.CTkFrame(conteudo, fg_color="transparent")
        foto_col.pack(side="left", padx=(0, 16))

        self._avatar_ref = criar_avatar_ctk(None, tamanho=(86, 86), cor_borda="#14B8A6")
        self.lbl_preview = ctk.CTkLabel(foto_col, image=self._avatar_ref, text="")
        self.lbl_preview.pack()

        ctk.CTkButton(
            foto_col,
            text="Escolher Foto",
            width=100,
            height=28,
            fg_color=CORES["blue"],
            hover_color=CORES["blue_hover"],
            font=(FONT_FAMILY, 11, "bold"),
            command=self.escolher_foto,
        ).pack(pady=(6, 0))

        # Campos
        campos = ctk.CTkFrame(conteudo, fg_color="transparent")
        campos.pack(side="left", fill="both", expand=True)

        row1 = ctk.CTkFrame(campos, fg_color="transparent")
        row1.pack(fill="x", pady=(0, 8))

        self.ent_nome = ctk.CTkEntry(row1, placeholder_text="Nome completo do condutor *", width=260, height=34)
        self.ent_nome.pack(side="left", padx=(0, 8))

        self.ent_unidade = ctk.CTkEntry(row1, placeholder_text="Unidade / Apto *", width=140, height=34)
        self.ent_unidade.pack(side="left", padx=(0, 8))

        self.ent_placa = ctk.CTkEntry(row1, placeholder_text="Placa (ABC1D23) *", width=150, height=34)
        self.ent_placa.pack(side="left", padx=(0, 8))

        self.ent_veiculo = ctk.CTkEntry(row1, placeholder_text="Veículo / Cor", width=180, height=34)
        self.ent_veiculo.pack(side="left", padx=(0, 8))

        self.ent_telefone = ctk.CTkEntry(row1, placeholder_text="Telefone / WhatsApp", width=160, height=34)
        self.ent_telefone.pack(side="left")

        row2 = ctk.CTkFrame(campos, fg_color="transparent")
        row2.pack(fill="x")

        self.btn_salvar = ctk.CTkButton(
            row2,
            text="Salvar Novo Condutor",
            width=170,
            height=34,
            fg_color=CORES["accent"],
            hover_color=CORES["accent_hover"],
            font=(FONT_FAMILY, 12, "bold"),
            command=self.salvar,
        )
        self.btn_salvar.pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            row2,
            text="Editar Selecionado",
            width=140,
            height=34,
            fg_color=CORES["blue"],
            hover_color=CORES["blue_hover"],
            font=(FONT_FAMILY, 12, "bold"),
            command=self.carregar_edicao,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            row2,
            text="Limpar",
            width=90,
            height=34,
            fg_color=CORES["bg_card_alt"],
            text_color=CORES["text"],
            hover_color=CORES["border"],
            command=self.limpar,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            row2,
            text="Excluir Selecionado",
            width=145,
            height=34,
            fg_color=CORES["danger"],
            hover_color=CORES["danger_hover"],
            font=(FONT_FAMILY, 12, "bold"),
            command=self.excluir,
        ).pack(side="left")

        # Tabela + busca
        card_tb = ctk.CTkFrame(self, fg_color=CORES["bg_card"], corner_radius=14, border_width=1, border_color=CORES["border"])
        card_tb.pack(fill="both", expand=True)

        barra_busca = ctk.CTkFrame(card_tb, fg_color="transparent")
        barra_busca.pack(fill="x", padx=14, pady=(12, 6))

        self.ent_busca = ctk.CTkEntry(barra_busca, placeholder_text="Filtrar moradores por nome, placa, unidade ou veículo...", width=380, height=34)
        self.ent_busca.pack(side="left")
        self.ent_busca.bind("<KeyRelease>", lambda e: self.atualizar())

        self.lbl_total = ctk.CTkLabel(barra_busca, text="0 condutores cadastrados", font=(FONT_FAMILY, 12), text_color=CORES["text_muted"])
        self.lbl_total.pack(side="right")

        colunas = ("ID", "Nome", "Unidade", "Placa", "Veiculo", "Telefone", "Foto")
        self.tree = ttk.Treeview(card_tb, columns=colunas, show="headings", style="VControl.Treeview")
        specs = {
            "ID": ("ID", 52, "center"),
            "Nome": ("Condutor Autorizado", 240, "w"),
            "Unidade": ("Unidade", 110, "center"),
            "Placa": ("Placa", 110, "center"),
            "Veiculo": ("Veículo / Cor", 180, "w"),
            "Telefone": ("Telefone", 140, "center"),
            "Foto": ("Foto", 120, "center"),
        }
        for col, (tit, larg, anc) in specs.items():
            self.tree.heading(col, text=tit)
            self.tree.column(col, width=larg, anchor=anc)
        self.tree.bind("<Double-1>", lambda e: self.carregar_edicao())

        sb = ttk.Scrollbar(card_tb, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True, padx=(12, 0), pady=(4, 12))
        sb.pack(side="right", fill="y", padx=(0, 8), pady=(4, 12))

        self.atualizar()

    def escolher_foto(self):
        caminho = filedialog.askopenfilename(title="Selecionar Foto do Condutor", filetypes=[("Imagens", "*.jpg *.jpeg *.png *.bmp *.webp")])
        if caminho:
            self.foto_temp = caminho
            self._avatar_ref = criar_avatar_ctk(Path(caminho), tamanho=(86, 86), cor_borda="#10B981")
            self.lbl_preview.configure(image=self._avatar_ref)

    def limpar(self):
        self.id_em_edicao = None
        self.foto_temp = ""
        for ent in (self.ent_nome, self.ent_unidade, self.ent_placa, self.ent_veiculo, self.ent_telefone):
            ent.delete(0, "end")
        self._avatar_ref = criar_avatar_ctk(None, tamanho=(86, 86), cor_borda="#14B8A6")
        self.lbl_preview.configure(image=self._avatar_ref)
        self.lbl_form_titulo.configure(text="CADASTRO DE MORADORES E CONDUTORES AUTORIZADOS (DUPLO CLIQUE NA TABELA PARA EDITAR)", text_color=CORES["accent"])
        self.btn_salvar.configure(text="Salvar Novo Condutor")

    def carregar_edicao(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Aviso", "Selecione um condutor na tabela para editar.")
            return
        id_m = int(self.tree.item(sel[0], "values")[0])
        reg = self.app.db.buscar_morador_por_id(id_m)
        if not reg:
            return
        self.limpar()
        self.id_em_edicao = reg[0]
        self.ent_nome.insert(0, reg[1])
        self.ent_unidade.insert(0, reg[2])
        self.ent_placa.insert(0, reg[3])
        self.ent_veiculo.insert(0, reg[4])
        self.ent_telefone.insert(0, reg[5])
        foto_abs = self.app.db.resolver_caminho_foto(reg[6])
        self._avatar_ref = criar_avatar_ctk(foto_abs, tamanho=(86, 86), cor_borda="#F59E0B")
        self.lbl_preview.configure(image=self._avatar_ref)
        self.lbl_form_titulo.configure(text=f"EDITANDO CADASTRO #{self.id_em_edicao} — Altere os campos e salve", text_color=CORES["warning"])
        self.btn_salvar.configure(text=f"Salvar Alterações (#{self.id_em_edicao})")

    def salvar(self):
        nome = self.ent_nome.get().strip()
        unidade = self.ent_unidade.get().strip()
        placa = re.sub(r"[^A-Z0-9]", "", self.ent_placa.get().strip().upper())
        veiculo = self.ent_veiculo.get().strip()
        telefone = self.ent_telefone.get().strip()

        if not nome or not unidade or not placa:
            messagebox.showwarning("Campos obrigatórios", "Preencha pelo menos Nome, Unidade e Placa.")
            return
        if not (self.padrao_antigo.match(placa) or self.padrao_mercosul.match(placa)):
            messagebox.showerror("Placa inválida", "Digite os 7 caracteres no padrão Antigo (ABC1234) ou Mercosul (ABC1D23).")
            return

        if self.id_em_edicao is not None:
            self.app.db.atualizar_morador(self.id_em_edicao, nome, unidade, placa, veiculo, telefone, self.foto_temp)
            messagebox.showinfo("Atualizado", f"Cadastro #{self.id_em_edicao} atualizado com sucesso!")
        else:
            self.app.db.inserir_morador(nome, unidade, placa, veiculo, telefone, self.foto_temp)
            messagebox.showinfo("Cadastrado", f"Condutor '{nome}' autorizado para a placa {placa}!")

        self.limpar()
        self.atualizar()

    def excluir(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Aviso", "Selecione um condutor na tabela para excluir.")
            return
        vals = self.tree.item(sel[0], "values")
        id_m, nome, placa = int(vals[0]), vals[1], vals[3]
        if messagebox.askyesno("Confirmar Exclusão", f"Remover o condutor '{nome}' (Placa {placa})?"):
            self.app.db.excluir_morador(id_m)
            if self.id_em_edicao == id_m:
                self.limpar()
            self.atualizar()

    def atualizar(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        linhas = self.app.db.listar_moradores(self.ent_busca.get())
        for id_m, nome, unidade, placa, veiculo, tel, foto in linhas:
            st_foto = "Cadastrada" if foto else "Sem foto"
            self.tree.insert("", "end", values=(id_m, nome, unidade, placa, veiculo or "--", tel or "--", st_foto))
        self.lbl_total.configure(text=f"{len(linhas)} condutor(es) cadastrado(s)")
