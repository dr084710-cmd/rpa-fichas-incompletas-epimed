import time
from datetime import datetime
from pathlib import Path

import config
import estado
from estado import log
from navegador import Nav, entrar_hospital, set_download_dir
import modulo_exportacao
import modulo_synapse
import modulo_email


def retentar_download(nav: Nav, hospital: str, nome_etapa: str) -> bool:
    config_hosp = config.HOSPITAIS.get(hospital)
    if not config_hosp:
        return False
    etapa = next((e for e in config_hosp["etapas"] if e.get("nome") == nome_etapa), None)
    if not etapa:
        log.error(f"  etapa '{nome_etapa}' não encontrada em {hospital}")
        return False
    pasta = config.PASTA_GLOBAL / hospital
    set_download_dir(nav, pasta)
    try:
        entrar_hospital(nav, config_hosp["seletor"], ver_mais_extra=config_hosp.get("ver_mais_extra"))
        if config_hosp.get("ir_export_geral_antes"):
            nav.ir(config.URL_EXPORT_GERAL)
        arquivo = modulo_exportacao.executar_etapa(nav, pasta, etapa, config_hosp=config_hosp)
        estado.STATUS.registrar_download(hospital, nome_etapa, arquivo)
        return arquivo is not None and arquivo.exists()
    except Exception as e:
        log.error(f"  ✗ retentar_download: {e}")
        estado.STATUS.registrar_download(hospital, nome_etapa, None, erro=str(e))
        return False


def retentar_synapse(nav: Nav, hospital: str) -> bool:
    try:
        ok = modulo_synapse.processar_synapse_hospital(nav, hospital)
        estado.STATUS.registrar_email(hospital, ok)
        return ok
    except Exception as e:
        log.error(f"  ✗ retentar_synapse: {e}")
        estado.STATUS.registrar_email(hospital, False, erro=str(e))
        return False


def gerar_relatorio() -> Path:
    linhas = [
        "=" * 60,
        "RELATÓRIO DE EXECUÇÃO — Epimed",
        f"Período : {estado.PERIODO.data_inicio} até {estado.PERIODO.data_fim}",
        f"Gerado  : {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",
        "=" * 60, "",
        "DOWNLOADS:", "-" * 60,
    ]
    for (hospital, nome), info in sorted(estado.STATUS.downloads.items()):
        marca = "✓" if info.ok else "✗"
        tam   = (f" ({info.arquivo.stat().st_size/1024:.1f} KB)"
                 if info.arquivo and info.arquivo.exists() else "")
        erro  = f"  | ERRO: {info.erro}" if info.erro else ""
        linhas.append(f"  {marca} {hospital:25s} | {nome:35s}{tam}{erro}")

    linhas += ["", "EMAILS (Synapse):", "-" * 60]
    for hospital, info in sorted(estado.STATUS.emails.items()):
        marca = "✓" if info.ok else "✗"
        erro  = f"  | ERRO: {info.erro}" if info.erro else ""
        linhas.append(f"  {marca} {hospital:25s}{erro}")

    ok_dl = sum(1 for d in estado.STATUS.downloads.values() if d.ok)
    ok_em = sum(1 for e in estado.STATUS.emails.values()    if e.ok)
    linhas += [
        "", "=" * 60,
        f"RESUMO  : Downloads {ok_dl}/{len(estado.STATUS.downloads)} | Emails {ok_em}/{len(estado.STATUS.emails)}",
        f"STATUS  : {'✓ TUDO OK' if estado.STATUS.tudo_ok() else '✗ HÁ FALHAS'}",
        "=" * 60,
    ]
    conteudo = "\n".join(linhas)
    print("\n" + conteudo + "\n")
    caminho = config.PASTA_GLOBAL / f"relatorio_{estado.PERIODO.nome_arquivo}.txt"
    caminho.write_text(conteudo, encoding="utf-8")
    log.info(f"📄 Relatório salvo: {caminho}")
    return caminho


def verificacao_final(nav: Nav) -> None:
    log.info("\n" + "=" * 50 + "\nVERIFICAÇÃO FINAL\n" + "=" * 50)
    falhos_dl = estado.STATUS.downloads_falhos()
    if falhos_dl:
        log.warning(f"⚠ {len(falhos_dl)} download(s) com falha — retentando...")
        for hospital, nome_etapa, _ in list(falhos_dl):
            for t in range(1, config.RETENTATIVAS_FINAL + 1):
                log.info(f"  ↻ {hospital} / {nome_etapa} (tentativa {t}/{config.RETENTATIVAS_FINAL})")
                if retentar_download(nav, hospital, nome_etapa):
                    log.info("  ✓ recuperado!")
                    break
                time.sleep(5 * t)
            else:
                log.error(f"  ✗ {hospital} / {nome_etapa} — falhou definitivamente")
    else:
        log.info("✓ Todos os downloads OK")

    falhos_em = estado.STATUS.emails_falhos()
    if falhos_em:
        log.warning(f"⚠ {len(falhos_em)} email(s) com falha — retentando Synapse...")
        for hospital, _ in list(falhos_em):
            for t in range(1, config.RETENTATIVAS_FINAL + 1):
                log.info(f"  ↻ Synapse {hospital} (tentativa {t}/{config.RETENTATIVAS_FINAL})")
                if retentar_synapse(nav, hospital):
                    log.info("  ✓ recuperado!")
                    break
                time.sleep(5 * t)
            else:
                log.error(f"  ✗ Synapse {hospital} — falhou definitivamente")
    else:
        log.info("✓ Todos os emails OK")

    gerar_relatorio()
    if not estado.STATUS.tudo_ok():
        modulo_email.enviar_email_aviso()
    else:
        log.info("\n🎉 TUDO FUNCIONOU PERFEITAMENTE!")
        modulo_email.enviar_email_sucesso()
