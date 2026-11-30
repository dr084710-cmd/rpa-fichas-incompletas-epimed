from __future__ import annotations
import os
import sys
import time
import calendar
from datetime import datetime, timedelta

from playwright.sync_api import sync_playwright

import config
import estado
from estado import log
from navegador import Nav, _criar_navegador, login
import modulo_email
import modulo_sheets
import modulo_hospital
import modulo_synapse
import modulo_relatorio


def _calcular_periodo() -> tuple[str, str, str]:
    """Calcula período a partir de variáveis de ambiente ou padrão (mesmo dia do mês passado até hoje)."""
    data_ini_env = os.environ.get("DATA_INICIO", "").strip()
    data_fim_env = os.environ.get("DATA_FIM", "").strip()

    if data_ini_env and data_fim_env:
        df = datetime.strptime(data_fim_env, "%d/%m/%Y")
        return data_ini_env, data_fim_env, df.strftime("%d_%m_%Y")

    hoje = datetime.now()
    dias_env = os.environ.get("DIAS_RETROATIVOS", "").strip()
    if dias_env.isdigit():
        inicio = hoje - timedelta(days=int(dias_env))
    else:
        mes = hoje.month - 1 or 12
        ano = hoje.year - 1 if hoje.month == 1 else hoje.year
        dia = min(hoje.day, calendar.monthrange(ano, mes)[1])
        inicio = datetime(ano, mes, dia)

    return inicio.strftime("%d/%m/%Y"), hoje.strftime("%d/%m/%Y"), hoje.strftime("%d_%m_%Y")


def _resolver_hospitais() -> list[str]:
    """Lê lista de hospitais da variável HOSPITAIS_ALVO (separados por vírgula) ou usa todos ativos."""
    alvo_env = os.environ.get("HOSPITAIS_ALVO", "").strip()
    todos = list(config.HOSPITAIS.keys())
    if not alvo_env or alvo_env.upper() == "TODOS":
        return todos

    escolhidos = [h.strip() for h in alvo_env.split(",") if h.strip() in config.HOSPITAIS]
    if not escolhidos:
        log.warning(f"⚠ Nenhum hospital válido em HOSPITAIS_ALVO='{alvo_env}'. Usando todos.")
        return todos
    return escolhidos


def main() -> int:
    em_github_actions = os.environ.get("GITHUB_ACTIONS", "").strip().lower() == "true"

    if em_github_actions:
        data_inicio, data_fim, nome_arquivo = _calcular_periodo()
        hospitais_escolhidos = _resolver_hospitais()
        modo_selecionado = os.environ.get("MODO_EXECUCAO", "tudo").strip().lower()
        config.HEADLESS = True
    else:
        import interface_local
        filtros = interface_local.selecionar_periodo_e_hospitais()
        config.LOGIN_EMAIL = filtros.get("email", config.LOGIN_EMAIL)
        config.LOGIN_SENHA = filtros.get("senha", config.LOGIN_SENHA)
        data_inicio = filtros.get("data_inicio")
        data_fim = filtros.get("data_fim")
        nome_arquivo = filtros.get("nome_arquivo")
        hospitais_escolhidos = filtros.get("hospitais")
        modo_selecionado = filtros.get("modo")
        config.HEADLESS = False

    estado.PERIODO = estado.PeriodoExecucao(
        data_inicio=data_inicio,
        data_fim=data_fim,
        nome_arquivo=nome_arquivo,
    )

    if not config.LOGIN_EMAIL or not config.LOGIN_SENHA:
        log.error("❌ Credenciais ausentes! Configure os Secrets EPIMED_EMAIL e EPIMED_SENHA no GitHub.")
        return 1

    # Remove etapas de dispositivos se não for o modo específico
    for h in hospitais_escolhidos:
        if modo_selecionado != "exportar_disp":
            config.HOSPITAIS[h]["etapas"] = [
                e for e in config.HOSPITAIS[h]["etapas"]
                if e.get("tipo") != "dispositivos"
            ]

    log.info("==========================================================")
    log.info("  RPA FICHAS INCOMPLETAS — MODO NUVEM (GITHUB ACTIONS)")
    log.info("==========================================================")
    log.info(f"Período  : {estado.PERIODO.data_inicio} → {estado.PERIODO.data_fim}")
    log.info(f"Hospitais: {', '.join(hospitais_escolhidos)}")
    log.info(f"Modo Exec: {modo_selecionado.upper()}")
    log.info(f"Log      : {config.PASTA_GLOBAL / 'epimed_execucao.log'}")

    inicio = time.time()

    with sync_playwright() as pw:
        browser, context, page = _criar_navegador(pw)
        nav = Nav(page, context, browser, pw)

        try:
            log.info("🔐 Fazendo login na Epimed...")
            login(nav)

            # 1. Downloads da Epimed
            for i, nome in enumerate(hospitais_escolhidos, 1):
                cfg = config.HOSPITAIS[nome]
                log.info(f"[{i}/{len(hospitais_escolhidos)}] Processando {nome}...")
                try:
                    modulo_hospital.processar_hospital(nav, nome, cfg)
                except Exception as e:
                    log.error(f"Falha geral em {nome}: {e}", exc_info=True)
                    nav._screenshot_debug(f"hospital_{nome[:15]}_geral")

            if modo_selecionado in ["exportar", "exportar_disp"]:
                modulo_relatorio.gerar_relatorio()
                log.info("✅ Modo 'Somente Exportar' concluído.")
                return 0 if estado.STATUS.tudo_ok() else 1

            # 2. Consolidação no Synapse
            arquivos_prontos = {}
            for i, nome in enumerate(hospitais_escolhidos, 1):
                log.info(f"📤 Synapse [{i}/{len(hospitais_escolhidos)}] {nome}...")
                try:
                    arquivo_synapse = modulo_synapse.processar_synapse_hospital(nav, nome)
                    if arquivo_synapse:
                        arquivos_prontos[nome] = arquivo_synapse
                        estado.STATUS.registrar_email(nome, True)
                    else:
                        estado.STATUS.registrar_email(nome, False)
                except Exception as e:
                    log.error(f"  ✗ Synapse {nome}: {e}")
                    estado.STATUS.registrar_email(nome, False, erro=str(e))

            if modo_selecionado == "synapse":
                modulo_relatorio.gerar_relatorio()
                log.info("✅ Modo 'Exportar + Synapse' concluído.")
                return 0 if estado.STATUS.tudo_ok() else 1

            # 3. Verificação final (repescagem de falhas)
            modulo_relatorio.verificacao_final(nav)

            # 4. Atualização automática de Planilha e E-mails
            log.info(f"🚀 Iniciando disparos automáticos para {len(arquivos_prontos)} hospital(is)...")
            for hosp, arq in arquivos_prontos.items():
                log.info(f"  Processando envio de {hosp}...")
                if modo_selecionado in ["tudo", "planilha"]:
                    modulo_sheets.alimentar_google_sheets(arq, hosp)

                if modo_selecionado in ["tudo", "email"]:
                    emails_destino = modulo_email.buscar_emails_hospital(hosp)
                    if emails_destino:
                        modulo_email.enviar_email(arq, hosp, emails_destino)
                    else:
                        log.warning(f"  ⚠ Sem destinatários configurados na planilha para {hosp}")

        finally:
            elapsed = (time.time() - inicio) / 60
            log.info(f"⏱ Tempo total: {elapsed:.1f} min")
            for obj in (context, browser):
                try:
                    obj.close()
                except Exception:
                    pass

    return 0 if estado.STATUS.tudo_ok() else 1


if __name__ == "__main__":
    sys.exit(main())
