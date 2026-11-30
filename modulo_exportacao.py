import time
from pathlib import Path
from typing import Optional

import config
import estado
from estado import log
from navegador import Nav, trocar_visao, _reentrar
from arquivos import baixar_e_renomear


URL_ERRO_TABULAR = "https://dashboard.epimedmonitor.com/Error.htm?aspxerrorpath=/AppTabular/TabularViewer.aspx"

def _clicar_e_baixar_com_retry_erro(
    nav: Nav,
    nome_etapa: str,
    acao_clique,
    timeout: int,
    max_tentativas_clique: int = 3,
    timeout_erro_rapido: int = 600,
) -> Optional[Path]:
    for tentativa in range(1, max_tentativas_clique + 1):
        timeout_tentativa = timeout if tentativa == max_tentativas_clique else min(timeout, timeout_erro_rapido)
        resultado = baixar_e_renomear(nav, nome_etapa, acao_clique, timeout=timeout_tentativa)
        if resultado:
            return resultado

        url_atual = ""
        try:
            url_atual = nav.page.url or ""
        except Exception:
            pass

        if URL_ERRO_TABULAR in url_atual or "Error.htm" in url_atual:
            log.warning(
                f"  ⚠ redirecionou para página de erro ({url_atual}) ao exportar "
                f"[tentativa {tentativa}/{max_tentativas_clique}]"
            )
            if tentativa < max_tentativas_clique:
                try:
                    log.info("  ↻ dando refresh na página de erro...")
                    nav.page.reload(wait_until="domcontentloaded", timeout=20000)
                    nav.esperar_loading(extra=0.5)
                except Exception:
                    pass

                try:
                    url_apos_reload = nav.page.url or ""
                    if URL_ERRO_TABULAR in url_apos_reload or "Error.htm" in url_apos_reload:
                        log.info("  ↩ voltando para a tela anterior após erro...")
                        nav.page.go_back(wait_until="domcontentloaded", timeout=20000)
                        nav.esperar_loading(extra=1.0)
                except Exception:
                    pass

                time.sleep(1.5)
                continue

        return None

    return None

def exportar_principal(nav: Nav, pasta: Path, etapa: dict, config_hosp: dict = None) -> Optional[Path]:
    timeout_base = max(etapa.get("timeout", config.TIMEOUT_DOWNLOAD), config.TIMEOUT_DOWNLOAD)
    incremento = getattr(config, "INCREMENTO_TIMEOUT_EXP", 240)

    for t in range(config.RETENTATIVAS_ETAPA):
        eh_ultima = (t == config.RETENTATIVAS_ETAPA - 1)
        timeout_atual = timeout_base + (t * incremento) + (180 if eh_ultima else 0)
        try:
            trocar_visao(nav, etapa["visao"])
            nav.esperar_loading()
            nav.click_xpath(etapa["menu"])
            if etapa.get("submenu"):
                nav.click_xpath(etapa["submenu"])
            nav.click_id("ctl00_ctl00_SubMenu_HyperLink0")
            nav.fill_js_id("BeginDateTextBox", estado.PERIODO.data_inicio)
            
            if t > 0:
                log.info(f"  ⏳ limite de espera estendido para: {timeout_atual}s")
                
            resultado = _clicar_e_baixar_com_retry_erro(
                nav,
                etapa["nome"],
                lambda: nav.click_id("ctl00_ctl00_BodyContent_BodyContent_btnExportar"),
                timeout=timeout_atual,
                max_tentativas_clique=3,
            )
            if resultado:
                return resultado
            log.warning(f"  ⚠ tentativa {t+1}/{config.RETENTATIVAS_ETAPA}: arquivo inválido, recarregando página e aguardando {2*(t+1)}s...")
            try:
                nav.ir(config.URL_EXPORT_GERAL)
                nav.esperar_loading(extra=1.0)
            except Exception:
                pass
            time.sleep(2 * (t + 1))

        except RuntimeError:
            log.info(f"  🔄 reiniciado — reentrando (tentativa {t+1}/{config.RETENTATIVAS_ETAPA})")
            if config_hosp:
                try:
                    _reentrar(nav, config_hosp, pasta)
                except Exception as e:
                    log.error(f"  ✗ reentrada falhou: {e}")
        except Exception as e:
            nav._screenshot_debug(f"principal_{etapa['nome'][:20]}_t{t+1}")
            log.warning(f"  ⚠ tentativa {t+1}/{config.RETENTATIVAS_ETAPA}: {str(e).split(chr(10))[0][:100]}")
            try:
                nav.ir(config.URL_EXPORT_GERAL)
                nav.esperar_loading(0)
            except Exception:
                pass
            time.sleep(2 * (t + 1))
    return None


def _preencher_datas_neo_ped(nav: Nav, etapa: dict) -> bool:
    url_form = etapa.get("url") or config.URL_EXPORT_NEO

    if etapa.get("url"):
        nav.ir(etapa["url"])
    elif etapa.get("click_id"):
        nav.click_id(etapa["click_id"])

    try:
        nav.page.locator("#form__input--begin-date").wait_for(state="visible", timeout=60_000)
    except Exception:
        log.warning("  ⚠ campo begin-date não apareceu — recarregando página")
        nav.ir(url_form)
        try:
            nav.page.locator("#form__input--begin-date").wait_for(state="visible", timeout=60_000)
        except Exception:
            log.warning("  ⚠ formulário ausente mesmo após reload")
            return False

    log.debug(f"  ✎ preenchendo datas: {estado.PERIODO.data_inicio} → {estado.PERIODO.data_fim}")

    def _preencher_campo(selector: str, valor: str) -> None:
        el = nav.page.locator(selector).first
        el.click(timeout=config.TIMEOUT_ELEMENTO)
        el.press("Control+a")
        el.press("Delete")
        el.fill(valor, timeout=config.TIMEOUT_ELEMENTO)
        el.evaluate(
            "(e, v) => { e.value = v; "
            "e.dispatchEvent(new Event('input',  {bubbles:true})); "
            "e.dispatchEvent(new Event('change', {bubbles:true})); "
            "e.dispatchEvent(new Event('blur',   {bubbles:true})); }",
            valor
        )
        time.sleep(0.4)

    _preencher_campo("#form__input--begin-date", estado.PERIODO.data_inicio)
    _preencher_campo("#form__input--end-date",   estado.PERIODO.data_fim)

    campo_inicio = nav.page.locator("#form__input--begin-date").first
    campo_fim    = nav.page.locator("#form__input--end-date").first

    val_inicio = campo_inicio.input_value()
    val_fim    = campo_fim.input_value()
    log.debug(f"  ✎ valores confirmados: '{val_inicio}' → '{val_fim}'")

    if not val_inicio or not val_fim:
        log.warning("  ⚠ campos de data vazios após preenchimento")
        return False

    try:
        nav.page.locator("#btnAsyncPostBackExecutar").wait_for(state="visible", timeout=20_000)
    except Exception:
        log.warning("  ⚠ botão Executar não apareceu em 20s")
        return False

    fim_btn = time.time() + 10
    while time.time() < fim_btn:
        try:
            disabled = nav.page.locator("#btnAsyncPostBackExecutar").first.get_attribute("disabled", timeout=2_000)
            if disabled is None:
                break  
            log.debug("  ⏳ botão Executar desabilitado — aguardando validação do formulário")
            time.sleep(1)
        except Exception:
            break
    else:
        log.warning("  ⚠ botão Executar continuou desabilitado após 10s")

    return True

def exportar_neo_ped(nav: Nav, pasta: Path, etapa: dict, config_hosp: dict = None) -> Optional[Path]:
    timeout_base = max(etapa.get("timeout", config.TIMEOUT_DOWNLOAD), config.TIMEOUT_DOWNLOAD)
    incremento = getattr(config, "INCREMENTO_TIMEOUT_EXP", 240)

    for t in range(config.RETENTATIVAS_ETAPA):
        eh_ultima = (t == config.RETENTATIVAS_ETAPA - 1)
        timeout_atual = timeout_base + (t * incremento) + (180 if eh_ultima else 0)
        limite_global = timeout_atual + 240 
        inicio_tentativa = time.time()
        try:
            log.info(f"  ▷ neo_ped tentativa {t+1}/{config.RETENTATIVAS_ETAPA}: {etapa['nome']}")
            if etapa.get("visao"):
                trocar_visao(nav, etapa["visao"])
                nav.esperar_loading(extra=0.5)

            for xp in etapa.get("abrir_menu", []):
                nav.click_xpath(xp)

            if not _preencher_datas_neo_ped(nav, etapa):
                log.warning(f"  ⚠ tentativa {t+1}: formulário não preenchido")
                time.sleep(3 * (t + 1))
                continue

            if time.time() - inicio_tentativa > limite_global:
                log.warning(f"  ⚠ tentativa {t+1}: timeout global atingido antes do clique")
                continue

            if t > 0:
                log.info(f"  ⏳ limite de espera estendido para: {timeout_atual}s")

            log.info(f"  ▶ clicando Executar")
            resultado = _clicar_e_baixar_com_retry_erro(
                nav,
                etapa["nome"],
                lambda: nav.click_id("btnAsyncPostBackExecutar"),
                timeout=timeout_atual,
                max_tentativas_clique=3,
            )
            if resultado:
                log.info(f"  ✓ {etapa['nome']} em {time.time()-inicio_tentativa:.0f}s")
                return resultado

            log.warning(f"  ⚠ tentativa {t+1}: arquivo não chegou ou inválido, recarregando página e aguardando {3*(t+1)}s...")
            try:
                url_reset = etapa.get("url") or config.URL_EXPORT_GERAL
                nav.ir(url_reset)
                nav.esperar_loading(extra=1.0)
            except Exception:
                pass
            time.sleep(3 * (t + 1))

        except RuntimeError:
            log.info(f"  🔄 reiniciado — reentrando (tentativa {t+1}/{config.RETENTATIVAS_ETAPA})")
            if config_hosp:
                try:
                    _reentrar(nav, config_hosp, pasta)
                except Exception as e:
                    log.error(f"  ✗ reentrada falhou: {e}")
        except Exception as e:
            decorrido = time.time() - inicio_tentativa
            nav._screenshot_debug(f"neo_ped_{etapa['nome'][:20]}_t{t+1}")
            log.warning(f"  ⚠ tentativa {t+1} falhou em {decorrido:.0f}s: {str(e).split(chr(10))[0][:100]}")
            try:
                url_fallback = etapa.get("url") or config.URL_EXPORT_GERAL
                nav.ir(url_fallback)
                nav.esperar_loading(extra=1.0)
            except Exception:
                pass
            time.sleep(3 * (t + 1))

    return None

def executar_dispositivos(nav: Nav, pasta: Path, etapa: dict, config_hosp: dict = None) -> Optional[Path]:
    timeout_base = max(etapa.get("timeout", config.TIMEOUT_DOWNLOAD), config.TIMEOUT_DOWNLOAD)
    incremento = getattr(config, "INCREMENTO_TIMEOUT_EXP", 240)

    for t in range(config.RETENTATIVAS_ETAPA):
        eh_ultima = (t == config.RETENTATIVAS_ETAPA - 1)
        timeout_atual = timeout_base + (t * incremento) + (180 if eh_ultima else 0)
        try:
            # 1. Clica no menu principal da aba
            nav.click_xpath(etapa["menu"])
            nav.esperar_loading()
            time.sleep(1) 
            
            # 2. Clica no submenu para carregar a página de exportação de dispositivos
            if etapa.get("submenu"):
                nav.click_xpath(etapa["submenu"])
                nav.esperar_loading()

            # 3. Expande o painel NNISS / Dispositivos Invasivos no menu lateral
            try:
                nav.click_id("ctl00_ctl00_SubMenu_pnlNniss")
                time.sleep(0.5)
            except Exception:
                pass
            
            # 4. Clica no link específico de Dispositivos Invasivos
            nav.click_id("ctl00_ctl00_SubMenu_HyperLink4")
            nav.esperar_loading() 

            # 5. Preenche a data inicial de forma segura
            nav.fill_js_id("BeginDateTextBox", estado.PERIODO.data_inicio)
            time.sleep(0.5)
            
            if t > 0:
                log.info(f"  ⏳ limite de espera estendido para: {timeout_atual}s")
                
            # 6. Executa o clique de forma robusta utilizando JavaScript caso o elemento esteja oculto por overlay
            resultado = _clicar_e_baixar_com_retry_erro(
                nav,
                etapa["nome"],
                lambda: nav.page.locator("#ctl00_ctl00_BodyContent_BodyContent_btnExportar").evaluate("e => e.click()"),
                timeout=timeout_atual,
                max_tentativas_clique=3,
            )
            if resultado:
                return resultado
                
            log.warning(f"  ⚠ tentativa {t+1}/{config.RETENTATIVAS_ETAPA}: arquivo inválido, recarregando página e aguardando {2*(t+1)}s...")
            try:
                nav.ir(config.URL_EXPORT_GERAL)
                nav.esperar_loading(extra=1.0)
            except Exception:
                pass
            time.sleep(2 * (t + 1))

        except RuntimeError:
            log.info(f"  🔄 reiniciado — reentrando (tentativa {t+1}/{config.RETENTATIVAS_ETAPA})")
            if config_hosp:
                try:
                    _reentrar(nav, config_hosp, pasta)
                except Exception as e:
                    log.error(f"  ✗ reentrada falhou: {e}")
        except Exception as e:
            nav._screenshot_debug(f"disp_{etapa['nome'][:20]}_t{t+1}")
            log.warning(f"  ⚠ tentativa {t+1} falhou: {str(e).split(chr(10))[0][:100]}")
            try:
                nav.ir(config.URL_EXPORT_GERAL)
            except Exception:
                pass
            time.sleep(3 * (t + 1))
    return None

def executar_etapa(nav: Nav, pasta: Path, etapa: dict, config_hosp: dict = None) -> Optional[Path]:
    if etapa["tipo"] == "principal":
        return exportar_principal(nav, pasta, etapa, config_hosp=config_hosp)
    if etapa["tipo"] == "neo_ped":
        return exportar_neo_ped(nav, pasta, etapa, config_hosp=config_hosp)
    if etapa["tipo"] == "dispositivos":
        return executar_dispositivos(nav, pasta, etapa, config_hosp=config_hosp)
        
    log.error(f"  ✗ tipo de etapa desconhecido: {etapa['tipo']}")
    return None