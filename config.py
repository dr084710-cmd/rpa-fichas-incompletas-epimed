import os
from pathlib import Path


try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# ══════════════════════════════════════════════════════════════
# CREDENCIAIS E PASTAS (Lidas via GitHub Secrets / Variáveis de Ambiente)
# ══════════════════════════════════════════════════════════════
LOGIN_EMAIL: str = os.environ.get("EPIMED_EMAIL", "")
LOGIN_SENHA: str = os.environ.get("EPIMED_SENHA", "")

#Modo de tela 
HEADLESS: bool = os.environ.get("HEADLESS", "false").strip().lower() != "false"

PASTA_DOWNLOADS: Path = Path(os.environ.get("USERPROFILE") or Path.home()) / "Downloads"
PASTA_GLOBAL:    Path = PASTA_DOWNLOADS / "Relatorios_Globais"
PASTA_GLOBAL.mkdir(parents=True, exist_ok=True)

PASTA_SCREENSHOTS: Path = PASTA_GLOBAL / "_debug_screenshots"
PASTA_SCREENSHOTS.mkdir(parents=True, exist_ok=True)

# ══════════════════════════════════════════════════════════════
# TIMEOUTS E RETENTATIVAS
# ══════════════════════════════════════════════════════════════
TIMEOUT_ELEMENTO:  int = 40_000   
TIMEOUT_PAGINA:    int = 300_000  
     

TIMEOUT_DOWNLOAD:       int = 300      # 5 min base para qualquer secretaria
INCREMENTO_TIMEOUT_EXP: int = 240      # +4 min por retentativa
TIMEOUT_ESTABILIZAR:    int = 180      # até 3 min para o arquivo terminar de gravar
TIMEOUT_ESTAVEL:        int = 5        
TIMEOUT_TRAVADO:        int = 40

RETENTATIVAS_ETAPA:  int = 3   
RETENTATIVAS_FINAL:  int = 4   

TAMANHO_MINIMO_BYTES:   int = 1_024   
TAMANHO_MINIMO_EXCEL:   int = 10_240  

# ══════════════════════════════════════════════════════════════
# URLs E APIs
# ══════════════════════════════════════════════════════════════
URL_LOGIN        = "https://sso.epimedmonitor.com/Account/Login?returnUrl=monitor"
URL_ROLE         = "https://secure.epimedmonitor.com/Role.aspx"
URL_DASHBOARD    = "https://secure.epimedmonitor.com/Dashboard.aspx"
URL_EXPORT_NEO   = "https://dashboard.epimedmonitor.com/AppExportNP/ExportExcelNeonateData.aspx?Report=Excel01NeonateGlobalAdmission"
URL_EXPORT_PED   = "https://dashboard.epimedmonitor.com/AppExportNP/ExportExcelPediatricData.aspx?Report=Excel01PediatricGlobalAdmission"
URL_EXPORT_GERAL = "https://dashboard.epimedmonitor.com/AppExport/Export01Excel.aspx?Report=Excel01GlobalAdmission"
URL_SYNAPSE      = "https://ppsynapse.netlify.app/"
URL_APP_SCRIPT   = os.environ.get(
    "URL_APP_SCRIPT",
    "https://script.google.com/macros/s/AKfycbzdTEx5dGLcD2SMm5ZIOw34GnUwsmpwzpAcBHNUqD46XUYlejTV8SD8aEcVwQjjcRBu8w/exec"
)

# API de Consulta Dinâmica de E-mails (Aba Config_Emails no Google Sheets)
URL_API_EMAILS = os.environ.get(
    "URL_API_EMAILS",
    "https://script.google.com/macros/s/AKfycbxjMuqat3E8w5NPILsAFEF713WJHPuozi3qbVV8IuwkGqITsNPAkQSmIoolFgM6rOgn/exec"
)
API_KEY_APPS_SCRIPT = os.environ.get("API_KEY_APPS_SCRIPT", "EPIMED_CHAVE_2026_SEGURA")

EMAIL_DESTINO      = os.environ.get("EMAIL_AVISO_FINAL", "daniel.ribeiro@epimedsolutions.com")
GOOGLE_SHEET_ID    = os.environ.get("GOOGLE_SHEET_ID", "1mfDBJA9KJhr7d2VRajwYqeaLJWiS-jXG-wSL09_5d3I")
EMAIL_AVISO_FINAL  = os.environ.get("EMAIL_AVISO_FINAL", "daniel.ribeiro@epimedsolutions.com")

EXTENSOES_VALIDAS     = frozenset({".xls", ".xlsx", ".csv", ".zip", ".pdf"})
EXTENSOES_TEMPORARIAS = frozenset({".crdownload", ".tmp", ".part"})

# ══════════════════════════════════════════════════════════════
# DICIONÁRIO DE HOSPITAIS ATIVOS (E-mails consultados via API)
# ══════════════════════════════════════════════════════════════
HOSPITAIS: dict = {
    "HCFMUSP": {
        "seletor": ("link_text", "HCFMUSP"),
        "ir_export_geral_antes": False,
        "etapas": [
            {"tipo": "principal", "visao": "ui-id-2", "nome": "UTI_GERAL.HCFMUSP",
             "menu": '//*[@id="ctl00_WebMasterMenu"]/ul/li[8]/a',
             "submenu": "//a[@href='/AppExport/Export.aspx']", "timeout": 600},
            {"tipo": "neo_ped", "visao": "ui-id-3", "nome": "Neo.HCFMUSP",
             "url": URL_EXPORT_NEO, "timeout": 600},
            {"tipo": "neo_ped", "nome": "Ped.HCFMUSP",
             "url": URL_EXPORT_PED, "timeout": 600},
        ],
    },
    "Rede SES RJ": {
        "seletor": ("link_text", "Rede SES RJ"),
        "ir_export_geral_antes": True,
        "etapas": [
            {"tipo": "principal", "visao": "ui-id-2", "nome": "Enfermaria.Rede SES - RJ",
             "menu": '//*[@id="ctl00_WebMasterMenu"]/ul/li[6]/a', "timeout": 600},
            {"tipo": "principal", "visao": "ui-id-3", "nome": "SEMI_INTENSIVA.Rede SES - RJ",
             "menu": '//*[@id="ctl00_WebMasterMenu"]/ul/li[6]/a'},
            {"tipo": "principal", "visao": "ui-id-4", "nome": "UTI.Rede SES - RJ",
             "menu": '//*[@id="ctl00_WebMasterMenu"]/ul/li[8]/a',
             "submenu": '//a[@href="/AppExport/Export.aspx"]'},
            {"tipo": "neo_ped", "nome": "NEO.Rede SES - RJ", "url": URL_EXPORT_NEO},
            {"tipo": "neo_ped", "nome": "Ped.Rede SES - RJ", "url": URL_EXPORT_PED},
        ],
    },
    "Secretaria Municipal Saúde APG": {
        "seletor": ("link_text", "Secretaria Municipal Saúde APG"),
        "ir_export_geral_antes": True,
        "etapas": [
            {"tipo": "principal", "visao": "ui-id-2", "nome": "Enfermaria.Secretaria Municipal Saúde APG",
             "menu": '//*[@id="ctl00_WebMasterMenu"]/ul/li[6]/a'},
            {"tipo": "principal", "visao": "ui-id-3", "nome": "SEMI_INTENSIVA.Secretaria Municipal Saúde APG",
             "menu": '//*[@id="ctl00_WebMasterMenu"]/ul/li[6]/a'},
            {"tipo": "principal", "visao": "ui-id-4", "nome": "UTI.Secretaria Municipal Saúde APG",
             "menu": '//*[@id="ctl00_WebMasterMenu"]/ul/li[8]/a',
             "submenu": '//a[@href="/AppExport/Export.aspx"]'},
            {"tipo": "neo_ped", "nome": "NEO.Secretaria Municipal Saúde APG", "url": URL_EXPORT_NEO},
            {"tipo": "neo_ped", "nome": "Ped.Secretaria Municipal Saúde APG", "url": URL_EXPORT_PED},
        ],
    },
    "SES-GO": {
        "seletor":  ("link_text", "SES-GO"),
        "ir_export_geral_antes": True,
        "etapas": [
            {"tipo": "principal", "visao": "ui-id-2", "nome": "Enfermaria.SES-GO",
             "menu": '//*[@id="ctl00_WebMasterMenu"]/ul/li[6]/a',"timeout": 600},
            {"tipo": "principal", "visao": "ui-id-3", "nome": "SEMI_INTENSIVA.SES-GO",
             "menu": '//*[@id="ctl00_WebMasterMenu"]/ul/li[6]/a'},
            {"tipo": "principal", "visao": "ui-id-4", "nome": "UTI.SES-GO",
             "menu": '//*[@id="ctl00_WebMasterMenu"]/ul/li[8]/a',
             "submenu": '//a[@href="/AppExport/Export.aspx"]'},
            {"tipo": "neo_ped", "nome": "NEO.SES-GO", "url": URL_EXPORT_NEO},
            {"tipo": "neo_ped", "nome": "Ped.SES-GO", "url": URL_EXPORT_PED},
        ],
    },
    "SESAB": {
        "seletor": ("link_text", "SESAB"),
        "ir_export_geral_antes": True,
        "etapas": [
            {"tipo": "principal", "visao": "ui-id-2", "nome": "Enfermaria.SESAB",
             "menu": '//*[@id="ctl00_WebMasterMenu"]/ul/li[6]/a',"timeout": 600},
            {"tipo": "principal", "visao": "ui-id-3", "nome": "SEMI_INTENSIVA.SESAB",
             "menu": '//*[@id="ctl00_WebMasterMenu"]/ul/li[6]/a'},
            {"tipo": "principal", "visao": "ui-id-4", "nome": "UTI.SESAB",
             "menu": '//*[@id="ctl00_WebMasterMenu"]/ul/li[8]/a',
             "submenu": '//a[@href="/AppExport/Export.aspx"]'},
            {"tipo": "neo_ped", "nome": "NEO.SESAB", "url": URL_EXPORT_NEO},
            {"tipo": "neo_ped", "nome": "Ped.SESAB", "url": URL_EXPORT_PED},
        ],
    },
    "SMS de Goiânia": {
        "seletor": ("link_text", "SMS de Goiânia"),
        "ir_export_geral_antes": True,
        "etapas": [
            {"tipo": "principal", "visao": "ui-id-2", "nome": "Enfermaria.SMS de Goiânia",
             "menu": '//*[@id="ctl00_WebMasterMenu"]/ul/li[6]/a'},
            {"tipo": "principal", "visao": "ui-id-3", "nome": "UTI.SMS de Goiânia",
             "menu": '//*[@id="ctl00_WebMasterMenu"]/ul/li[8]/a',
             "submenu": '//a[@href="/AppExport/Export.aspx"]'},
            {"tipo": "neo_ped", "nome": "NEO.SMS de Goiânia", "url": URL_EXPORT_NEO},
            {"tipo": "neo_ped", "nome": "Ped.SMS de Goiânia", "url": URL_EXPORT_PED},
        ],
    },
    "Hospitais Federais (INCAs)": {
        "seletor": ("link_text", "Hospitais Federais (INCAs)"),
        "ir_export_geral_antes": True,
        "etapas": [
            {"tipo": "principal", "visao": "ui-id-2", "nome": "Enfermaria.INCAs",
             "menu": '//*[@id="ctl00_WebMasterMenu"]/ul/li[6]/a'},
            {"tipo": "principal", "visao": "ui-id-3", "nome": "SEMI_INTENSIVA.INCAs",
             "menu": '//*[@id="ctl00_WebMasterMenu"]/ul/li[6]/a'},
            {"tipo": "principal", "visao": "ui-id-4", "nome": "UTI.INCAs",
             "menu": '//*[@id="ctl00_WebMasterMenu"]/ul/li[8]/a',
             "submenu": '//a[@href="/AppExport/Export.aspx"]'},
            {"tipo": "neo_ped", "nome": "NEO.INCAs", "url": URL_EXPORT_NEO},
            {"tipo": "neo_ped", "nome": "Ped.INCAs", "url": URL_EXPORT_PED},
        ],
    },
    "HC - Rib. Preto": {
        "seletor": ("link_text", "HC - Rib. Preto"),
        "ir_export_geral_antes": False,
        "etapas": [
            {"tipo": "principal", "visao": "ui-id-2", "nome": "UTI_GERAL.HC - Rib. Preto",
             "menu": '//*[@id="ctl00_WebMasterMenu"]/ul/li[8]/a',
             "submenu": "//a[@href='/AppExport/Export.aspx']"},
            {"tipo": "dispositivos", "visao": "ui-id-2", "nome": "Disp_UTI_GERAL.HC - Rib. Preto",
             "menu": '//*[@id="ctl00_WebMasterMenu"]/ul/li[8]/a',
             "submenu": "//a[@href='/AppExport/Export.aspx']"},
            {"tipo": "neo_ped", "nome": "NEO.HC - Rib. Preto", "url": URL_EXPORT_NEO},
            {"tipo": "neo_ped", "nome": "Ped.HC - Rib. Preto", "url": URL_EXPORT_PED},
        ],
    },
}
