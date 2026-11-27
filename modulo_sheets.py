import requests
from pathlib import Path
from datetime import datetime
import time

import config
from estado import log

def _ler_resumo_incompletas(arquivo: Path, nome_hospital: str) -> list[list]:
    try:
        import openpyxl
        wb = openpyxl.load_workbook(arquivo, read_only=True, data_only=True)
        if "Resumo Incompletas" not in wb.sheetnames:
            log.warning(f"  ⚠ aba 'Resumo Incompletas' não encontrada em {arquivo.name}")
            wb.close()
            return []
        ws   = wb["Resumo Incompletas"]
        rows = []
        data_atual = datetime.now().strftime("%d/%m/%Y")
        for i, row in enumerate(ws.iter_rows(values_only=True)):
            if i < 2:
                continue
            hosp  = row[0]
            unid  = row[1]
            total = row[2]
            if hosp and unid and isinstance(total, (int, float)) and total > 0:
                rows.append([
                    data_atual, nome_hospital, str(hosp).strip(), str(unid).strip(), int(total),
                ])
        wb.close()
        log.info(f"  📊 {len(rows)} linhas lidas de 'Resumo Incompletas'")
        return rows
    except Exception as e:
        log.warning(f"  ⚠ não consegui ler Resumo Incompletas: {e}")
        return []

def alimentar_google_sheets(arquivo: Path, nome_hospital: str) -> bool:
    DEPARA_ABAS = {
        "Hospitais Federais (INCAs)": "INCA",
        "SESAB": "SES/BA",
        "HCFMUSP": "HCFMU/SP",
        "Mario Covas": "Mario Covas",
        "Rede SES RJ": "SES RJ",
        "Secretaria Municipal Saúde APG": "SMS/APG",
        "SES-GO": "SES/ GO",
        "SES-AM": "SES/AM",
        "SMS de Goiânia": "SMS/GO",
        "HC - Rib. Preto": "HC - Rib. Preto",
    }
    
    nome_aba = DEPARA_ABAS.get(nome_hospital, nome_hospital)
    linhas = _ler_resumo_incompletas(arquivo, nome_aba)
    
    if not linhas:
        log.warning(f"  ⚠ sem dados para enviar ao Sheets ({nome_hospital})")
        return False

    TAMANHO_LOTE = 20
    sucesso_total = True

    log.info(f"  📤 enviando {len(linhas)} linhas ao Sheets ({nome_aba}) em lotes de {TAMANHO_LOTE}...")

    for i in range(0, len(linhas), TAMANHO_LOTE):
        lote = linhas[i:i + TAMANHO_LOTE]
        payload = {
            "action":      "sheets_append",
            "sheetId":     config.GOOGLE_SHEET_ID,
            "tabName":     nome_aba,
            "rows":        lote,
            "headerRow":   ["Data", "Secretária", "Hospital", "Unidade", "Fichas Incompletas"],
        }

        lote_sucesso = False
        max_tentativas = 3
        
        for tentativa in range(1, max_tentativas + 1):
            try:
                r = requests.post(config.URL_APP_SCRIPT, json=payload, timeout=120) 
                if r.status_code == 200:
                    resp = r.json() if r.text.startswith("{") else {}
                    if resp.get("status") == "error":
                        log.error(f"  ✗ Sheets erro no lote {i} (tentativa {tentativa}): {resp.get('message', r.text[:200])}")
                    else:
                        lote_sucesso = True
                        break  
                else:
                    log.warning(f"  ⚠ Sheets status {r.status_code} no lote {i} (tentativa {tentativa}): {r.text[:200]}")
            except requests.exceptions.ReadTimeout:
                log.warning(f"  ⏳ Timeout no lote {i} (tentativa {tentativa}/{max_tentativas}). O Apps Script demorou muito.")
            except Exception as e:
                log.error(f"  ✗ Sheets erro de conexão no lote {i} (tentativa {tentativa}): {e}")
            
            if tentativa < max_tentativas:
                espera = 3 * tentativa
                log.info(f"  ↻ Aguardando {espera}s antes de retentar o lote {i}...")
                time.sleep(espera)

        if not lote_sucesso:
            log.error(f"  ✗ Falha definitiva ao enviar o lote {i} após {max_tentativas} tentativas.")
            sucesso_total = False
            
    if sucesso_total:
        log.info(f"  ✓ Sheets atualizado ({nome_aba}): {len(linhas)} linhas no total")
        
    return sucesso_total