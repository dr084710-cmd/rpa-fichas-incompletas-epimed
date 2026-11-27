import time
from datetime import datetime
from pathlib import Path
from typing import Optional
from playwright.sync_api import Page, Browser, BrowserContext, TimeoutError as PWTimeout

import config
from estado import log

def _criar_navegador(pw, pasta: Optional[Path] = None) -> tuple[Browser, BrowserContext, Page]:
    launch_args = [
        "--disable-blink-features=AutomationControlled",
        "--disable-extensions",
        "--disable-notifications",
        "--no-sandbox",
        "--disable-setuid-sandbox",
        "--disable-gpu",
        "--disable-dev-shm-usage",
        "--disable-renderer-backgrounding",
        "--disable-background-timer-throttling",
        "--disable-backgrounding-occluded-windows",
        "--dns-prefetch-disable",
    ]
    browser = pw.chromium.launch(headless=config.HEADLESS, args=launch_args)
    context = browser.new_context(
        viewport={"width": 1920, "height": 1080},
        accept_downloads=True,
    )
    context.grant_permissions([])

    page = context.new_page()
    page.set_default_timeout(config.TIMEOUT_ELEMENTO)
    page.set_default_navigation_timeout(config.TIMEOUT_PAGINA)

    return browser, context, page


def set_download_dir(nav: "Nav", pasta: Path) -> None:
    pasta.mkdir(parents=True, exist_ok=True)
    nav._pasta = pasta
    log.debug(f"  📂 pasta de download: {pasta}")


class Nav:
    def __init__(self, page: Page, context: BrowserContext, browser: Browser,
                 playwright_instance, pasta_atual: Optional[Path] = None):
        self.page    = page
        self.context = context
        self.browser = browser
        self._pw     = playwright_instance
        self._pasta  = pasta_atual

    def _vivo(self) -> bool:
        try:
            _ = self.page.url
            return True
        except Exception:
            return False

    def _screenshot_debug(self, prefixo: str) -> None:
        try:
            ts   = datetime.now().strftime("%H%M%S")
            nome = f"{prefixo}_{ts}.png"
            self.page.screenshot(path=str(config.PASTA_SCREENSHOTS / nome))
            log.debug(f"  📷 screenshot: {nome}")
        except Exception:
            pass

    def _reiniciar(self) -> None:
        log.warning("🔄 Contexto morto — reiniciando navegador...")
        for obj in (self.context, self.browser):
            try:
                obj.close()
            except Exception:
                pass

        for tentativa in range(1, 6):
            espera = min(5 * tentativa, 20)
            log.info(f"🔄 Aguardando {espera}s... (tentativa {tentativa}/5)")
            time.sleep(espera)
            try:
                self.browser, self.context, self.page = _criar_navegador(self._pw, self._pasta)
                _login_direto(self.page)
                log.info("✓ Navegador reiniciado e logado")
                return
            except Exception as e:
                log.warning(f"  ⚠ reinício falhou ({tentativa}/5): {str(e).split(chr(10))[0][:120]}")
                try:
                    self.browser.close()
                except Exception:
                    pass

        raise RuntimeError("Não foi possível reiniciar o navegador após 5 tentativas")

    def click(self, selector: str) -> None:
        for tentativa in range(3):
            try:
                if not self._vivo():
                    self._reiniciar()
                    raise RuntimeError("REINICIADO")

                if tentativa == 0:
                    self.page.locator(selector).first.click(timeout=config.TIMEOUT_ELEMENTO)
                elif tentativa == 1:
                    self.page.locator(selector).first.evaluate("e => e.click()")
                else:
                    try:
                        self.page.evaluate(
                            "document.querySelectorAll("
                            "'.loadingImg,.ui-widget-overlay,.modal-backdrop,.blockUI'"
                            ").forEach(e => e.remove());"
                        )
                    except Exception:
                        pass
                    el = self.page.locator(selector).first
                    el.scroll_into_view_if_needed(timeout=config.TIMEOUT_ELEMENTO)
                    el.evaluate("e => e.click()")
                return

            except RuntimeError:
                raise
            except Exception as exc:
                if tentativa == 2:
                    self._screenshot_debug(f"click_falhou_{selector[:30].replace('/', '_')}")
                    raise
                time.sleep(2 ** tentativa)

    def click_xpath(self, xpath: str) -> None:
        self.click(f"xpath={xpath}")

    def click_id(self, element_id: str) -> None:
        self.click(f"#{element_id}")

    def click_link_text(self, text: str) -> None:
        self.page.get_by_text(text, exact=True).first.click(timeout=config.TIMEOUT_ELEMENTO)

    def click_js(self, selector: str) -> None:
        self.page.locator(selector).first.evaluate("e => e.click()")

    def click_js_xpath(self, xpath: str) -> None:
        self.click_js(f"xpath={xpath}")

    def fill(self, selector: str, texto: str, enter: bool = False) -> None:
        el = self.page.locator(selector).first
        try:
            el.clear(timeout=config.TIMEOUT_ELEMENTO)
            el.fill(texto, timeout=config.TIMEOUT_ELEMENTO)
        except Exception:
            el.evaluate(
                "(e, v) => { e.value = v; "
                "e.dispatchEvent(new Event('input')); "
                "e.dispatchEvent(new Event('change')); }",
                texto
            )
        if enter:
            el.press("Enter")

    def fill_js(self, selector: str, texto: str) -> None:
        self.page.locator(selector).first.evaluate(
            "(e, v) => { e.value = v; "
            "e.dispatchEvent(new Event('change')); "
            "e.dispatchEvent(new Event('blur')); }",
            texto
        )

    def fill_id(self, element_id: str, texto: str, enter: bool = False) -> None:
        self.fill(f"#{element_id}", texto, enter=enter)

    def fill_js_id(self, element_id: str, texto: str) -> None:
        self.fill_js(f"#{element_id}", texto)

    def ir(self, url: str) -> None:
        try:
            self.page.goto(url, timeout=config.TIMEOUT_PAGINA, wait_until="commit")
        except PWTimeout:
            log.warning(f"  ⚠ page-load timeout em {url} — continuando")
        except Exception as exc:
            msg = str(exc).lower()
            if "err_aborted" in msg:
                log.debug(f"  ERR_ABORTED em {url} — redirect normal, continuando")
                try:
                    self.page.wait_for_load_state("domcontentloaded", timeout=30_000)
                except Exception:
                    pass
                return
            if not self._vivo():
                self._reiniciar()
                self.ir(url)
            else:
                raise

    def esperar_loading(self, extra: float = 0.5, timeout_ms: int = 15_000) -> None:
        for sel in [".loadingImg", ".blockUI", ".ui-widget-overlay"]:
            try:
                loc = self.page.locator(sel).first
                if loc.is_visible():
                    loc.wait_for(state="hidden", timeout=timeout_ms)
            except Exception:
                pass
        if extra:
            time.sleep(extra)

    def wait_for(self, selector: str) -> None:
        self.page.locator(selector).first.wait_for(state="visible", timeout=config.TIMEOUT_ELEMENTO)

    def wait_for_id(self, element_id: str) -> None:
        self.wait_for(f"#{element_id}")


def _login_direto(page: Page) -> None:
    page.goto(config.URL_LOGIN, timeout=60_000, wait_until="commit")
    try:
        page.wait_for_load_state("domcontentloaded", timeout=30_000)
    except Exception:
        pass

    if "login" not in page.url.lower():
        log.info("  ↩ já logado (redirect automático)")
        return

    page.locator(".choices__item.choices__placeholder").first.click(timeout=40_000)
    page.locator("#choices--form__field-select--access-country-item-choice-6").click(timeout=40_000)
    page.locator("#form__button--enter-access-country").click(timeout=40_000)
    page.locator("#form__field-input--email").fill(config.LOGIN_EMAIL)
    page.locator("#form__field-input--password").fill(config.LOGIN_SENHA)
    page.locator("#form__button--enter-login").click(timeout=40_000)
    page.wait_for_function("() => !window.location.href.includes('login')", timeout=40_000)
    log.info("  ✓ login OK")


def login(nav: Nav) -> None:
    _login_direto(nav.page)


def entrar_hospital(nav: Nav, seletor: tuple, ver_mais_extra: str = None) -> None:
    tipo, valor = seletor
    nav.ir(config.URL_ROLE)
    try:
        nav.page.wait_for_load_state("domcontentloaded", timeout=30_000)
    except Exception:
        pass

    nav.click(".verMais")

    if ver_mais_extra:
        try:
            nav.click_xpath(ver_mais_extra)
            time.sleep(0.3)
        except Exception as e:
            log.warning(f"  ⚠ ver_mais_extra: {e}")

    if tipo == "link_text":
        nav.click_link_text(valor)
    else:
        nav.click_js_xpath(valor)

    try:
        nav.page.wait_for_function(
            "() => !window.location.href.includes('Role.aspx')",
            timeout=config.TIMEOUT_ELEMENTO)
    except Exception:
        pass

    nav.ir(config.URL_DASHBOARD)


def trocar_visao(nav: Nav, id_visao: str) -> None:
    nav.click_id("ddlVisions-button")
    nav.click_id(id_visao)


def _reentrar(nav: Nav, config_hosp: dict, pasta: Path) -> None:
    set_download_dir(nav, pasta)
    entrar_hospital(nav, config_hosp["seletor"], ver_mais_extra=config_hosp.get("ver_mais_extra"))
    if config_hosp.get("ir_export_geral_antes"):
        nav.ir(config.URL_EXPORT_GERAL)