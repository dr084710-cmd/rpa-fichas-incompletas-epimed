import time
from pathlib import Path
from typing import Optional
from playwright.sync_api import TimeoutError as PWTimeout

import config
import estado
from estado import log
from navegador import Nav

def _arquivo_liberado(p: Path) -> bool:
    try:
        with open(p, "a"):
            return True
    except (PermissionError, OSError):
        return False

def snapshot_pasta(pasta: Path) -> set[str]:
    if not pasta.exists():
        return set()
    return {f.name for f in pasta.iterdir() if f.is_file()}

def _esperar_estabilizar(arquivo: Path,estavel_s: int = config.TIMEOUT_ESTAVEL,timeout_s: int = getattr(config, "TIMEOUT_ESTABILIZAR", 180),) -> bool:
    tam_anterior:   int   = -1
    inicio_estavel: float = time.time()
    fim = time.time() + timeout_s

    while time.time() < fim:
        try:
            tam = arquivo.stat().st_size
        except OSError:
            time.sleep(0.5)
            continue

        if tam != tam_anterior:
            tam_anterior   = tam
            inicio_estavel = time.time()
            log.debug(f"  📥 crescendo: {tam/1024:.1f} KB")
        else:
            decorrido = time.time() - inicio_estavel
            if decorrido >= estavel_s:
                log.info(f"  ✓ download estável: {tam/1024:.1f} KB")
                return True

        time.sleep(0.5)

    log.warning(f"  ⚠ arquivo não estabilizou em {timeout_s}s")
    return False

def _validar_excel(p: Path, ignorar_limite_10kb: bool = False) -> bool:
    tamanho = p.stat().st_size
    limite_tamanho = config.TAMANHO_MINIMO_BYTES if ignorar_limite_10kb else config.TAMANHO_MINIMO_EXCEL
    
    if tamanho < limite_tamanho:
        log.warning(f"  ⚠ {p.name}: muito pequeno ({tamanho} bytes) — descartando")
        return False

    if p.suffix.lower() not in (".xlsx", ".xls"):
        return True

    try:
        import openpyxl
        wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
        for ws in wb.worksheets:
            for row in ws.iter_rows():
                for cell in row:
                    if cell.value not in (None, ""):
                        wb.close()
                        return True
        wb.close()
        log.warning(f"  ⚠ {p.name}: sem células preenchidas — arquivo em branco")
        return False
    except ImportError:
        return True
    except Exception as e:
        log.warning(f"  ⚠ não consegui validar {p.name}: {e} — aceitando pelo tamanho")
        return True

def baixar_e_renomear(nav: Nav, nome_final: str, acao_clique, timeout: int = config.TIMEOUT_DOWNLOAD) -> Optional[Path]:
    pasta = nav._pasta or config.PASTA_GLOBAL
    pasta.mkdir(parents=True, exist_ok=True)

    log.info(f"  ↓ iniciando download: {nome_final}")
    try:
        with nav.page.expect_download(timeout=timeout * 1_000) as dl_info:
            acao_clique()

        download = dl_info.value
        nome_original = download.suggested_filename or "download"
        sufixo = Path(nome_original).suffix or ".xlsx"

        log.info(f"  ⏳ salvando {nome_original} ({sufixo})...")

        destino = pasta / f"{nome_final}_{estado.PERIODO.nome_arquivo}{sufixo}"
        if destino.exists():
            destino.unlink()

        download.save_as(str(destino))

        timeout_estab = max(timeout, getattr(config, "TIMEOUT_ESTABILIZAR", 180))
        if not _esperar_estabilizar(destino, estavel_s=config.TIMEOUT_ESTAVEL, timeout_s=timeout_estab):
            log.warning(f"  ⚠ {nome_final}: não estabilizou após save_as")
            try: destino.unlink()
            except: pass
            return None

        is_excecao = any(h in nome_final for h in ["HCFMUSP", "Hospitais Federais (INCAs)"])

        if not _validar_excel(destino, ignorar_limite_10kb=is_excecao):
            log.warning(f"  ⚠ {nome_final}: não passou na validação de integridade")
            try: destino.unlink()
            except: pass
            return None

        log.info(f"  ✓ salvo: {destino.name} ({destino.stat().st_size/1024:.1f} KB)")
        return destino

    except PWTimeout:
        log.error(f"  ✗ timeout ({timeout}s): download de {nome_final} não iniciou")
        return None
    except Exception as e:
        log.error(f"  ✗ erro no download de {nome_final}: {str(e).split(chr(10))[0][:120]}")
        return None

def limpar_pasta(pasta: Path) -> int:
    if not pasta.exists():
        return 0
    n = 0
    for f in pasta.iterdir():
        if f.is_file():
            try:
                f.unlink()
                n += 1
            except PermissionError:
                log.debug(f"  ⏭ arquivo em uso (ignorado): {f.name}")
            except Exception as e:
                log.warning(f"  ⚠ não apaguei {f.name}: {e}")
    if n:
        log.info(f"  🗑 {n} arquivo(s) antigo(s) removido(s)")
    return n