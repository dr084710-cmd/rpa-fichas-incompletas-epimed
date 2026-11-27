import time
from pathlib import Path
import pandas as pd

import config
import estado
from estado import log
from navegador import Nav, set_download_dir
from arquivos import baixar_e_renomear


def precisa_reprocessar(caminho_arquivo: Path) -> bool:
    """Lê o Excel e verifica se as colunas falharam na identificação."""
    try:
        df = pd.read_excel(caminho_arquivo)
        texto_erro = "(código não identificado)"
        
        if 'Hospital' not in df.columns or 'Unidade' not in df.columns:
            return False 

        hospital_invalido = (df['Hospital'] == texto_erro).all()
        unidade_invalida = (df['Unidade'] == texto_erro).all()
        
        return hospital_invalido and unidade_invalida
    except Exception as e:
        log.warning(f"  ⚠ Erro ao ler o Excel para validação: {e}")
        return False


def processar_synapse_hospital(nav: Nav, nome_hospital: str) -> bool:
    pasta = config.PASTA_GLOBAL / nome_hospital
    pasta.mkdir(parents=True, exist_ok=True)

    etapas_esperadas = len(config.HOSPITAIS.get(nome_hospital, {}).get("etapas", []))

    arquivos_hoje = [
        f for f in pasta.iterdir()
        if f.is_file()
        and estado.PERIODO.nome_arquivo in f.name
        and not f.name.startswith("Fichas_")
        and not f.name.startswith("~$")
        and not f.name.startswith("Disp_")
    ]
    
    if not arquivos_hoje:
        log.warning(f"  [{nome_hospital}] sem arquivos do período — pulando Synapse")
        return False

    if len(arquivos_hoje) < etapas_esperadas:
        log.warning(f"  [{nome_hospital}] Faltam arquivos! (Tem {len(arquivos_hoje)} de {etapas_esperadas}). Pulando Synapse e aguardando repescagem.")
        return False

    log.info(f"  --- Synapse: {nome_hospital} (Base completa: {len(arquivos_hoje)} arquivo(s)) ---")

    SELETORES_DOWNLOAD = [
        "#download-button",
        "button:has-text('Baixar Relatório Consolidado')",
        "button:has-text('Baixar Relatório')",
        "button:has-text('Download')",
        "a:has-text('Baixar Relatório Consolidado')",
        "[id*='download']",
    ]

    n_arq   = len(arquivos_hoje)
    tam_mb  = sum(f.stat().st_size for f in arquivos_hoje) / 1_048_576
    log.info(f"  [{nome_hospital}] {n_arq} arquivo(s), {tam_mb:.1f} MB total")

    minutos_proc = min(5, max(3, 3 + int(tam_mb / 30)))
    minutos_dl   = min(5, max(3, 3 + int(tam_mb / 30))) 

    TIMEOUT_SYNAPSE_PROC = minutos_proc * 60_000
    TIMEOUT_SYNAPSE_DL   = minutos_dl  * 60

    for t in range(3):
        try:
            nav.ir(config.URL_SYNAPSE)
            set_download_dir(nav, pasta)

            # Clica em "Projetos Públicos" no modal inicial do Synapse, se aparecer
            try:
                btn_projetos = nav.page.get_by_text("Projetos Públicos", exact=False).first
                btn_projetos.wait_for(state="visible", timeout=8_000)
                btn_projetos.click()
                log.info(f"  [{nome_hospital}] região 'Projetos Públicos' selecionada")
                time.sleep(0.8)
            except Exception:
                pass

            nav.click_id("fichasLink")
            time.sleep(1)

            upload = nav.page.locator("#file-upload")
            upload.wait_for(state="attached", timeout=config.TIMEOUT_ELEMENTO)
            upload.set_input_files([str(f) for f in arquivos_hoje])
            time.sleep(1.5)

            nav.click_id("execute-button")
            log.info(f"  [{nome_hospital}] processando Synapse ({len(arquivos_hoje)} arquivo(s))...")

            btn_locator = None
            btn_seletor = None
            fim_espera  = time.time() + TIMEOUT_SYNAPSE_PROC / 1000

            while time.time() < fim_espera:
                for sel in SELETORES_DOWNLOAD:
                    try:
                        loc = nav.page.locator(sel).first
                        if loc.is_visible() and loc.is_enabled():
                            btn_locator = loc
                            btn_seletor = sel
                            break
                    except Exception:
                        pass
                if btn_locator:
                    break
                time.sleep(2)

            if not btn_locator:
                log.error(f"  ✗ botão de download não apareceu após {TIMEOUT_SYNAPSE_PROC//1000}s")
                nav._screenshot_debug(f"synapse_{nome_hospital[:15]}_nobtn_t{t+1}")
                time.sleep(3 * (t + 1))
                continue

            log.info(f"  ✓ botão encontrado: {btn_seletor}")
            log.info(f"  [{nome_hospital}] iniciando download (timeout={minutos_dl}min)...")
            baixado = baixar_e_renomear(
                nav, f"Fichas_{nome_hospital}",
                lambda: btn_locator.click(timeout=TIMEOUT_SYNAPSE_DL * 1000, no_wait_after=True),
                timeout=TIMEOUT_SYNAPSE_DL
            )
            
            if not baixado:
                log.warning(f"  ⚠ download Synapse não chegou (tentativa {t+1}/3)")
                nav._screenshot_debug(f"synapse_{nome_hospital[:15]}_nodl_t{t+1}")
                time.sleep(3 * (t + 1))
                continue

            # --- VERIFICAÇÃO DO EXCEL AQUI ---
            if precisa_reprocessar(baixado):
                log.warning(f"  ⚠ [Synapse] Erro '(código não identificado)' detectado! Reprocessando (tentativa {t+1}/3)...")
                try:
                    baixado.unlink() # Apaga o arquivo com erro
                except OSError:
                    pass
                time.sleep(3)
                continue 
            # ---------------------------------
            
            return baixado

        except Exception as e:
            nav._screenshot_debug(f"synapse_{nome_hospital[:15]}_t{t+1}")
            log.warning(f"  ⚠ Synapse tentativa {t+1}/3: {str(e).split(chr(10))[0][:80]}")
            time.sleep(3 * (t + 1))

    log.error(f"  ✗ Synapse {nome_hospital} falhou após 3 tentativas")
    return None


def fluxo_synapse(nav: Nav, hospitais: list[str] = None) -> None:
    log.info("=== SYNAPSE ===")
    for nome in (hospitais or list(config.HOSPITAIS.keys())):
        try:
            ok = processar_synapse_hospital(nav, nome)
            estado.STATUS.registrar_email(nome, ok)
        except Exception as e:
            log.error(f"  ✗ Synapse {nome}: {e}")
            estado.STATUS.registrar_email(nome, False, erro=str(e))
    log.info("=== SYNAPSE FINALIZADO ===")
