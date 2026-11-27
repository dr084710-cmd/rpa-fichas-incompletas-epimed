import base64
import requests
from pathlib import Path

import config
import estado
from estado import log

def _status_cor(total: int) -> tuple[str, str]:
    if total >= 100:
        return "Crítico",  "#FF4C4C"
    elif total >= 61:
        return "Alto",     "#FF9900"
    elif total >= 31:
        return "Médio",    "#FFD700"
    else:
        return "Baixo",    "#00C851"

def _ler_ranking_excel(arquivo: Path) -> list[tuple[str, int]]:
    try:
        import openpyxl
        wb = openpyxl.load_workbook(arquivo, read_only=True, data_only=True)
        if "Ranking por Hospital" not in wb.sheetnames:
            log.warning(f"  ⚠ aba 'Ranking por Hospital' não encontrada em {arquivo.name}")
            wb.close()
            return []
        ws   = wb["Ranking por Hospital"]
        rows = []
        for i, row in enumerate(ws.iter_rows(values_only=True)):
            if i < 2:
                continue
            hosp  = row[0]
            total = row[1]
            if hosp and isinstance(total, (int, float)) and total > 0:
                rows.append((str(hosp).strip(), int(total)))
        wb.close()
        return rows
    except Exception as e:
        log.warning(f"  ⚠ não consegui ler ranking de {arquivo.name}: {e}")
        return []

def _montar_tabela_html(nome_hospital: str, ranking: list[tuple[str, int]]) -> str:
    if not ranking:
        return ""
    linhas = []
    for hosp, total in ranking:
        status, cor = _status_cor(total)
        linhas.append(
            f'<tr style="background-color:{cor}20;">'
            f'<td style="padding:6px 10px;border:1px solid #ddd;">{hosp}</td>'
            f'<td style="padding:6px 10px;border:1px solid #ddd;text-align:center;font-weight:bold;">{total}</td>'
            f'<td style="padding:6px 10px;border:1px solid #ddd;text-align:center;background-color:{cor};color:#fff;font-weight:bold;border-radius:4px;">{status}</td>'
            f'</tr>'
        )
    legenda = (
        '<tr style="background:#f9f9f9;">'
        '<td colspan="3" style="padding:8px 10px;font-size:12px;color:#555;border:1px solid #ddd;">'
        '🔴 Crítico: ≥ 100 &nbsp;|&nbsp; 🟠 Alto: 61–99 &nbsp;|&nbsp; '
        '🟡 Médio: 31–60 &nbsp;|&nbsp; 🟢 Baixo: ≤ 30'
        '</td></tr>'
    )
    tabela = (
        '<table style="border-collapse:collapse;width:100%;max-width:700px;font-family:Arial,sans-serif;font-size:13px;">'
        '<thead><tr style="background-color:#003366;color:#fff;">'
        '<th style="padding:8px 10px;text-align:left;border:1px solid #ddd;">Hospital</th>'
        '<th style="padding:8px 10px;text-align:center;border:1px solid #ddd;">Fichas Incompletas</th>'
        '<th style="padding:8px 10px;text-align:center;border:1px solid #ddd;">Status</th>'
        '</tr></thead><tbody>'
        + "".join(linhas) + legenda + '</tbody></table>'
    )
    return tabela

def _montar_tabela_resumo_html(arquivo: Path) -> str:
    try:
        import openpyxl
        wb = openpyxl.load_workbook(arquivo, read_only=True, data_only=True)
        if "Resumo Incompletas" not in wb.sheetnames:
            wb.close()
            return ""
        ws = wb["Resumo Incompletas"]
        linhas = []
        for i, row in enumerate(ws.iter_rows(values_only=True)):
            if i < 2:
                continue
            hosp = str(row[0] or "").strip()
            unid = str(row[1] or "").strip()
            total = row[2]
            if hosp and unid and isinstance(total, (int, float)) and total > 0:
                linhas.append(
                    f'<tr style="background-color:#ffffff;">'
                    f'<td style="padding:6px 10px;border:1px solid #ddd;color:#333;">{hosp}</td>'
                    f'<td style="padding:6px 10px;border:1px solid #ddd;color:#333;">{unid}</td>'
                    f'<td style="padding:6px 10px;border:1px solid #ddd;text-align:center;font-weight:bold;color:#333;">{int(total)}</td>'
                    f'</tr>'
                )
        wb.close()
        if not linhas:
            return ""
        return (
            '<h3 style="color:#003366;margin-top:30px;margin-bottom:8px;font-family:Arial,sans-serif;font-size:15px;">🔍 Detalhamento por Unidade (Resumo Incompletas)</h3>'
            '<table style="border-collapse:collapse;width:100%;max-width:800px;font-family:Arial,sans-serif;font-size:12px;">'
            '<thead><tr style="background-color:#f0f0f0;color:#333;">'
            '<th style="padding:8px 10px;text-align:left;border:1px solid #ddd;">Hospital</th>'
            '<th style="padding:8px 10px;text-align:left;border:1px solid #ddd;">Unidade</th>'
            '<th style="padding:8px 10px;text-align:center;border:1px solid #ddd;">Fichas</th>'
            '</tr></thead><tbody>'
            + "".join(linhas) + '</tbody></table>'
        )
    except Exception as e:
        log.warning(f"  ⚠ falha ao montar tabela de resumo: {e}")
        return ""

def _detectar_nao_mapeados(arquivo: Path) -> list[str]:
    nao_mapeados = set()
    try:
        import openpyxl
        wb = openpyxl.load_workbook(arquivo, read_only=True, data_only=True)
        if "Resumo Incompletas" in wb.sheetnames:
            ws = wb["Resumo Incompletas"]
            for i, row in enumerate(ws.iter_rows(values_only=True)):
                if i < 2:  
                    continue
                hosp = str(row[0] or "").strip()
                unid = str(row[1] or "").strip()
                hosp_lower = hosp.lower()
                unid_lower = unid.lower()
                anomalias = ["não identificado", "nao identificado", "não encontrado", "nao encontrado"]
                if any(a in hosp_lower for a in anomalias):
                    nao_mapeados.add(f"Hospital: {hosp}")
                if any(a in unid_lower for a in anomalias):
                    nao_mapeados.add(f"Unidade: {unid}")
        wb.close()
    except Exception:
        pass
    return sorted(list(nao_mapeados))

def _montar_corpo_email(arquivo: Path, nome_hospital: str) -> str:
    ranking = _ler_ranking_excel(arquivo)
    tabela_ranking = _montar_tabela_html(nome_hospital, ranking)
    tabela_detalhe = _montar_tabela_resumo_html(arquivo)
    total = sum(t for _, t in ranking)

    nao_mapeados = _detectar_nao_mapeados(arquivo)
    alerta_html = ""
    if nao_mapeados:
        lista_html = "".join(f"<li style='margin-bottom:4px;'><b>{item}</b></li>" for item in nao_mapeados)
        alerta_html = (
            "<div style='background-color:#fff3cd; border-left:5px solid #ffc107; padding:12px; margin:20px 0; border-radius:4px;'>"
            "<h3 style='color:#856404; margin-top:0; margin-bottom:8px; font-size:15px;'>⚠️ Atenção: Cadastros Não Identificados</h3>"
            "<p style='color:#856404; font-size:13px; margin-top:0; margin-bottom:10px;'>"
            "Foram detectados códigos sem nome vinculado no relatório. <b>Por favor, entrem em contato com a Célula de Risco para atualizar o banco de dados:</b>"
            "</p>"
            f"<ul style='color:#856404; font-size:13px; margin:0; padding-left:20px;'>{lista_html}</ul>"
            "</div>"
        )

    if tabela_ranking:
        periodo = f"{estado.PERIODO.data_inicio} até {estado.PERIODO.data_fim}"
        return (
            "<div style='font-family:Arial,sans-serif;max-width:800px;'>"
            "<h2 style='color:#003366;margin-bottom:4px;'>&#128203; Fichas Incompletas &mdash; " + nome_hospital + "</h2>"
            "<p style='color:#555;margin-top:4px;'>"
            "<b>Per&iacute;odo:</b> " + periodo + "<br>"
            "<b>Total de fichas incompletas:</b> " + str(total) + " em " + str(len(ranking)) + " hospital(is)"
            "</p>"
            + tabela_ranking + tabela_detalhe + alerta_html +
            "<p style='color:#888;font-size:11px;margin-top:20px;'>"
            "<i>Atenciosamente,<br>Célula de Risco</i>"
            "</p></div>"
        )
    return (
        "Ol&aacute; equipe,<br><br>"
        "Segue em anexo as Fichas Incompletas referente ao <b>" + nome_hospital + "</b>.<br><br>"
        "<b>Per&iacute;odo:</b> " + estado.PERIODO.data_inicio + " at&eacute; " + estado.PERIODO.data_fim + "<br><br>"
        + tabela_detalhe + alerta_html +
        "<i>Atenciosamente,</i><br><i>Daniel Rodrigues</i>"
    )

def buscar_emails_hospital(nome_hospital: str) -> list[str]:
    """Consulta na API do Apps Script os e-mails cadastrados na aba Config_Emails para o hospital."""
    try:
        params = {
            "action": "get_emails",
            "key": config.API_KEY_APPS_SCRIPT,
            "hospital": nome_hospital,
        }
        r = requests.get(config.URL_API_EMAILS, params=params, timeout=30)
        if r.status_code == 200:
            dados = r.json()
            if dados.get("status") == "ok":
                emails = dados.get("emails", [])
                log.info(f"  🔎 {len(emails)} e-mail(s) encontrado(s) na planilha para {nome_hospital}")
                return emails
            else:
                log.error(f"  ✗ Erro da API ao buscar e-mails ({nome_hospital}): {dados.get('message')}")
        else:
            log.error(f"  ✗ Falha HTTP {r.status_code} ao consultar e-mails na planilha ({nome_hospital})")
    except Exception as e:
        log.error(f"  ✗ Erro de conexão ao consultar e-mails de {nome_hospital}: {e}")
    return []

def enviar_email(arquivo: Path, nome_hospital: str, destinatarios: "str | list[str]") -> bool:
    if isinstance(destinatarios, list):
        emails_juntos = ",".join(destinatarios)
    else:
        emails_juntos = destinatarios

    file_data = base64.b64encode(arquivo.read_bytes()).decode()
    subject   = (f"Fichas Incompletas - {nome_hospital} - {estado.PERIODO.data_inicio} até {estado.PERIODO.data_fim}")
    body      = _montar_corpo_email(arquivo, nome_hospital)

    payload = {
        "emailTo":  emails_juntos,
        "subject":  subject,
        "body":     body,
        "fileName": arquivo.name,
        "fileData": file_data,
    }
    
    log.info(f"  → enviando email único ({nome_hospital}) para todos os destinatários...")
    try:
        r = requests.post(config.URL_APP_SCRIPT, json=payload, timeout=60)
        if r.status_code == 200:
            log.info("  ✓ email enviado com sucesso para todo o grupo!")
            return True
        else:
            log.error(f"  ✗ falha no envio: status {r.status_code}: {r.text[:200]}")
            return False
    except Exception as e:
        log.error(f"  ✗ erro na requisição de email: {e}")
        return False

def enviar_email_aviso() -> None:
    falhos_dl = estado.STATUS.downloads_falhos()
    falhos_em = estado.STATUS.emails_falhos()
    corpo = [f"<h3>⚠ Falhas na Execução — {estado.PERIODO.data_inicio} até {estado.PERIODO.data_fim}</h3>"]
    if falhos_dl:
        corpo.append("<b>Downloads com falha:</b><ul>")
        for h, n, info in falhos_dl:
            corpo.append(f"<li>{h} / {n} — {info.erro or 'arquivo ausente/inválido'}</li>")
        corpo.append("</ul>")
    if falhos_em:
        corpo.append("<b>Synapse/Sheets com falha:</b><ul>")
        for h, info in falhos_em:
            corpo.append(f"<li>{h} — {info.erro or 'falha desconhecida'}</li>")
        corpo.append("</ul>")
    corpo.append("<br>Verifique o .txt e os screenshots em Relatorios_Globais.")
    
    payload = {
        "emailTo": config.EMAIL_AVISO_FINAL,
        "subject": f"⚠ Epimed - Falhas em {estado.PERIODO.data_fim}",
        "body":    "".join(corpo),
        "fileName": "", "fileData": "",
    }
    try:
        r = requests.post(config.URL_APP_SCRIPT, json=payload, timeout=40)
        if r.status_code == 200:
            log.info("📧 Email de aviso de falhas enviado")
        else:
            log.error(f"✗ email aviso status {r.status_code}: {r.text[:200]}")
    except Exception as e:
        log.error(f"✗ email aviso: {e}")

def enviar_email_sucesso() -> None:
    corpo = [
        f"<h3>✅ Execução Concluída com Sucesso — {estado.PERIODO.data_inicio} até {estado.PERIODO.data_fim}</h3>",
        "<p>A automação finalizou <b>100%</b> das tarefas perfeitamente.</p>",
        "<ul>",
        "<li>Todos os downloads foram concluídos e validados.</li>",
        "<li>Todos os envios para o Synapse e para o Google Sheets foram realizados sem erros.</li>",
        "</ul>",
        "<br><i>Este é um aviso automático gerado pelo script.</i>"
    ]
    payload = {
        "emailTo": config.EMAIL_AVISO_FINAL,
        "subject": f"✅ Epimed - Execução 100% Concluída ({estado.PERIODO.data_fim})",
        "body":    "".join(corpo),
        "fileName": "", "fileData": "",
    }
    try:
        r = requests.post(config.URL_APP_SCRIPT, json=payload, timeout=40)
        if r.status_code == 200:
            log.info("📧 Email de aviso de sucesso enviado!")
        else:
            log.error(f"✗ email sucesso status {r.status_code}: {r.text[:200]}")
    except Exception as e:
        log.error(f"✗ email sucesso: {e}")