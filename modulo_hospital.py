import config
import estado
from estado import log
from navegador import Nav, entrar_hospital, set_download_dir
from arquivos import limpar_pasta
import modulo_exportacao


def processar_hospital(nav: Nav, nome: str, config_hosp: dict, _passo_cb=None) -> None:
    separador = "=" * 50
    log.info(separador)
    log.info(f"  HOSPITAL: {nome}")
    log.info(separador)

    pasta = config.PASTA_GLOBAL / nome
    pasta.mkdir(parents=True, exist_ok=True)
    limpar_pasta(pasta)
    set_download_dir(nav, pasta)

    entrar_hospital(nav, config_hosp["seletor"], ver_mais_extra=config_hosp.get("ver_mais_extra"))
    if config_hosp.get("ir_export_geral_antes"):
        nav.ir(config.URL_EXPORT_GERAL)

    for etapa in config_hosp["etapas"]:
        nome_etapa = etapa.get("nome", "?")
        log.info(f"  → {nome_etapa}")
        try:
            arquivo = modulo_exportacao.executar_etapa(nav, pasta, etapa, config_hosp=config_hosp)
            estado.STATUS.registrar_download(nome, nome_etapa, arquivo)
            if arquivo:
                log.info(f"  ✓ {nome_etapa} OK")
                if _passo_cb:
                    _passo_cb(f"✓ {nome_etapa[:45]}")
            else:
                log.error(f"  ✗ {nome_etapa} FALHOU")
                if _passo_cb:
                    _passo_cb(f"✗ {nome_etapa[:45]}")
        except Exception as e:
            msg = str(e).split(chr(10))[0][:100]
            log.error(f"  ✗ {nome_etapa}: {msg}")
            estado.STATUS.registrar_download(nome, nome_etapa, None, erro=msg)
            if _passo_cb:
                _passo_cb(f"✗ {nome_etapa[:45]}")
