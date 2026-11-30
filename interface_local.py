import os
import sys
import json
import calendar
import tkinter as tk
from tkinter import messagebox
from datetime import datetime, timedelta
import tkinter.scrolledtext as scrolledtext
import webbrowser
import modulo_email

import config
from estado import log

ARQUIVO_CREDS = "credenciais_epimed.json"

def carregar_credenciais():
    if os.path.exists(ARQUIVO_CREDS):
        try:
            with open(ARQUIVO_CREDS, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            pass
    return {"email": config.LOGIN_EMAIL, "senha": config.LOGIN_SENHA, "salvar": False}

def salvar_credenciais(email, senha, salvar):
    if salvar:
        with open(ARQUIVO_CREDS, "w", encoding="utf-8") as f:
            json.dump({"email": email, "senha": senha, "salvar": True}, f)
    else:
        if os.path.exists(ARQUIVO_CREDS):
            os.remove(ARQUIVO_CREDS)

def selecionar_periodo_e_hospitais() -> dict:
    try:
        from tkcalendar import DateEntry
        tem_tkcalendar = True
    except ImportError:
        tem_tkcalendar = False
        log.warning("tkcalendar não instalado. Para calendário visual: pip install tkcalendar")

    resultado: dict = {}
    creds_salvas = carregar_credenciais()

    root = tk.Tk()
    root.title("Epimed - Configurar Execução")
    root.resizable(False, False)

    # Aumentamos a altura base para caber as novas opções
    largura = 500
    altura  = 650 + len(config.HOSPITAIS) * 28
    root.update_idletasks()
    x = root.winfo_screenwidth()  // 2 - largura // 2
    y = root.winfo_screenheight() // 2 - altura  // 2
    root.geometry(f"{largura}x{altura}+{x}+{y}")

    # ======================================================
    # 1. CREDENCIAIS
    # ======================================================
    frame_creds = tk.LabelFrame(root, text="1) Credenciais da Epimed", font=("Arial", 10, "bold"), padx=10, pady=5)
    frame_creds.pack(fill="x", padx=20, pady=(10, 5))

    tk.Label(frame_creds, text="E-mail:").grid(row=0, column=0, sticky="e", pady=2)
    entry_email = tk.Entry(frame_creds, width=40)
    entry_email.insert(0, creds_salvas.get("email", ""))
    entry_email.grid(row=0, column=1, pady=2, padx=5)

    tk.Label(frame_creds, text="Senha:").grid(row=1, column=0, sticky="e", pady=2)
    entry_senha = tk.Entry(frame_creds, width=40, show="*")
    entry_senha.insert(0, creds_salvas.get("senha", ""))
    entry_senha.grid(row=1, column=1, pady=2, padx=5)

    var_salvar = tk.BooleanVar(value=creds_salvas.get("salvar", False))
    tk.Checkbutton(frame_creds, text="Lembrar minhas credenciais", variable=var_salvar).grid(row=2, column=1, sticky="w")

    # ======================================================
    # 2. MODO DE EXECUÇÃO
    # ======================================================
    frame_modo = tk.LabelFrame(root, text="2) O que o robô deve fazer?", font=("Arial", 10, "bold"), padx=10, pady=5)
    frame_modo.pack(fill="x", padx=20, pady=5)

    var_modo = tk.StringVar(value="tudo")
    tk.Radiobutton(frame_modo, text="A) Fluxo Completo (Exportar + Planilha + E-mail)", variable=var_modo, value="tudo").pack(anchor="w")
    tk.Radiobutton(frame_modo, text="B) Somente Exportar da Epimed (Ignorar Synapse)", variable=var_modo, value="exportar").pack(anchor="w")
    tk.Radiobutton(frame_modo, text="C) Exportar + Atualizar Planilha (Sem E-mail)", variable=var_modo, value="planilha").pack(anchor="w")
    tk.Radiobutton(frame_modo, text="D) Exportar + Enviar E-mail (Sem Planilha)", variable=var_modo, value="email").pack(anchor="w")
    tk.Radiobutton(frame_modo, text="E) Exportar + Gerar Relatórios Synapse (Somente)", variable=var_modo, value="synapse").pack(anchor="w")
    # ======================================================
    # 3. PERÍODO
    # ======================================================
    hoje = datetime.now()
    mes  = hoje.month - 1 or 12
    ano  = hoje.year - 1 if hoje.month == 1 else hoje.year
    dia  = min(hoje.day, calendar.monthrange(ano, mes)[1])
    sug_inicio = datetime(ano, mes, dia)

    frame_periodo = tk.LabelFrame(root, text="3) Período do relatório", font=("Arial", 10, "bold"), padx=10, pady=5)
    frame_periodo.pack(fill="x", padx=20, pady=5)

    frame_datas = tk.Frame(frame_periodo)
    frame_datas.pack(anchor="w")
    tk.Label(frame_datas, text="Data início:", font=("Arial", 10)).grid(row=0, column=0, padx=5, pady=2, sticky="e")
    tk.Label(frame_datas, text="Data fim:",    font=("Arial", 10)).grid(row=1, column=0, padx=5, pady=2, sticky="e")

    if tem_tkcalendar:
        entry_inicio = DateEntry(frame_datas, width=14, date_pattern="dd/mm/yyyy", year=sug_inicio.year, month=sug_inicio.month, day=sug_inicio.day, locale="pt_BR")
        entry_fim    = DateEntry(frame_datas, width=14, date_pattern="dd/mm/yyyy", year=hoje.year, month=hoje.month, day=hoje.day, locale="pt_BR")
    else:
        entry_inicio = tk.Entry(frame_datas, width=16, font=("Arial", 10))
        entry_inicio.insert(0, sug_inicio.strftime("%d/%m/%Y"))
        entry_fim    = tk.Entry(frame_datas, width=16, font=("Arial", 10))
        entry_fim.insert(0, hoje.strftime("%d/%m/%Y"))

    entry_inicio.grid(row=0, column=1, padx=5, pady=2)
    entry_fim.grid(   row=1, column=1, padx=5, pady=2)

    def setar_datas(inicio: datetime, fim: datetime) -> None:
        if tem_tkcalendar:
            entry_inicio.set_date(inicio); entry_fim.set_date(fim)
        else:
            entry_inicio.delete(0, tk.END); entry_inicio.insert(0, inicio.strftime("%d/%m/%Y"))
            entry_fim.delete(0, tk.END);    entry_fim.insert(0, fim.strftime("%d/%m/%Y"))

    frame_atalhos = tk.Frame(frame_periodo)
    frame_atalhos.pack(pady=(5, 5), anchor="w")
    tk.Button(frame_atalhos, text="Últ. 7 dias", command=lambda: setar_datas(hoje - timedelta(days=7), hoje), font=("Arial", 8)).pack(side="left", padx=2)
    tk.Button(frame_atalhos, text="Últ. 30 dias", command=lambda: setar_datas(hoje - timedelta(days=30), hoje), font=("Arial", 8)).pack(side="left", padx=2)
    tk.Button(frame_atalhos, text="Mês passado → hoje", command=lambda: setar_datas(sug_inicio, hoje), font=("Arial", 8)).pack(side="left", padx=2)

    # ======================================================
    # 4. HOSPITAIS
    # ======================================================
    frame_hosp_container = tk.LabelFrame(root, text="4) Hospitais a processar", font=("Arial", 10, "bold"), padx=10, pady=5)
    frame_hosp_container.pack(fill="x", padx=20, pady=5)

    checkboxes_var: dict[str, tk.BooleanVar] = {}
    frame_hosp = tk.Frame(frame_hosp_container)
    frame_hosp.pack(anchor="w", fill="x")

    for nome in config.HOSPITAIS:
        var = tk.BooleanVar(value=True)
        checkboxes_var[nome] = var
        tk.Checkbutton(frame_hosp, text=nome, variable=var, font=("Arial", 9)).pack(anchor="w")

    frame_marc = tk.Frame(frame_hosp_container)
    frame_marc.pack(pady=(5, 0), anchor="w")
    tk.Button(frame_marc, text="Marcar todos", command=lambda: [v.set(True)  for v in checkboxes_var.values()], font=("Arial", 8)).pack(side="left", padx=2)
    tk.Button(frame_marc, text="Desmarcar todos", command=lambda: [v.set(False) for v in checkboxes_var.values()], font=("Arial", 8)).pack(side="left", padx=2)

    def confirmar() -> None:
        selecionados = [n for n, v in checkboxes_var.items() if v.get()]
        email_digitado = entry_email.get().strip()
        senha_digitada = entry_senha.get().strip()

        if not selecionados:
            messagebox.showerror("Nenhum hospital", "Selecione ao menos um hospital.")
            return
        if not email_digitado or not senha_digitada:
            messagebox.showerror("Credenciais Inválidas", "Por favor, preencha o Email e a Senha da Epimed.")
            return
            
        try:
            if tem_tkcalendar:
                di = entry_inicio.get_date(); df = entry_fim.get_date()
                di = datetime(di.year, di.month, di.day)
                df = datetime(df.year, df.month, df.day)
            else:
                di = datetime.strptime(entry_inicio.get().strip(), "%d/%m/%Y")
                df = datetime.strptime(entry_fim.get().strip(),    "%d/%m/%Y")
        except ValueError:
            messagebox.showerror("Data inválida", "Use o formato dd/mm/aaaa.")
            return
        if di > df:
            messagebox.showerror("Período inválido", "Data inicial deve ser anterior à data final.")
            return

        # Salva as credenciais se o usuário pediu
        salvar_credenciais(email_digitado, senha_digitada, var_salvar.get())

        resultado.update({
            "data_inicio":  di.strftime("%d/%m/%Y"),
            "data_fim":     df.strftime("%d/%m/%Y"),
            "nome_arquivo": df.strftime("%d_%m_%Y"),
            "hospitais":    selecionados,
            "email":        email_digitado,
            "senha":        senha_digitada,
            "modo":         var_modo.get()
        })
        root.destroy()

    frame_btn = tk.Frame(root)
    frame_btn.pack(pady=15)
    tk.Button(frame_btn, text="▶  EXECUTAR", command=confirmar,
              width=18, height=2, bg="#2d7a2d", fg="white",
              font=("Arial", 11, "bold"), activebackground="#3a9a3a", activeforeground="white",
              relief="raised", bd=2).pack(side="left", padx=8)
    tk.Button(frame_btn, text="Cancelar", command=root.destroy, width=12, height=2, font=("Arial", 10)).pack(side="left", padx=8)

    root.bind("<Return>", lambda _: confirmar())
    root.bind("<Escape>", lambda _: root.destroy())
    root.mainloop()

    if not resultado:
        log.info("Execução cancelada pelo usuário.")
        sys.exit(0)

    return resultado

def exibir_painel_validacao(arquivos_prontos: dict, status_obj, modo_execucao: str) -> list:
    """Abre uma janela mostrando o resumo da automação e pede aprovação por hospital."""
    root = tk.Tk()
    root.title("Painel de Validação Humana - Epimed")
    
    # Aumentei a altura para caber os checkboxes confortavelmente
    largura, altura = 700, 650
    x = root.winfo_screenwidth() // 2 - largura // 2
    y = root.winfo_screenheight() // 2 - altura // 2
    root.geometry(f"{largura}x{altura}+{x}+{y}")
    root.configure(bg="#f0f0f0")

    lbl = tk.Label(root, text="Resumo da Execução (Aguardando Aprovação)", font=("Arial", 14, "bold"), bg="#f0f0f0")
    lbl.pack(pady=10)

    # Reduzi a altura da caixa de texto para dar espaço aos botões individuais
    txt = scrolledtext.ScrolledText(root, width=80, height=8, font=("Courier", 10))
    txt.pack(padx=20, pady=5)

    modos_legiveis = {
        "tudo": "COMPLETO (Google Sheets + E-mail)",
        "planilha": "SOMENTE GOOGLE SHEETS",
        "email": "SOMENTE E-MAIL"
    }
    
    report = "=== VERIFICAÇÃO DO SISTEMA ===\n"
    report += f"Modo selecionado: {modos_legiveis.get(modo_execucao, 'Desconhecido')}\n\n"
    
    falhos_dl = status_obj.downloads_falhos()
    if falhos_dl:
        report += f"⚠️ ATENÇÃO: Tivemos falha no download de {len(falhos_dl)} arquivo(s):\n"
        for h, n, d in falhos_dl:
            report += f"  - Hospital: {h} | Etapa: {n}\n"
    else:
        report += "✅ Todos os downloads das plataformas originais ocorreram perfeitamente.\n"

    report += f"\n✅ O Synapse consolidou com sucesso os relatórios de {len(arquivos_prontos)} hospital(is).\n"
    txt.insert(tk.END, report)
    txt.config(state=tk.DISABLED)

    # NOVO: Frame com as caixas de seleção (Checkboxes) para cada hospital
    frame_hosp = tk.LabelFrame(root, text="Desmarque os hospitais que NÃO devem ser enviados:", font=("Arial", 11, "bold"), bg="#f0f0f0")
    frame_hosp.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)

    checkboxes_var = {}
    for hosp, arq in arquivos_prontos.items():
        var = tk.BooleanVar(value=True) # Começa marcado como True (Aprovado)
        checkboxes_var[hosp] = var
        
        chk = tk.Checkbutton(frame_hosp, text=f"{hosp} (Gerado: {arq.name})", variable=var, font=("Arial", 10), bg="#f0f0f0")
        chk.pack(anchor="w", padx=10, pady=2)
        
        # GERA PREVIEW DO EMAIL NO NAVEGADOR
        if modo_execucao in ["tudo", "email"]:
            corpo_html = modulo_email._montar_corpo_email(arq, hosp)
            caminho_previa = config.PASTA_GLOBAL / f"previa_email_{hosp.replace(' ', '_')}.html"
            caminho_previa.write_text(corpo_html, encoding="utf-8")
            webbrowser.open(f"file://{caminho_previa.resolve()}")

    # Agora o retorno é uma lista (ou None se cancelado)
    decisao = {"hospitais_aprovados": None}

    def aprovar():
        # Filtra apenas os hospitais cujos checkboxes permaneceram marcados
        decisao["hospitais_aprovados"] = [h for h, v in checkboxes_var.items() if v.get()]
        root.destroy()

    def cancelar():
        decisao["hospitais_aprovados"] = None
        root.destroy()

    btn_frame = tk.Frame(root, bg="#f0f0f0")
    btn_frame.pack(pady=10)

    btn_ok = tk.Button(btn_frame, text="✅ APROVAR SELECIONADOS", bg="green", fg="white", font=("Arial", 12, "bold"), command=aprovar)
    btn_ok.pack(side=tk.LEFT, padx=10)

    btn_cancel = tk.Button(btn_frame, text="❌ CANCELAR TUDO", bg="red", fg="white", font=("Arial", 12, "bold"), command=cancelar)
    btn_cancel.pack(side=tk.LEFT, padx=10)

    root.mainloop()
    return decisao["hospitais_aprovados"]