"""
╔══════════════════════════════════════════════════════════════════╗
║        AUTOMATIZADOR DE JUICIOS DE EVALUACIÓN - SOFÍA PLUS       ║
║                         SENA Colombia                            ║
╚══════════════════════════════════════════════════════════════════╝

REQUISITOS:
    pip install selenium pandas openpyxl webdriver-manager xlrd reportlab

USO:
    python sofia_plus_juicios.py
"""

# ── Stdlib ────────────────────────────────────────────────────────
import os
import sys
import time
import glob
import unicodedata
import re as _re
import io
import threading
import subprocess
import base64
from pathlib import Path
from datetime import datetime, timezone, timedelta
from dataclasses import dataclass, field
from typing import Optional, List, Tuple
from xml.sax.saxutils import escape as _xml_escape

# ── Habilitar ANSI en Windows ─────────────────────────────────────
if sys.platform == "win32":
    import ctypes
    ctypes.windll.kernel32.SetConsoleMode(
        ctypes.windll.kernel32.GetStdHandle(-11), 7
    )

# ── Dependencias opcionales ───────────────────────────────────────
try:
    from reportlab.lib.pagesizes import letter
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.lib.enums import TA_LEFT, TA_CENTER
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
        HRFlowable, PageBreak, KeepTogether,
    )
    from reportlab.platypus.flowables import HRFlowable

    # Colores institucionales SENA
    _SENA_AZUL   = colors.HexColor("#1F497D")
    _SENA_GREEN  = colors.HexColor("#39A935")
    _ROJO_PDF    = colors.HexColor("#C00000")
    _NARANJA_PDF = colors.HexColor("#FF8000")
    _GRIS_CLARO  = colors.HexColor("#F2F2F2")
    _GRIS_LINEA  = colors.HexColor("#CCCCCC")

    PDF_DISPONIBLE = True
except ImportError as e:
    print(f"[DEBUG] reportlab ImportError: {e}")
    PDF_DISPONIBLE = False
except Exception as e:
    print(f"[DEBUG] Error inesperado al importar reportlab: {e}")
    PDF_DISPONIBLE = False

# ── Pandas ────────────────────────────────────────────────────────
import pandas as pd

# ── Selenium ──────────────────────────────────────────────────────
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.edge.service import Service as EdgeService
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException
from webdriver_manager.chrome import ChromeDriverManager

try:
    from webdriver_manager.microsoft import EdgeChromiumManager
except ImportError:
    EdgeChromiumManager = None

# ── Tkinter ───────────────────────────────────────────────────────


# ══════════════════════════════════════════════════════════════════
#  CONFIGURACIÓN GLOBAL
# ══════════════════════════════════════════════════════════════════

URL_LOGIN       = "http://senasofiaplus.edu.co/sofia-public/"
_CARPETA_DEFAULT  = os.environ.get("SOFIA_CARPETA", str(Path.home() / "Downloads" / "SofiaJuicios"))
_CONFIG_FILE      = str(Path.home() / ".sofia_plus_config.txt")
_CHROMEDRIVER_CACHE = str(Path.home() / ".sofia_plus_chromedriver.txt")
_EDGEDRIVER_CACHE   = str(Path.home() / ".sofia_plus_edgedriver.txt")
_LOGIN_CACHE_FILE   = str(Path.home() / ".sofia_plus_login_selector.txt")

ESPERA_MAX    = 12   # segundos
PAUSA_CORTA   = 0.4
MAX_PAGINAS   = 200


# ── Paleta de colores y fuentes (UI) ─────────────────────────────
@dataclass(frozen=True)
class Theme:
    SENA_GREEN  : str = "#39A935"
    SENA_DGREEN : str = "#007832"
    SENA_LGRAY  : str = "#F2F2F2"
    WHITE       : str = "#FFFFFF"
    BG          : str = "#F2F2F2"
    CARD        : str = "#FFFFFF"
    BTN_HOV     : str = "#005A20"
    DANGER      : str = "#C00000"
    LOG_BG      : str = "#1A2B1A"
    LOG_FG      : str = "#E0F0E0"
    TAB_BG      : str = "#D6ECD6"
    F_TITLE     : tuple = ("Arial", 15, "bold")
    F_LABEL     : tuple = ("Arial", 9)
    F_BTN       : tuple = ("Arial", 10, "bold")
    F_LOG       : tuple = ("Consolas", 9)
    F_HINT      : tuple = ("Arial", 8, "italic")

T = Theme()

# ── Consola ANSI ──────────────────────────────────────────────────
VERDE   = "\033[92m"
ROJO    = "\033[91m"
AMARILLO= "\033[93m"
AZUL    = "\033[94m"
RESET   = "\033[0m"
NEGRITA = "\033[1m"

# ── Callback de log (usado por el servidor web para SSE) ─────────
import contextvars as _cv
_log_ctx: _cv.ContextVar = _cv.ContextVar("sofia_log_cb", default=None)

def _emit(level: str, msg: str) -> None:
    cb = _log_ctx.get()
    if cb:
        cb(level, msg)

def ok(msg):
    _emit('ok', msg)
    print(f"  {VERDE}✔{RESET}  {msg}")
def err(msg):
    _emit('err', msg)
    print(f"  {ROJO}✘{RESET}  {msg}")
def info(msg):
    _emit('info', msg)
    print(f"  {AZUL}→{RESET}  {msg}")
def titulo(msg):
    _emit('titulo', msg)
    print(f"\n{NEGRITA}{AMARILLO}{'═'*60}{RESET}")
    print(f"{NEGRITA}{AMARILLO}  {msg}{RESET}")
    print(f"{NEGRITA}{AMARILLO}{'═'*60}{RESET}\n")


# ══════════════════════════════════════════════════════════════════
#  PERSISTENCIA DE CONFIGURACIÓN
# ══════════════════════════════════════════════════════════════════

def _leer_archivo(path: str, default: str = "") -> str:
    try:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return f.read().strip()
    except OSError:
        pass
    return default


def _escribir_archivo(path: str, contenido: str) -> None:
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(contenido)
    except OSError:
        pass


def cargar_carpeta() -> str:
    env = os.environ.get("SOFIA_CARPETA", "").strip()
    if env:
        os.makedirs(env, exist_ok=True)
        return env
    ruta = _leer_archivo(_CONFIG_FILE)
    if ruta and os.path.isdir(ruta):
        return ruta
    return _CARPETA_DEFAULT


def guardar_carpeta(ruta: str) -> None:
    _escribir_archivo(_CONFIG_FILE, ruta)


# ── Estado de la carpeta de descarga (mutable, compartido) ────────
class _Config:
    carpeta_descarga: str = cargar_carpeta()

cfg = _Config()


# ══════════════════════════════════════════════════════════════════
#  DRIVER / NAVEGADOR
# ══════════════════════════════════════════════════════════════════

def _chromium_sistema() -> str:
    """Detecta Chromium instalado en el sistema (Linux/Oracle/Docker/snap)."""
    import shutil
    for binario in ("chromium-browser", "chromium", "chromium-browser-stable"):
        ruta = shutil.which(binario)
        if ruta:
            return ruta
    for ruta in ("/usr/bin/chromium-browser", "/usr/bin/chromium", "/snap/bin/chromium"):
        if os.path.exists(ruta):
            return ruta
    return ""


def _chromedriver_sistema() -> str:
    """Detecta chromedriver instalado en el sistema (Linux/Oracle/Docker/snap)."""
    import shutil
    for binario in ("chromedriver", "chromium.chromedriver"):
        ruta = shutil.which(binario)
        if ruta:
            return ruta
    for ruta in ("/usr/bin/chromedriver", "/snap/bin/chromium.chromedriver"):
        if os.path.exists(ruta):
            return ruta
    return ""


def _chrome_disponible() -> bool:
    import shutil
    if shutil.which("google-chrome") or shutil.which("google-chrome-stable"):
        return True
    if sys.platform == "win32":
        rutas = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        ]
        return any(os.path.exists(r) for r in rutas)
    if sys.platform == "darwin":
        return os.path.exists(
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
        )
    return False


def _edge_disponible() -> bool:
    import shutil
    if shutil.which("msedge") or shutil.which("microsoft-edge"):
        return True
    if sys.platform == "win32":
        rutas = [
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        ]
        return any(os.path.exists(r) for r in rutas)
    if sys.platform == "darwin":
        return os.path.exists(
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"
        )
    return False


def _driver_version_valida(driver_path: str) -> bool:
    """Ejecuta 'driver --version' para confirmar que el binario cacheado
    sigue siendo utilizable (no corrupto, no borrado a medias)."""
    import subprocess
    try:
        resultado = subprocess.run(
            [driver_path, "--version"],
            capture_output=True, timeout=5, text=True,
        )
        return resultado.returncode == 0
    except Exception:
        return False


def _obtener_driver_path(cache_file: str, manager_fn) -> str:
    """Obtiene la ruta del driver (chromedriver/edgedriver).

    IMPORTANTE: NO reutilizamos ciegamente el driver cacheado. Chrome/Edge
    se autoactualizan en segundo plano, así que aunque el archivo exista,
    puede haber quedado desincronizado con la versión actual del navegador
    (sintoma tipico: "session not created: This version of ChromeDriver
    only supports Chrome version X"). Por eso SIEMPRE dejamos que
    webdriver-manager verifique la version del navegador instalado y
    descargue el driver correspondiente; webdriver-manager ya mantiene su
    propio cache interno en disco, asi que esto no vuelve a descargar el
    binario si ya es la version correcta -- solo evita servir una version
    vieja "congelada" por nuestro propio archivo de cache.
    """
    try:
        ruta = manager_fn().install()
        _escribir_archivo(cache_file, ruta)
        return ruta
    except Exception as e:
        # Si no hay red o falla webdriver-manager, como ultimo recurso
        # intentamos usar el driver cacheado (mejor eso que nada).
        cached = _leer_archivo(cache_file)
        if cached and os.path.exists(cached) and _driver_version_valida(cached):
            info(f"No se pudo verificar/actualizar el driver ({e}); usando cache local.")
            return cached
        raise


def _aplicar_opciones_comunes(opts) -> None:
    # NOTA: en Chrome headless --headless=new, los prefs de download son ignorados.
    # La ruta real se fija después vía Browser.setDownloadBehavior (ver configurar_driver).
    # Mantenemos los prefs para compatibilidad con Chrome sin headless / versiones antiguas.
    prefs = {
        "download.default_directory": cfg.carpeta_descarga,
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
        "download.open_pdf_in_system_reader": False,
        "safebrowsing.enabled": False,
        "safebrowsing.disable_download_protection": True,
        "profile.default_content_setting_values.automatic_downloads": 1,
        "profile.default_content_settings.popups": 0,
    }
    opts.add_experimental_option("prefs", prefs)
    for arg in [
        "--headless=new", "--window-size=1920,1080", "--no-sandbox", "--no-zygote",
        "--disable-dev-shm-usage", "--disable-features=TranslateUI,BlinkGenPropertyTrees",
        "--disable-notifications", "--disable-blink-features=AutomationControlled",
        "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "--disable-extensions", "--disable-infobars", "--disable-gpu",
        "--no-first-run", "--no-default-browser-check", "--disable-default-apps",
        "--disable-background-networking", "--disable-sync",
        "--disable-translate", "--safebrowsing-disable-download-protection",
    ]:
        opts.add_argument(arg)
    opts.add_experimental_option(
        "excludeSwitches", ["enable-automation", "enable-logging"]
    )
    opts.add_experimental_option("useAutomationExtension", False)


def configurar_driver():
    os.makedirs(cfg.carpeta_descarga, exist_ok=True)

    chromium_bin    = _chromium_sistema()
    chromedriver_bin = _chromedriver_sistema()

    if chromium_bin and chromedriver_bin:
        info(f"Usando Chromium del sistema: {chromium_bin}")
        opts = webdriver.ChromeOptions()
        opts.binary_location = chromium_bin
        _aplicar_opciones_comunes(opts)
        driver = webdriver.Chrome(
            service=ChromeService(chromedriver_bin),
            options=opts,
        )
    elif _chrome_disponible():
        info("Usando Google Chrome")
        opts = webdriver.ChromeOptions()
        _aplicar_opciones_comunes(opts)
        driver = webdriver.Chrome(
            service=ChromeService(
                _obtener_driver_path(_CHROMEDRIVER_CACHE, ChromeDriverManager)
            ),
            options=opts,
        )
    elif _edge_disponible():
        info("Chrome no encontrado — usando Microsoft Edge")
        if EdgeChromiumManager is None:
            raise RuntimeError(
                "NAVEGADOR_NO_ENCONTRADO: webdriver-manager no incluye soporte para Edge."
            )
        opts = webdriver.EdgeOptions()
        _aplicar_opciones_comunes(opts)
        driver = webdriver.Edge(
            service=EdgeService(
                _obtener_driver_path(_EDGEDRIVER_CACHE, EdgeChromiumManager)
            ),
            options=opts,
        )
    else:
        raise RuntimeError(
            "NAVEGADOR_NO_ENCONTRADO: No se encontró Google Chrome ni Microsoft Edge."
        )

    # Crear carpeta temporal exclusiva para esta sesión de descarga.
    # Esto garantiza que sabemos exactamente dónde Chrome dejará el archivo,
    # sin importar qué archivos viejos haya en cfg.carpeta_descarga.
    import uuid as _uuid
    carpeta_tmp = os.path.join(cfg.carpeta_descarga, f"_tmp_{_uuid.uuid4().hex[:8]}")
    os.makedirs(carpeta_tmp, exist_ok=True)

    # Browser.setDownloadBehavior es el método correcto para Chrome headless --headless=new.
    # Page.setDownloadBehavior está deprecado y es ignorado en headless moderno.
    try:
        driver.execute_cdp_cmd(
            "Browser.setDownloadBehavior",
            {
                "behavior":      "allow",
                "downloadPath":  carpeta_tmp,
                "eventsEnabled": True,
            },
        )
    except Exception:
        # Fallback para versiones antiguas de Chrome/Edge
        driver.execute_cdp_cmd(
            "Page.setDownloadBehavior",
            {"behavior": "allow", "downloadPath": carpeta_tmp},
        )

    # Guardar la carpeta temporal en el driver para que descargar_excel la use
    driver._sofia_tmp_dir = carpeta_tmp
    info(f"Carpeta de descarga temporal: {carpeta_tmp}")

    # IMPORTANTE: el cliente HTTP interno de Selenium (Python -> chromedriver)
    # tiene un timeout fijo de 120s (ChromiumRemoteConnection). Si driver.get()
    # tarda más que eso (portal lento/caido o Chrome colgado en la VM), Selenium
    # lanza un ReadTimeoutError feo e inmanejable. Ponemos un page_load_timeout
    # bien por debajo de esos 120s para que salte TimeoutException (que SÍ
    # sabemos capturar) antes de llegar al límite duro del cliente HTTP.
    try:
        driver.set_page_load_timeout(25)
    except Exception:
        pass

    return driver


# ══════════════════════════════════════════════════════════════════
#  HELPERS DE SELENIUM
# ══════════════════════════════════════════════════════════════════

def _js_clic(driver, elemento) -> None:
    """Clic seguro: intenta clic nativo, con fallback a JS."""
    try:
        elemento.click()
    except Exception:
        driver.execute_script(
            "arguments[0].scrollIntoView({block:'center'}); arguments[0].click();",
            elemento,
        )


def _texto_pagina(driver) -> str:
    """Extrae texto del body del contexto actual."""
    try:
        return driver.execute_script(
            "return document.body ? document.body.innerText.toLowerCase() : '';"
        )
    except Exception:
        return ""


def _texto_completo_pagina_y_frames(driver) -> str:
    """
    Extrae todo el texto visible de la página + iframes en una sola pasada JS.
    Evita switch_to.frame repetidos que son costosos.
    """
    script = """
        var texto = document.body ? document.body.innerText.toLowerCase() : '';
        var iframes = document.querySelectorAll('iframe');
        for (var i = 0; i < iframes.length; i++) {
            try {
                var doc = iframes[i].contentDocument || iframes[i].contentWindow.document;
                if (doc && doc.body) texto += ' ' + doc.body.innerText.toLowerCase();
            } catch(e) {}
        }
        return texto;
    """
    try:
        return driver.execute_script(script) or ""
    except Exception:
        return ""


def _iterar_frames(driver):
    """Generador que yield-ea cada iframe del nivel actual (cambia contexto)."""
    try:
        iframes = driver.find_elements(By.TAG_NAME, "iframe")
    except Exception:
        return
    for i, ifr in enumerate(iframes):
        try:
            driver.switch_to.frame(ifr)
            yield i, ifr
        except Exception:
            pass
        finally:
            try:
                driver.switch_to.default_content()
            except Exception:
                pass


def _pagina_contiene(driver, palabras: List[str]) -> bool:
    """
    Busca palabras en la página y sus iframes con una sola llamada JS.
    Sin switch_to — mucho más rápido que iterar frame a frame.
    """
    try:
        driver.switch_to.default_content()
    except Exception:
        pass
    texto = _texto_completo_pagina_y_frames(driver)
    return any(p in texto for p in palabras)


def _esperar_cambio_dom(driver, firma_antes: int, max_seg: float = 0.8) -> None:
    t0 = time.time()
    while time.time() - t0 < max_seg:
        try:
            firma = driver.execute_script(
                "return document.body ? document.body.innerText.length : 0;"
            )
            if firma != firma_antes:
                return
        except Exception:
            return
        time.sleep(0.05)


def _firma_dom(driver) -> int:
    try:
        return driver.execute_script(
            "return document.body ? document.body.innerText.length : 0;"
        )
    except Exception:
        return 0


# ══════════════════════════════════════════════════════════════════
#  LOGIN
# ══════════════════════════════════════════════════════════════════

# ── XPath único que cubre todos los selectores de usuario en una sola consulta DOM ──
_XPATH_USUARIO = (
    "//input[@name='j_username' or @name='username' or @name='usuario'"
    "       or @id='j_username' or @id='username' or @id='usuario'"
    "       or @type='text'"
    "       or contains(@placeholder,'suario') or contains(@placeholder,'ocumento')]"
    "[not(@type='hidden')][1]"
)
_XPATH_PASSWORD = (
    "//input[@type='password'"
    "       or @name='j_password' or @name='password' or @name='contrasena'"
    "       or @id='j_password' or @id='password'][1]"
)
_XPATH_BOTON = (
    "//input[@type='submit' or @value='Ingresar']"
    " | //button[@type='submit'"
    "            or contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ',"
    "                        'abcdefghijklmnopqrstuvwxyz'),'ingresar')]"
    " | //a[contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ',"
    "                'abcdefghijklmnopqrstuvwxyz'),'ingresar')]"
)

# XPath único que detecta el panel post-login O un mensaje de error — una sola llamada
_XPATH_LOGIN_RESULTADO = (
    # Panel OK: elementos típicos del dashboard
    "//*[contains(translate(normalize-space(.),'ABCDEFGHIJKLMNOPQRSTUVWXYZÁÉÍÓÚÑ',"
    "             'abcdefghijklmnopqrstuvwxyzáéíóúñ'),'instructor')]"
    " | //*[contains(translate(normalize-space(.),'ABCDEFGHIJKLMNOPQRSTUVWXYZÁÉÍÓÚÑ',"
    "                'abcdefghijklmnopqrstuvwxyzáéíóúñ'),'seleccionar rol')]"
    " | //*[contains(translate(normalize-space(.),'ABCDEFGHIJKLMNOPQRSTUVWXYZÁÉÍÓÚÑ',"
    "                'abcdefghijklmnopqrstuvwxyzáéíóúñ'),'cerrar sesi')]"
    " | //*[contains(translate(normalize-space(.),'ABCDEFGHIJKLMNOPQRSTUVWXYZÁÉÍÓÚÑ',"
    "                'abcdefghijklmnopqrstuvwxyzáéíóúñ'),'bienvenido')]"
    # Error: credenciales incorrectas
    " | //*[contains(translate(normalize-space(.),'ABCDEFGHIJKLMNOPQRSTUVWXYZÁÉÍÓÚÑ',"
    "                'abcdefghijklmnopqrstuvwxyzáéíóúñ'),'credenciales')]"
    " | //*[contains(translate(normalize-space(.),'ABCDEFGHIJKLMNOPQRSTUVWXYZÁÉÍÓÚÑ',"
    "                'abcdefghijklmnopqrstuvwxyzáéíóúñ'),'contrase')]"
    " | //*[contains(translate(normalize-space(.),'ABCDEFGHIJKLMNOPQRSTUVWXYZÁÉÍÓÚÑ',"
    "                'abcdefghijklmnopqrstuvwxyzáéíóúñ'),'acceso denegado')]"
    " | //*[contains(translate(normalize-space(.),'ABCDEFGHIJKLMNOPQRSTUVWXYZÁÉÍÓÚÑ',"
    "                'abcdefghijklmnopqrstuvwxyzáéíóúñ'),'datos incorrectos')]"
)

_PALABRAS_ERROR_LOGIN = {
    "credenciales", "contrase", "acceso denegado", "datos incorrectos",
    "usuario incorrecto", "invalid", "autenticacion", "autenticación",
    "inicio de sesion incorrecto",
}
_PALABRAS_OK_LOGIN = {
    "instructor", "aprendiz", "ejecuci", "formacion", "coordinador",
    "bienvenido", "cerrar sesi", "salir", "perfil", "mis cursos",
    "seleccionar rol",
}


def _encontrar_campo_rapido(driver, xpath: str):
    """
    Busca un campo con un único XPath combinado.
    Sin WebDriverWait: usa find_elements directamente (no bloquea).
    """
    try:
        elems = driver.find_elements(By.XPATH, xpath)
        return elems[0] if elems else None
    except Exception:
        return None


def _rellenar_formulario_login(driver, usuario: str, contrasena: str) -> bool:
    """
    Rellena usuario/contraseña en el contexto actual con un único XPath por campo.
    No usa WebDriverWait — si los campos no están presentes, retorna False al instante.
    """
    campo_usr = _encontrar_campo_rapido(driver, _XPATH_USUARIO)
    if campo_usr is None:
        return False

    campo_pwd = _encontrar_campo_rapido(driver, _XPATH_PASSWORD)
    if campo_pwd is None:
        return False

    # Rellenar via JS para mayor velocidad (evita send_keys carácter a carácter)
    driver.execute_script(
        "arguments[0].value = arguments[1]; "
        "arguments[0].dispatchEvent(new Event('input', {bubbles:true})); "
        "arguments[0].dispatchEvent(new Event('change', {bubbles:true}));",
        campo_usr, usuario,
    )
    driver.execute_script(
        "arguments[0].value = arguments[1]; "
        "arguments[0].dispatchEvent(new Event('input', {bubbles:true})); "
        "arguments[0].dispatchEvent(new Event('change', {bubbles:true}));",
        campo_pwd, contrasena,
    )

    boton = _encontrar_campo_rapido(driver, _XPATH_BOTON)
    if boton:
        try:
            boton.click()
        except Exception:
            driver.execute_script("arguments[0].click();", boton)
    else:
        campo_pwd.send_keys(Keys.RETURN)

    return True




# ── Señales de error del portal Sofía Plus ────────────────────────
_PALABRAS_PORTAL_CAIDO = {
    "operación no válida", "operacion no valida",
    "500 servletexception", "servletexception",
    "outbound relaying failed",
    "no principal found",
    "sso agent",
    "verify your sso",
    "josso",
    "cachedconnectionvalve",
}


def _verificar_portal_disponible(driver) -> None:
    """
    Comprueba si el portal respondió con un error de servidor (500/SSO).
    Lanza RuntimeError("PORTAL_NO_DISPONIBLE: ...") si lo detecta.
    """
    texto = _texto_completo_pagina_y_frames(driver)
    if any(p in texto for p in _PALABRAS_PORTAL_CAIDO):
        raise RuntimeError(
            "PORTAL_NO_DISPONIBLE: El portal Sofía Plus no se encuentra disponible "
            "en este momento. Por favor intenta de nuevo más tarde."
        )

def iniciar_sesion(driver, usuario: str, contrasena: str) -> None:
    titulo("PASO 1: Inicio de sesión en Sofía Plus")
    info("Cargando portal ...")
    try:
        driver.get(URL_LOGIN)
    except TimeoutException:
        # Primer intento lento (típico: SSO/balanceador "frío"). Reintentamos
        # una sola vez -- si el portal está realmente caído, esto fallará
        # rápido también y seguimos sin bloquear más tiempo del necesario.
        info("La carga inicial tardó más de 25s; reintentando una vez ...")
        try:
            driver.get(URL_LOGIN)
        except TimeoutException:
            info("Segundo intento tampoco terminó de cargar por completo; "
                 "continuando de todas formas (puede que el formulario ya "
                 "esté disponible).")

    # Esperar solo hasta que aparezca cualquier input (señal mínima de carga)
    try:
        WebDriverWait(driver, ESPERA_MAX, poll_frequency=0.1).until(
            lambda d: d.find_elements(By.XPATH, "//input[@type='text' or @type='password']")
            or d.find_elements(By.TAG_NAME, "iframe")
        )
    except TimeoutException:
        pass

    # Detectar error 500/SSO del portal antes de intentar el login
    _verificar_portal_disponible(driver)

    # ── Estrategia 1: usar el caché del iframe que funcionó la última vez ────
    iframe_cacheado = _leer_archivo(_LOGIN_CACHE_FILE)  # guarda índice como str
    exito = False

    if iframe_cacheado.lstrip("-").isdigit():
        idx = int(iframe_cacheado)
        try:
            if idx == -1:
                # La última vez funcionó sin iframe (página principal)
                exito = _rellenar_formulario_login(driver, usuario, contrasena)
            else:
                iframes = driver.find_elements(By.TAG_NAME, "iframe")
                if idx < len(iframes):
                    driver.switch_to.frame(iframes[idx])
                    exito = _rellenar_formulario_login(driver, usuario, contrasena)
                    driver.switch_to.default_content()
        except Exception:
            driver.switch_to.default_content()
            exito = False

    # ── Estrategia 2: probar página principal primero (más común) ────────────
    if not exito:
        driver.switch_to.default_content()
        exito = _rellenar_formulario_login(driver, usuario, contrasena)
        if exito:
            _escribir_archivo(_LOGIN_CACHE_FILE, "-1")

    # ── Estrategia 3: barrer iframes ─────────────────────────────────────────
    if not exito:
        try:
            iframes = driver.find_elements(By.TAG_NAME, "iframe")
        except Exception:
            iframes = []
        for i, ifr in enumerate(iframes):
            try:
                driver.switch_to.frame(ifr)
                exito = _rellenar_formulario_login(driver, usuario, contrasena)
                if exito:
                    _escribir_archivo(_LOGIN_CACHE_FILE, str(i))
                    break
            except Exception:
                pass
            finally:
                try:
                    driver.switch_to.default_content()
                except Exception:
                    pass

    driver.switch_to.default_content()

    if not exito:
        raise RuntimeError(
            "FORMULARIO_NO_ENCONTRADO: No se detectó el formulario de login. "
            "Verifica que el portal Sofía Plus esté accesible."
        )

    # ── Verificar resultado con una sola llamada JS (sin switch_to por frame) ─
    class _CredencialesInvalidas(Exception):
        pass

    def _verificar_estado(d):
        texto = _texto_completo_pagina_y_frames(d)
        if any(p in texto for p in _PALABRAS_ERROR_LOGIN):
            raise _CredencialesInvalidas()
        return any(p in texto for p in _PALABRAS_OK_LOGIN)

    try:
        WebDriverWait(driver, 25, poll_frequency=0.25).until(_verificar_estado)
        ok("Sesión iniciada correctamente")
    except _CredencialesInvalidas:
        raise RuntimeError(
            "CREDENCIALES_INVALIDAS: El usuario o la contraseña son incorrectos en Sofía Plus."
        )
    except TimeoutException:
        ok("Sesión iniciada — cargando panel principal ...")


# ══════════════════════════════════════════════════════════════════
#  NAVEGACIÓN POR MENÚ (clic con fallback de iframes)
# ══════════════════════════════════════════════════════════════════

# Caché: descripcion → índice de iframe donde se encontró el elemento
_iframe_cache: dict = {}


def _xpath_texto(texto: str) -> str:
    t = texto.lower()
    return (
        f"//*[contains(translate(normalize-space(text()),"
        f"'ABCDEFGHIJKLMNOPQRSTUVWXYZÁÉÍÓÚÑ',"
        f"'abcdefghijklmnopqrstuvwxyzáéíóúñ'),'{t}')]"
        f" | //*[contains(translate(@title,"
        f"'ABCDEFGHIJKLMNOPQRSTUVWXYZÁÉÍÓÚÑ',"
        f"'abcdefghijklmnopqrstuvwxyzáéíóúñ'),'{t}')]"
    )


def _buscar_elemento_clickeable(driver, textos: List[str], timeout: float = 1.5):
    """Busca en el contexto actual un elemento clickeable que coincida con algún texto."""
    xpath = " | ".join(_xpath_texto(t) for t in textos)
    # Intento instantáneo primero — si ya está en DOM, no hace falta WebDriverWait
    try:
        elems = driver.find_elements(By.XPATH, xpath)
        if elems and elems[0].is_displayed():
            return elems[0]
    except Exception:
        pass
    try:
        return WebDriverWait(driver, timeout).until(
            EC.element_to_be_clickable((By.XPATH, xpath))
        )
    except Exception:
        return None


def _clic_en_menu(driver, textos: List[str], descripcion: str, timeout: float = 15) -> None:
    """
    Busca y hace clic en un elemento del menú buscando en la página y en todos sus iframes.
    Lanza RuntimeError si no lo encuentra.
    """
    info(f"Buscando: {descripcion} ...")

    def _intentar_en_contexto(t: float):
        elem = _buscar_elemento_clickeable(driver, textos, timeout=t)
        if elem:
            firma = _firma_dom(driver)
            _js_clic(driver, elem)
            _esperar_cambio_dom(driver, firma)
            return True
        return False

    # 1. Intentar desde el caché
    cached_idx = _iframe_cache.get(descripcion)
    if cached_idx is not None:
        try:
            driver.switch_to.default_content()
            iframes = driver.find_elements(By.TAG_NAME, "iframe")
            if cached_idx < len(iframes):
                driver.switch_to.frame(iframes[cached_idx])
                if _intentar_en_contexto(timeout):
                    ok(f"'{descripcion}' seleccionado (iframe cacheado #{cached_idx})")
                    driver.switch_to.default_content()
                    return
        except Exception:
            pass
        finally:
            try:
                driver.switch_to.default_content()
            except Exception:
                pass

    # 2. Página principal
    driver.switch_to.default_content()
    if _intentar_en_contexto(0.3):
        ok(f"'{descripcion}' seleccionado (página principal)")
        return

    # 3. Buscar en iframes y sub-iframes
    try:
        iframes = driver.find_elements(By.TAG_NAME, "iframe")
    except Exception:
        iframes = []

    for i, ifr in enumerate(iframes):
        try:
            driver.switch_to.frame(ifr)
            if _intentar_en_contexto(timeout):
                ok(f"'{descripcion}' seleccionado en iframe #{i}")
                _iframe_cache[descripcion] = i
                driver.switch_to.default_content()
                return
            # Sub-iframes
            try:
                sub_iframes = driver.find_elements(By.TAG_NAME, "iframe")
            except Exception:
                sub_iframes = []
            for sub in sub_iframes:
                try:
                    driver.switch_to.frame(sub)
                    if _intentar_en_contexto(3):
                        ok(f"'{descripcion}' seleccionado en sub-iframe")
                        _iframe_cache[descripcion] = i
                        driver.switch_to.default_content()
                        return
                except Exception:
                    pass
                finally:
                    try:
                        driver.switch_to.parent_frame()
                    except Exception:
                        pass
        except Exception:
            pass
        finally:
            try:
                driver.switch_to.default_content()
            except Exception:
                pass

    raise RuntimeError(
        f"ELEMENTO_NO_ENCONTRADO: No se pudo encontrar '{descripcion}' en la página. "
        "Verifica que la navegación en Sofía Plus haya cargado correctamente."
    )


# ══════════════════════════════════════════════════════════════════
#  PASOS DE NAVEGACIÓN
# ══════════════════════════════════════════════════════════════════

def seleccionar_rol_instructor(driver) -> None:
    titulo("PASO 2: Selección de rol Instructor")
    _verificar_portal_disponible(driver)
    _clic_en_menu(driver, ["instructor", "Instructor"], "Rol Instructor", timeout=8)


def navegar_reporte_juicios(driver) -> None:
    titulo("PASO 3: Navegación al reporte de juicios")
    _clic_en_menu(
        driver,
        ["ejecución de la formación", "ejecucion de la formacion", "ejecución formación"],
        "Ejecución de la Formación", timeout=8,
    )
    _clic_en_menu(
        driver,
        ["administrar ruta de aprendizaje", "administrar ruta"],
        "Administrar Ruta de Aprendizaje", timeout=8,
    )
    _clic_en_menu(driver, ["reportes", "reporte"], "Reportes", timeout=8)
    _clic_en_menu(
        driver,
        ["reporte de juicios de evaluación", "reporte de juicios", "juicios de evaluación"],
        "Reporte de Juicios de Evaluación", timeout=8,
    )
    ok("Navegación completada — estamos en el Reporte de Juicios de Evaluación")


# ══════════════════════════════════════════════════════════════════
#  BÚSQUEDA DE FICHA Y DESCARGA
# ══════════════════════════════════════════════════════════════════

_JS_BUSCAR_ICONO_FICHA = """
    var fid = arguments[0];
    var links = document.querySelectorAll('a[onclick]');
    for (var i = 0; i < links.length; i++) {
        if ((links[i].getAttribute('onclick') || '').indexOf(fid) !== -1) {
            return links[i].querySelector('img') || links[i];
        }
    }
    var cells = document.querySelectorAll('td, span');
    for (var j = 0; j < cells.length; j++) {
        if (cells[j].textContent.trim() === fid) {
            var row = cells[j].closest('tr');
            if (row) {
                return row.querySelector('img[src*="seleccionar"]') || row.querySelector('a');
            }
        }
    }
    return null;
"""


def _entrar_frame_popup(driver) -> bool:
    """
    Busca y entra al iframe que contiene el popup de fichas.
    Devuelve True si lo encontró.
    """
    driver.switch_to.default_content()
    try:
        iframes = driver.find_elements(By.TAG_NAME, "iframe")
    except Exception:
        return False

    for ifr in iframes:
        try:
            driver.switch_to.frame(ifr)
            try:
                driver.find_element(
                    By.XPATH,
                    "//form[@id='form2'] | //a[contains(@id,'dsListas')]",
                )
                return True
            except Exception:
                pass
            # Intentar sub-iframes
            for sub in driver.find_elements(By.TAG_NAME, "iframe"):
                try:
                    driver.switch_to.frame(sub)
                    try:
                        driver.find_element(
                            By.XPATH,
                            "//form[@id='form2'] | //a[contains(@id,'dsListas')]",
                        )
                        return True
                    except Exception:
                        pass
                    driver.switch_to.parent_frame()
                except Exception:
                    driver.switch_to.parent_frame()
        except Exception:
            pass
        driver.switch_to.default_content()

    return False


def _icono_ficha_en_pagina(driver, numero_ficha: str):
    """Devuelve el elemento de selección de la ficha si está en la página actual."""
    try:
        elem = driver.execute_script(_JS_BUSCAR_ICONO_FICHA, numero_ficha)
        if elem:
            return elem
    except Exception:
        pass
    xpath = (
        f"//a[contains(@onclick,'{numero_ficha}')]//img | "
        f"//a[contains(@onclick,'{numero_ficha}')] | "
        f"//tr[.//*[normalize-space(.)='{numero_ficha}']]//img[contains(@src,'seleccionar')] | "
        f"//tr[.//*[normalize-space(.)='{numero_ficha}']]//a[1]"
    )
    try:
        elems = driver.find_elements(By.XPATH, xpath)
        return elems[0] if elems else None
    except Exception:
        return None


def _boton_siguiente_pagina(driver):
    """Devuelve el botón 'siguiente página' si existe y está visible."""
    for btn_id in ["form2:dsListasnext", "dsListasnext", "nextPage", "btnNext"]:
        elems = driver.find_elements(By.ID, btn_id)
        if elems and elems[0].is_displayed():
            return elems[0]
    for xpath in [
        "//a[contains(@id,'next') or contains(@id,'Next') or contains(@id,'siguiente')]",
        "//img[contains(@src,'next') or contains(@src,'siguiente')]/..",
        "//a[contains(@onclick,'next') or contains(@title,'Siguiente')]",
    ]:
        elems = driver.find_elements(By.XPATH, xpath)
        if elems and elems[0].is_displayed():
            return elems[0]
    return None


def _contenido_tabla_actual(driver) -> str:
    """Extrae el HTML de la tabla para detectar si la página cambió."""
    try:
        return driver.execute_script(
            "var t=document.querySelector('table'); return t ? t.innerHTML : '';"
        )
    except Exception:
        return ""


def _buscar_ficha_paginando(driver, numero_ficha: str) -> bool:
    """
    Recorre todas las páginas del popup de fichas buscando la ficha indicada.
    Devuelve True si la encontró y la seleccionó.
    """
    if not _entrar_frame_popup(driver):
        # Último intento: buscar directamente sin entrar a un frame
        info("Frame del popup no encontrado, buscando en contexto actual ...")

    contenido_anterior: Optional[str] = None

    for pagina in range(1, MAX_PAGINAS + 1):
        if pagina > 1:
            _entrar_frame_popup(driver)

        icono = _icono_ficha_en_pagina(driver, numero_ficha)
        if icono:
            ok(f"Ficha {numero_ficha} encontrada en página {pagina}")
            _js_clic(driver, icono)
            ok(f"Ficha {numero_ficha} seleccionada")
            driver.switch_to.default_content()
            return True

        contenido_actual = _contenido_tabla_actual(driver)
        if contenido_anterior is not None and contenido_actual == contenido_anterior:
            info("El contenido no cambió — última página alcanzada.")
            break
        contenido_anterior = contenido_actual

        btn_next = _boton_siguiente_pagina(driver)
        if btn_next is None:
            info("Sin botón siguiente — última página.")
            break

        html_antes = contenido_actual
        _js_clic(driver, btn_next)
        t0 = time.time()
        while time.time() - t0 < 1.5:
            if _contenido_tabla_actual(driver) != html_antes:
                break
            time.sleep(0.04)

    driver.switch_to.default_content()
    return False


def buscar_ficha_y_aprendiz(driver, numero_ficha: str, mtime_previo_ref: list) -> None:
    """
    Abre el popup de fichas, selecciona la ficha y hace clic en Consultar.

    Args:
        mtime_previo_ref: lista de un elemento [float] donde se almacenará
                          el mtime del XLS justo antes del clic Consultar,
                          para detectar correctamente un nuevo archivo.
    """
    titulo("PASO 4: Selección de ficha")

    # Abrir popup
    info("Abriendo popup de fichas ...")
    try:
        iframes = driver.find_elements(By.TAG_NAME, "iframe")
        driver.switch_to.frame(iframes[0])
        btn_popup = WebDriverWait(driver, ESPERA_MAX).until(
            EC.element_to_be_clickable(
                (By.XPATH, "//img[contains(@src,'consultar_en_pop_up')]")
            )
        )
        _js_clic(driver, btn_popup)
        driver.switch_to.default_content()
        ok("Popup abierto")
    except Exception as ex:
        driver.switch_to.default_content()
        raise RuntimeError(
            f"POPUP_NO_ABIERTO: No se pudo abrir el popup de fichas. Detalle: {ex}"
        )

    # Esperar que el popup cargue
    try:
        WebDriverWait(driver, 5, poll_frequency=0.15).until(
            lambda d: d.execute_script(
                "var iframes=document.querySelectorAll('iframe');"
                "for(var i=0;i<iframes.length;i++){"
                "  try{var d2=iframes[i].contentDocument||iframes[i].contentWindow.document;"
                "  if(d2&&d2.querySelector('table,a[onclick]'))return true;}catch(e){}"
                "}return false;"
            )
        )
    except TimeoutException:
        pass

    info(f"Buscando ficha {numero_ficha} en el popup (con paginación) ...")
    seleccionada = _buscar_ficha_paginando(driver, numero_ficha)

    if not seleccionada:
        raise RuntimeError(
            f"FICHA_NO_ENCONTRADA: No se encontró la ficha {numero_ficha} "
            "en el listado de Sofía Plus. Verifica el número de ficha."
        )

    # La carpeta temporal es exclusiva de esta sesión, siempre estará vacía antes del clic.
    # Usamos mtime 0 — cualquier archivo que aparezca es el que queremos.
    mtime_previo_ref[0] = 0

    # Hacer clic en "Consultar"
    info("Haciendo clic en 'Consultar' ...")
    try:
        def _consultar_listo(d):
            try:
                iframes = d.find_elements(By.TAG_NAME, "iframe")
                if not iframes:
                    return False
                d.switch_to.frame(iframes[0])
                btn = d.find_element(By.ID, "frmForma1:btnConsultar")
                return btn if btn.is_enabled() else False
            except Exception:
                return False
            finally:
                try:
                    d.switch_to.default_content()
                except Exception:
                    pass

        WebDriverWait(driver, 8, poll_frequency=0.2).until(_consultar_listo)
        iframes = driver.find_elements(By.TAG_NAME, "iframe")
        driver.switch_to.frame(iframes[0])
        btn_consultar = driver.find_element(By.ID, "frmForma1:btnConsultar")
        _js_clic(driver, btn_consultar)
        driver.switch_to.default_content()
        ok("Reporte generado")
    except Exception as ex:
        driver.switch_to.default_content()
        raise RuntimeError(
            f"CONSULTAR_FALLIDO: No se pudo hacer clic en 'Consultar'. Detalle: {ex}"
        )

    driver.switch_to.default_content()

    # Espera reactiva: vigila la carpeta temporal del driver
    _tmp = getattr(driver, "_sofia_tmp_dir", cfg.carpeta_descarga)
    t0 = time.time()
    while time.time() - t0 < 10:
        if glob.glob(os.path.join(_tmp, "*.crdownload")) or glob.glob(os.path.join(_tmp, "*.xls*")):
            break
        time.sleep(0.05)


# ══════════════════════════════════════════════════════════════════
#  DESCARGA DEL EXCEL
# ══════════════════════════════════════════════════════════════════

def descargar_excel(
    numero_ficha: str,
    mtime_previo: float,
    t_inicio: float = 0.0,
    carpeta_tmp: str = "",
) -> Optional[str]:
    """
    Espera el XLS en `carpeta_tmp` (carpeta temporal exclusiva creada por configurar_driver),
    lo renombra y lo mueve a cfg.carpeta_descarga/Ficha_XXXXX/.
    Elimina la carpeta temporal al finalizar.
    """
    titulo("PASO 5: Localizando archivo descargado")

    # Marcar inicio si no viene del caller (para medir tiempo total)
    _t0 = t_inicio if t_inicio > 0 else time.time()

    # Si no se pasó carpeta_tmp, usar la carpeta configurada directamente
    directorio = carpeta_tmp if carpeta_tmp and os.path.isdir(carpeta_tmp) else cfg.carpeta_descarga
    info(f"Esperando archivo en: {directorio}")

    # ── Esperar que aparezca el archivo XLS completo ─────────────
    # Un archivo está completo cuando:
    #   1. No hay .crdownload en la carpeta (descarga en progreso)
    #   2. Existe un .xls* que no sea parcial
    #   3. Su tamaño no cambia en dos lecturas consecutivas (Chrome lo liberó)
    archivo_descargado: Optional[str] = None
    t_lim = time.time() + 90  # hasta 90 s para conexiones lentas

    _ultimo_candidato = ""
    _ultimo_size      = -1

    while time.time() < t_lim:
        # Esperar que desaparezca cualquier .crdownload
        if glob.glob(os.path.join(directorio, "*.crdownload")):
            time.sleep(0.1)
            continue

        candidatos = [
            f for f in glob.glob(os.path.join(directorio, "*.xls*"))
            if not f.endswith(".crdownload") and not f.endswith(".tmp")
        ]
        if not candidatos:
            time.sleep(0.1)
            continue

        candidato = max(candidatos, key=os.path.getmtime)
        try:
            size_actual = os.path.getsize(candidato)
        except OSError:
            time.sleep(0.1)
            continue

        # Si el tamaño estabilizó respecto a la lectura anterior → listo
        if candidato == _ultimo_candidato and size_actual == _ultimo_size and size_actual > 0:
            archivo_descargado = candidato
            break

        _ultimo_candidato = candidato
        _ultimo_size      = size_actual
        time.sleep(0.15)  # esperar un poco antes de re-leer el tamaño

    if not archivo_descargado:
        err(f"El archivo no apareció en {directorio} después de 90 s.")
        err("Verifica que el reporte exista para esta ficha en Sofía Plus.")
        _limpiar_tmp(directorio, carpeta_tmp)
        return None

    _t_descarga = time.time() - _t0
    ok(f"Archivo descargado: {os.path.basename(archivo_descargado)} ({_t_descarga:.1f} s)")

    # ── Renombrar y mover a cfg.carpeta_descarga/Ficha_XXXXX/ ────
    ext          = os.path.splitext(archivo_descargado)[1]
    destino_dir  = _carpeta_ficha(numero_ficha)
    nombre_final = f"Reporte de Juicios Evaluativos - {numero_ficha}{ext}"
    ruta_final   = os.path.join(destino_dir, nombre_final)

    # Reintentar el rename hasta 3 s por si Chrome aún tiene el handle abierto
    _movido = False
    _t_rename = time.time() + 3
    while time.time() < _t_rename:
        try:
            if os.path.exists(ruta_final):
                os.remove(ruta_final)
            os.rename(archivo_descargado, ruta_final)
            _movido = True
            break
        except OSError:
            time.sleep(0.2)  # Chrome puede tener el handle abierto brevemente

    if not _movido:
        err(f"No se pudo mover el archivo a {destino_dir}")
        _limpiar_tmp(directorio, carpeta_tmp)
        return None

    _t_total = time.time() - _t0
    ok(f"Guardado en: {os.path.relpath(ruta_final, cfg.carpeta_descarga)}")
    info(f"Tiempo total (descarga + mover): {_t_total:.1f} s")

    _limpiar_tmp(directorio, carpeta_tmp)
    return ruta_final


def _limpiar_tmp(directorio: str, carpeta_tmp: str) -> None:
    """Elimina completamente la carpeta temporal y todo su contenido."""
    if not carpeta_tmp or not os.path.isdir(carpeta_tmp):
        return
    if carpeta_tmp == cfg.carpeta_descarga:
        return  # nunca borrar la carpeta principal
    # Verificar que sea una subcarpeta de cfg.carpeta_descarga (seguridad extra)
    try:
        if not os.path.abspath(carpeta_tmp).startswith(os.path.abspath(cfg.carpeta_descarga)):
            return
    except Exception:
        return
    try:
        import shutil
        shutil.rmtree(carpeta_tmp, ignore_errors=True)
        info(f"Carpeta temporal eliminada: {os.path.basename(carpeta_tmp)}")
    except Exception:
        pass


# ══════════════════════════════════════════════════════════════════
#  ANÁLISIS DEL EXCEL
# ══════════════════════════════════════════════════════════════════

def _sin_tildes(texto: str) -> str:
    return unicodedata.normalize("NFD", texto).encode("ascii", "ignore").decode("utf-8")


def _es_pendiente(valor) -> bool:
    v = str(valor).strip().lower()
    return "por evaluar" in v or "no aprobado" in v or "no aprobad" in v


@dataclass
class _ColumnasMeta:
    nombre: str
    apellido: str
    estado: str
    competencia: str
    ra: str
    juicio: str
    doc: str = ""


def _parsear_excel(ruta_excel: str) -> Tuple[pd.DataFrame, _ColumnasMeta]:
    """
    Lee el Excel de Sofía Plus y devuelve el DataFrame y los nombres de columnas.
    Centraliza toda la lógica de lectura/normalización del archivo.
    """
    try:
        df = pd.read_excel(ruta_excel, header=None, engine="xlrd")
    except Exception:
        df = pd.read_excel(ruta_excel, header=None)

    df.columns = df.iloc[12].astype(str).str.strip().tolist()
    df = df.iloc[13:].copy()
    df.reset_index(drop=True, inplace=True)
    df.dropna(how="all", inplace=True)

    cols = df.columns.tolist()
    meta = _ColumnasMeta(
        nombre=cols[2], apellido=cols[3], estado=cols[4],
        competencia=cols[5], ra=cols[6], juicio=cols[7],
        doc=cols[1] if len(cols) > 1 else "",
    )
    return df, meta


def _filtrar_aprendices(
    df: pd.DataFrame,
    meta: _ColumnasMeta,
    nombre: str,
    apellido: str,
    solo_activos: bool,
) -> pd.DataFrame:
    """Aplica los filtros de nombre, apellido y estado activo."""
    mask = pd.Series([True] * len(df))

    for palabra in [p.upper() for p in nombre.split() if len(p) >= 2]:
        mask &= df[meta.nombre].astype(str).str.upper().str.contains(palabra, na=False)
    for palabra in [p.upper() for p in apellido.split() if len(p) >= 2]:
        mask &= df[meta.apellido].astype(str).str.upper().str.contains(palabra, na=False)

    if not nombre and not apellido and solo_activos:
        ESTADOS_ACTIVOS = ["en formacion", "condicionado"]
        mask_activos = df[meta.estado].astype(str).str.strip().apply(
            lambda v: any(ea in _sin_tildes(v.lower()) for ea in ESTADOS_ACTIVOS)
        )
        mask &= mask_activos
        info(f"Filtro activos aplicado — {mask.sum()} filas encontradas")

    return df[mask].copy()


# ══════════════════════════════════════════════════════════════════
#  ESTILOS PDF (ReportLab)
# ══════════════════════════════════════════════════════════════════

def _estilos_pdf():
    base = getSampleStyleSheet()

    titulo_style = ParagraphStyle(
        "TituloPrincipal",
        parent=base["Title"],
        fontSize=16,
        textColor=_SENA_AZUL,
        spaceAfter=6,
        fontName="Helvetica-Bold",
    )
    subtitulo_style = ParagraphStyle(
        "SubTitulo",
        parent=base["Heading2"],
        fontSize=12,
        textColor=_SENA_AZUL,
        spaceBefore=14,
        spaceAfter=4,
        fontName="Helvetica-Bold",
    )
    seccion_style = ParagraphStyle(
        "Seccion",
        parent=base["Heading3"],
        fontSize=10,
        textColor=colors.HexColor("#C05000"),
        spaceBefore=10,
        spaceAfter=3,
        fontName="Helvetica-Bold",
    )
    meta_style = ParagraphStyle(
        "Meta",
        parent=base["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#444444"),
        spaceAfter=2,
    )
    ra_style = ParagraphStyle(
        "RA",
        parent=base["Normal"],
        fontSize=9,
        leftIndent=12,
        spaceAfter=1,
    )
    estado_style = ParagraphStyle(
        "Estado",
        parent=base["Normal"],
        fontSize=8,
        leftIndent=24,
        spaceAfter=5,
        textColor=_NARANJA_PDF,
    )
    aprobado_style = ParagraphStyle(
        "Aprobado",
        parent=base["Normal"],
        fontSize=10,
        textColor=_SENA_GREEN,
        fontName="Helvetica-Bold",
        spaceAfter=6,
    )
    return {
        "titulo": titulo_style,
        "subtitulo": subtitulo_style,
        "seccion": seccion_style,
        "meta": meta_style,
        "ra": ra_style,
        "estado": estado_style,
        "aprobado": aprobado_style,
        "normal": base["Normal"],
    }


def _tabla_resumen_pdf(total_ap: int, aprobados_ap: int,
                       pend_por_eval: int, pend_no_aprob: int):
    """Devuelve un elemento Table de ReportLab con el resumen del aprendiz."""
    data = [
        ["Total RA",     str(total_ap)],
        ["Aprobados",    str(aprobados_ap)],
        ["Por Evaluar",  str(pend_por_eval)],
        ["No Aprobados", str(pend_no_aprob)],
    ]
    tabla = Table(data, colWidths=[8 * cm, 4 * cm])
    estilo = [
        ("BACKGROUND",  (0, 0), (-1, 0), _GRIS_CLARO),
        ("BACKGROUND",  (0, 1), (-1, 1), colors.white),
        ("BACKGROUND",  (0, 2), (-1, 2), colors.white),
        ("BACKGROUND",  (0, 3), (-1, 3), colors.white),
        ("FONTNAME",    (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME",    (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE",    (0, 0), (-1, -1), 9),
        ("GRID",        (0, 0), (-1, -1), 0.5, _GRIS_LINEA),
        ("VALIGN",      (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING",  (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
    ]
    if pend_no_aprob > 0:
        estilo.append(("TEXTCOLOR", (1, 3), (1, 3), _ROJO_PDF))
        estilo.append(("FONTNAME",  (1, 3), (1, 3), "Helvetica-Bold"))
    if pend_por_eval > 0:
        estilo.append(("TEXTCOLOR", (1, 2), (1, 2), _NARANJA_PDF))
        estilo.append(("FONTNAME",  (1, 2), (1, 2), "Helvetica-Bold"))
    if aprobados_ap == total_ap and total_ap > 0:
        estilo.append(("TEXTCOLOR", (1, 1), (1, 1), _SENA_GREEN))
        estilo.append(("FONTNAME",  (1, 1), (1, 1), "Helvetica-Bold"))
    tabla.setStyle(TableStyle(estilo))
    return tabla


def _secciones_pendientes_pdf(
    story: list, df_pend: pd.DataFrame, meta: _ColumnasMeta, estilos: dict
) -> None:
    """Agrega al story las secciones de resultados pendientes por competencia."""
    story.append(Spacer(1, 6))
    story.append(Paragraph("Resultados Pendientes", estilos["subtitulo"]))

    for comp, grupo in df_pend.groupby(meta.competencia, sort=False):
        comp_str = str(comp).strip()
        if comp_str.lower() in ("nan", ""):
            comp_str = "Sin competencia asignada"

        bloque = [Paragraph(comp_str, estilos["seccion"])]

        for i, (_, fila) in enumerate(grupo.iterrows(), 1):
            ra  = str(fila[meta.ra]).strip()
            jui = str(fila[meta.juicio]).strip()
            es_no_aprob = "no aprobado" in jui.lower()

            color_hex = "#C00000" if es_no_aprob else "#FF8000"
            bloque.append(Paragraph(f"{i}. {ra}", estilos["ra"]))
            bloque.append(Paragraph(
                f'<font color="{color_hex}"><b>Estado:</b> {jui}</font>',
                estilos["estado"],
            ))

        story.append(KeepTogether(bloque))


def analizar_juicios(
    ruta_excel: str,
    nombre: str,
    apellido: str,
    solo_activos: bool = False,
) -> None:
    """Genera un PDF consolidado con todos los aprendices filtrados."""
    _t_inf0 = time.time()
    titulo("PASO 6: Análisis de resultados de aprendizaje")
    info(f"Procesando: {os.path.basename(ruta_excel)}")

    nombre   = (nombre   or "").strip()
    apellido = (apellido or "").strip()

    if not PDF_DISPONIBLE:
        err("reportlab no instalado. Instala con: pip install reportlab")
        return

    df, meta = _parsear_excel(ruta_excel)
    df_filtrado = _filtrar_aprendices(df, meta, nombre, apellido, solo_activos)

    if df_filtrado.empty:
        criterio = (nombre + " " + apellido).strip() or "todos"
        err(f"No se encontraron aprendices con criterio: '{criterio}'")
        _mostrar_muestra(df, meta)
        return

    aprendices_unicos = df_filtrado[[meta.nombre, meta.apellido]].drop_duplicates()
    total = len(aprendices_unicos)
    criterio_desc = _describir_criterio(nombre, apellido, aprendices_unicos, meta)
    ok(f"{total} aprendice(s) encontrado(s): {criterio_desc}")

    sufijo = _sufijo_nombre_archivo(nombre, apellido)
    ruta_resumen = os.path.join(
        os.path.dirname(ruta_excel),
        f"RESUMEN_{sufijo}_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf",
    )

    estilos = _estilos_pdf()
    doc_pdf = SimpleDocTemplate(
        ruta_resumen,
        pagesize=letter,
        leftMargin=2 * cm, rightMargin=2 * cm,
        topMargin=2 * cm, bottomMargin=2 * cm,
        title="Informe de Juicios de Evaluacion - Sofia Plus",
    )
    story = []

    # Encabezado general
    story.append(Paragraph("Informe de Juicios de Evaluacion - Sofia Plus", estilos["titulo"]))
    story.append(HRFlowable(width="100%", thickness=1.5, color=_SENA_GREEN, spaceAfter=6))
    story.append(Paragraph(f'<b>Criterio de búsqueda:</b> {criterio_desc}', estilos["meta"]))
    story.append(Paragraph(f'<b>Generado:</b> {datetime.now().strftime("%Y-%m-%d %H:%M")}', estilos["meta"]))
    story.append(Paragraph(f'<b>Total aprendices:</b> {total}', estilos["meta"]))
    story.append(Spacer(1, 12))

    sep = "=" * 62

    for idx, (_, fila_ap) in enumerate(aprendices_unicos.iterrows(), 1):
        nom_ap = str(fila_ap[meta.nombre]).strip()
        ape_ap = str(fila_ap[meta.apellido]).strip()
        nombre_completo = f"{nom_ap} {ape_ap}"

        mask_ap = (
            (df_filtrado[meta.nombre].astype(str).str.strip() == nom_ap)
            & (df_filtrado[meta.apellido].astype(str).str.strip() == ape_ap)
        )
        df_ap    = df_filtrado[mask_ap]
        df_pend  = df_ap[df_ap[meta.juicio].apply(_es_pendiente)]
        df_aprob = df_ap[~df_ap[meta.juicio].apply(_es_pendiente)]

        total_ap      = len(df_ap)
        aprobados_ap  = len(df_aprob)
        pendientes_ap = len(df_pend)
        pend_no_aprob = len(
            df_pend[df_pend[meta.juicio].astype(str).str.lower().str.contains("no aprobado", na=False)]
        )
        pend_por_eval = pendientes_ap - pend_no_aprob

        # Consola
        print(f"\n{NEGRITA}{sep}{RESET}")
        print(f"{NEGRITA}  {idx}/{total} — {nombre_completo.upper()}{RESET}")
        print(f"{NEGRITA}{sep}{RESET}")
        print(f"  {'Total RA:'.ljust(34)}{NEGRITA}{total_ap}{RESET}")
        print(f"  {VERDE}{'Aprobados:'.ljust(34)}{RESET}{NEGRITA}{aprobados_ap}{RESET}")
        print(f"  {ROJO}{'Pendientes:'.ljust(34)}{RESET}{NEGRITA}{pendientes_ap}{RESET}")

        # PDF — bloque por aprendiz
        if idx > 1:
            story.append(HRFlowable(width="100%", thickness=0.5, color=_GRIS_LINEA, spaceBefore=12, spaceAfter=6))

        story.append(Paragraph(nombre_completo.upper(), estilos["subtitulo"]))
        story.append(_tabla_resumen_pdf(total_ap, aprobados_ap, pend_por_eval, pend_no_aprob))

        if pendientes_ap > 0:
            _secciones_pendientes_pdf(story, df_pend, meta, estilos)
        else:
            story.append(Paragraph("Todos los resultados aprobados.", estilos["aprobado"]))

    doc_pdf.build(story)
    _t_inf = time.time() - _t_inf0
    ok(f"Resumen guardado: {os.path.basename(ruta_resumen)}")
    print(f"  {AMARILLO}{NEGRITA}⏱  Generación de informe(s): {_t_inf:.1f} s{RESET}")
    return ruta_resumen


def analizar_juicios_independientes(
    ruta_excel: str,
    nombre: str,
    apellido: str,
    numero_ficha: str,
    solo_activos: bool = False,
) -> None:
    """Genera un PDF individual por aprendiz en una subcarpeta."""
    _t_inf0 = time.time()
    titulo("Generando reportes independientes por aprendiz")
    info(f"Procesando: {os.path.basename(ruta_excel)}")

    if not PDF_DISPONIBLE:
        err("reportlab no disponible. Instala con: pip install reportlab")
        return

    nombre   = (nombre   or "").strip()
    apellido = (apellido or "").strip()

    df, meta = _parsear_excel(ruta_excel)
    df_filtrado = _filtrar_aprendices(df, meta, nombre, apellido, solo_activos)

    if df_filtrado.empty:
        criterio = (nombre + " " + apellido).strip() or "todos"
        err(f"No se encontraron aprendices con criterio: {criterio}")
        return

    aprendices = df_filtrado[[meta.nombre, meta.apellido]].drop_duplicates()
    total = len(aprendices)
    ok(f"{total} aprendice(s) encontrado(s)")

    timestamp      = datetime.now().strftime("%Y%m%d_%H%M")
    carpeta_salida = os.path.join(_carpeta_ficha(numero_ficha), f"Individuales_{timestamp}")
    os.makedirs(carpeta_salida, exist_ok=True)
    ok(f"Carpeta de reportes: Ficha_{numero_ficha}/Individuales_{timestamp}")

    estilos = _estilos_pdf()

    for idx, (_, fila_ap) in enumerate(aprendices.iterrows(), 1):
        nom_ap  = str(fila_ap[meta.nombre]).strip()
        ape_ap  = str(fila_ap[meta.apellido]).strip()
        nombre_completo = f"{nom_ap} {ape_ap}"

        mask_ap = (
            (df_filtrado[meta.nombre].astype(str).str.strip() == nom_ap)
            & (df_filtrado[meta.apellido].astype(str).str.strip() == ape_ap)
        )
        df_ap    = df_filtrado[mask_ap]
        df_pend  = df_ap[df_ap[meta.juicio].apply(_es_pendiente)]
        df_aprob = df_ap[~df_ap[meta.juicio].apply(_es_pendiente)]

        total_ap     = len(df_ap)
        aprobados_ap = len(df_aprob)
        pend_ap      = len(df_pend)
        pend_no_aprob = len(
            df_pend[df_pend[meta.juicio].astype(str).str.lower().str.contains("no aprobado", na=False)]
        )
        pend_por_eval = pend_ap - pend_no_aprob

        info(f"[{idx}/{total}] {nombre_completo}")

        nombre_arch = f"{ape_ap}_{nom_ap}".replace(" ", "_") + ".pdf"
        ruta_pdf = os.path.join(carpeta_salida, nombre_arch)

        doc_pdf = SimpleDocTemplate(
            ruta_pdf,
            pagesize=letter,
            leftMargin=2 * cm, rightMargin=2 * cm,
            topMargin=2 * cm, bottomMargin=2 * cm,
            title=f"Informe - {nombre_completo}",
        )
        story = []

        story.append(Paragraph("Informe de Juicios de Evaluacion - Sofia Plus", estilos["titulo"]))
        story.append(HRFlowable(width="100%", thickness=1.5, color=_SENA_GREEN, spaceAfter=6))

        story.append(Paragraph("Datos del Aprendiz", estilos["subtitulo"]))
        story.append(Paragraph(f'<b>Aprendiz:</b> {nombre_completo.upper()}', estilos["meta"]))
        story.append(Paragraph(f'<b>Ficha:</b> {numero_ficha}', estilos["meta"]))
        story.append(Paragraph(f'<b>Generado:</b> {datetime.now().strftime("%Y-%m-%d %H:%M")}', estilos["meta"]))
        story.append(Spacer(1, 8))

        story.append(Paragraph("Resumen", estilos["subtitulo"]))
        story.append(_tabla_resumen_pdf(total_ap, aprobados_ap, pend_por_eval, pend_no_aprob))

        if pend_ap > 0:
            story.append(Paragraph("Resultados Pendientes por Competencia", estilos["subtitulo"]))
            _secciones_pendientes_pdf(story, df_pend, meta, estilos)
        else:
            story.append(Paragraph("Todos los resultados aprobados.", estilos["aprobado"]))

        doc_pdf.build(story)
        ok(f"Guardado: {nombre_arch}  (Pend: {pend_ap}/{total_ap})")

    _t_inf = time.time() - _t_inf0
    ok(f"Proceso completado — {total} archivo(s) en: {carpeta_salida}")
    print(f"  {AMARILLO}{NEGRITA}⏱  Generación de informe(s): {_t_inf:.1f} s{RESET}")
    return carpeta_salida


# ══════════════════════════════════════════════════════════════════
#  INFORMES DE GESTIÓN POR ALCANCE (Grupo / Aprendiz / Rezagados /
#  Adelantados / No Aprobados)
# ══════════════════════════════════════════════════════════════════

def _esc_pdf(valor) -> str:
    """Escapa texto para uso seguro dentro de Paragraph() de ReportLab."""
    s = "" if valor is None else str(valor).strip()
    if s.lower() == "nan":
        s = ""
    return _xml_escape(s)


def _safe_filename(texto: str) -> str:
    """Normaliza un nombre para usarlo como archivo PDF seguro en disco."""
    base = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode("ascii")
    limpio = _re.sub(r"[^A-Za-z0-9_-]+", "_", base).strip("_")
    return limpio[:70] or "aprendiz"


def _encabezado_pdf_gestion(
    story: list,
    titulo_doc: str,
    ficha_meta: dict,
    criterio_desc: str,
    estilos: dict,
) -> None:
    """Inserta cabecera institucional uniforme para los informes de gestión."""
    ficha = _esc_pdf(ficha_meta.get("ficha", ""))
    denom = _esc_pdf(ficha_meta.get("denominacion", "Programa SENA"))
    f_desc = ficha_meta.get("fecha_descarga", "—")
    h_desc = ficha_meta.get("hora_descarga", "—")
    corte = f"{f_desc} · {h_desc}" if f_desc and f_desc != "—" else _esc_pdf(ficha_meta.get("fecha_reporte", "—"))

    story.append(Paragraph(_esc_pdf(titulo_doc), estilos["titulo"]))
    story.append(HRFlowable(width="100%", thickness=1.5, color=_SENA_GREEN, spaceAfter=6))
    story.append(Paragraph(
        "<b>Servicio Nacional de Aprendizaje — SENA</b> · Regional Quindío · Centro de Comercio y Turismo",
        estilos["meta"],
    ))
    story.append(Paragraph(f"<b>Ficha:</b> {ficha} — {denom}", estilos["meta"]))
    story.append(Paragraph(f"<b>Alcance:</b> {_esc_pdf(criterio_desc)}", estilos["meta"]))
    story.append(Paragraph(
        f"<b>Corte del reporte Sofía Plus:</b> {_esc_pdf(corte)}  |  "
        f"<b>Generado:</b> {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        estilos["meta"],
    ))
    story.append(Spacer(1, 8))


def _tabla_items_gestion(filas: list, encabezados: list, col_widths: list, color_header) -> Table:
    """Construye una tabla ReportLab con estilo institucional y ajuste de texto."""
    celda_hdr = ParagraphStyle(
        "CeldaHdr",
        fontName="Helvetica-Bold",
        fontSize=8.5,
        textColor=colors.white,
        leading=11,
    )
    celda_txt = ParagraphStyle(
        "CeldaTxt",
        fontName="Helvetica",
        fontSize=8,
        textColor=colors.HexColor("#222222"),
        leading=10.5,
    )

    data = [[Paragraph(_esc_pdf(h), celda_hdr) for h in encabezados]]
    for fila in filas:
        data.append([Paragraph(_esc_pdf(c), celda_txt) for c in fila])

    tabla = Table(data, colWidths=col_widths, repeatRows=1)
    tabla.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, 0), color_header),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7F9F8")]),
        ("GRID",          (0, 0), (-1, -1), 0.4, _GRIS_LINEA),
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING",    (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING",   (0, 0), (-1, -1), 6),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 6),
    ]))
    return tabla


def _construir_pdf_aprendiz_completo(
    ruta_pdf: str,
    ap_info: dict,
    df_ap: pd.DataFrame,
    meta: _ColumnasMeta,
    ficha_meta: dict,
    umbral_pct: int,
    estilos: dict,
) -> None:
    """Genera el informe PDF individual completo de un aprendiz (incluye comparación 70%)."""
    doc_pdf = SimpleDocTemplate(
        ruta_pdf,
        pagesize=letter,
        leftMargin=1.8 * cm, rightMargin=1.8 * cm,
        topMargin=1.8 * cm, bottomMargin=1.8 * cm,
        title=f"Informe Individual - {ap_info['nombre']}",
    )
    story = []
    _encabezado_pdf_gestion(
        story,
        "Informe Individual de Juicios de Evaluación — Sofía Plus",
        ficha_meta,
        f"Aprendiz: {ap_info['nombre']} (Doc. {ap_info['doc']})",
        estilos,
    )

    story.append(Paragraph("Datos del Aprendiz", estilos["subtitulo"]))
    story.append(Paragraph(f"<b>Nombre completo:</b> {_esc_pdf(ap_info['nombre'].upper())}", estilos["meta"]))
    story.append(Paragraph(f"<b>Documento:</b> {_esc_pdf(ap_info['doc'])}", estilos["meta"]))
    story.append(Paragraph(f"<b>Estado de matrícula:</b> {_esc_pdf(ap_info['estado'])}", estilos["meta"]))
    story.append(Spacer(1, 6))

    story.append(Paragraph("Resumen de Juicios", estilos["subtitulo"]))
    por_eval_ap = ap_info.get("por_evaluar")
    if por_eval_ap is None:
        por_eval_ap = max(0, int(ap_info["total_ra"]) - int(ap_info["aprobados"]) - int(ap_info["no_aprobados"]))
    story.append(_tabla_resumen_pdf(
        ap_info["total_ra"],
        ap_info["aprobados"],
        por_eval_ap,
        ap_info["no_aprobados"],
    ))
    story.append(Spacer(1, 8))

    # Sección de comparación frente al grupo (70%) si el aprendiz está activo
    if ap_info["estado"] in ("EN FORMACION", "CONDICIONADO"):
        falt = ap_info.get("faltantes_grupo") or []
        adel = ap_info.get("adelantados_grupo") or []
        story.append(Paragraph(
            f"Comparación frente al ritmo del grupo (criterio {umbral_pct} %)",
            estilos["subtitulo"],
        ))
        if falt:
            story.append(Paragraph(
                f"Resultados pendientes por nivelar ({len(falt)}): ya evaluados en al menos el {umbral_pct} % del grupo activo.",
                estilos["meta"],
            ))
            story.append(Spacer(1, 4))
            filas_f = [
                [r["competencia"], r["ra"], f"{r.get('porcentaje_grupo', 0)} %", r.get("instructor_grupo", "—")]
                for r in falt
            ]
            story.append(_tabla_items_gestion(
                filas_f,
                ["Competencia", "Resultado de Aprendizaje", "Grupo", "Instructor ref."],
                [4.6 * cm, 7.6 * cm, 1.8 * cm, 4.0 * cm],
                _NARANJA_PDF,
            ))
            story.append(Spacer(1, 8))
        if adel:
            story.append(Paragraph(
                f"Resultados adelantados ({len(adel)}): evaluados por encima de la línea base del {umbral_pct} % del grupo.",
                estilos["meta"],
            ))
            story.append(Spacer(1, 4))
            filas_a = [
                [r["competencia"], r["ra"], r.get("juicio", "—"), r.get("fecha", "—"), r.get("instructor", "—")]
                for r in adel
            ]
            story.append(_tabla_items_gestion(
                filas_a,
                ["Competencia", "Resultado de Aprendizaje", "Juicio", "Fecha", "Instructor"],
                [4.2 * cm, 6.8 * cm, 2.0 * cm, 2.0 * cm, 3.0 * cm],
                _SENA_AZUL,
            ))
            story.append(Spacer(1, 8))
        if not falt and not adel:
            story.append(Paragraph(
                f"El aprendiz se encuentra al día con la línea base del grupo activo ({umbral_pct} %).",
                estilos["aprobado"],
            ))

    # Resultados pendientes completos del aprendiz
    df_pend = df_ap[df_ap[meta.juicio].apply(_es_pendiente)]
    if not df_pend.empty:
        _secciones_pendientes_pdf(story, df_pend, meta, estilos)
    else:
        story.append(Spacer(1, 6))
        story.append(Paragraph("Todos los resultados de aprendizaje se encuentran aprobados.", estilos["aprobado"]))

    doc_pdf.build(story)


def generar_informe_gestion(
    numero_ficha: str,
    alcance: str = "grupo",
    tipo: str = "consolidado",
    solo_activos: bool = True,
    doc_aprendiz: str = "",
) -> Optional[str]:
    """Genera informes PDF (consolidado o carpeta ZIP) según el alcance de gestión:
      - 'grupo'        : Todos los aprendices de la ficha (respeta solo_activos).
      - 'aprendiz'     : Un aprendiz específico (por número de documento).
      - 'rezagados'    : Solo aprendices activos por debajo de la línea base (70%).
      - 'adelantados'  : Solo aprendices activos con resultados sobre la línea base (70%).
      - 'no_aprobados' : Solo resultados con juicio NO APROBADO (respeta solo_activos).
    """
    _t0 = time.time()
    alcance = (alcance or "grupo").strip().lower()
    tipo = (tipo or "consolidado").strip().lower()
    doc_aprendiz = (doc_aprendiz or "").strip()

    if not PDF_DISPONIBLE:
        err("reportlab no disponible. Instala con: pip install reportlab")
        return None

    ruta_excel = buscar_excel_ficha(numero_ficha)
    if not ruta_excel:
        err(f"No hay reporte descargado para la ficha {numero_ficha}.")
        return None

    # ── 1. Grupo completo: reutiliza generadores consolidados / independientes ──
    if alcance == "grupo":
        if tipo == "independiente":
            return analizar_juicios_independientes(
                ruta_excel, "", "", numero_ficha, solo_activos=solo_activos
            )
        return analizar_juicios(ruta_excel, "", "", solo_activos=solo_activos)

    datos = generar_datos_dashboard(numero_ficha)
    if "error" in datos:
        err(datos["error"])
        return None

    ficha_meta = datos.get("ficha_meta") or {"ficha": numero_ficha}
    grupo_res  = datos.get("grupo_resumen") or {"umbral_pct": int(round(UMBRAL_LINEA_BASE_GRUPO * 100))}
    umbral_pct = grupo_res.get("umbral_pct", 70)
    aprendices = datos.get("aprendices") or []
    estilos    = _estilos_pdf()
    timestamp  = datetime.now().strftime("%Y%m%d_%H%M")
    carpeta_f  = _carpeta_ficha(numero_ficha)
    os.makedirs(carpeta_f, exist_ok=True)

    # ── 2. Un aprendiz específico ─────────────────────────────────────────────
    if alcance == "aprendiz":
        titulo("Generando informe individual por aprendiz")
        if not doc_aprendiz:
            err("Debe seleccionar un aprendiz para generar el informe individual.")
            return None

        ap_info = next((a for a in aprendices if str(a.get("doc", "")).strip() == doc_aprendiz), None)
        if not ap_info:
            err(f"No se encontró el aprendiz con documento {doc_aprendiz} en la ficha {numero_ficha}.")
            return None

        df, meta = _parsear_excel(ruta_excel)
        if meta.doc:
            df_ap = df[df[meta.doc].astype(str).str.strip().str.replace(r"\.0$", "", regex=True) == doc_aprendiz]
        else:
            df_ap = df[(df[meta.nombre].astype(str).str.strip() + " " + df[meta.apellido].astype(str).str.strip()).str.upper() == ap_info["nombre"].upper()]

        nombre_arch = f"Informe_Aprendiz_{numero_ficha}_{_safe_filename(ap_info['nombre'])}_{timestamp}.pdf"
        ruta_pdf = os.path.join(carpeta_f, nombre_arch)
        _construir_pdf_aprendiz_completo(ruta_pdf, ap_info, df_ap, meta, ficha_meta, umbral_pct, estilos)
        ok(f"Informe individual generado en {time.time() - _t0:.1f} s: {nombre_arch}")
        return ruta_pdf

    # ── 3. Solo rezagados (por nivelar frente al 70 %) ────────────────────────
    if alcance == "rezagados":
        titulo("Generando informe de aprendices rezagados (por nivelar)")
        lista = [
            a for a in aprendices
            if a.get("estado") in ("EN FORMACION", "CONDICIONADO") and len(a.get("faltantes_grupo") or []) > 0
        ]
        if not lista:
            err(f"No hay aprendices activos con resultados faltantes frente al {umbral_pct} % del grupo.")
            return None

        ok(f"{len(lista)} aprendiz(ces) por nivelar encontrado(s)")

        if tipo == "independiente":
            carpeta_out = os.path.join(carpeta_f, f"Rezagados_{numero_ficha}_{timestamp}")
            os.makedirs(carpeta_out, exist_ok=True)
            for idx, ap in enumerate(lista, 1):
                info(f"[{idx}/{len(lista)}] {ap['nombre']} ({len(ap['faltantes_grupo'])} faltantes)")
                ruta_p = os.path.join(carpeta_out, f"Rezagado_{_safe_filename(ap['nombre'])}_{ap['doc']}.pdf")
                doc_pdf = SimpleDocTemplate(
                    ruta_p, pagesize=letter,
                    leftMargin=1.8 * cm, rightMargin=1.8 * cm,
                    topMargin=1.8 * cm, bottomMargin=1.8 * cm,
                    title=f"Nivelación - {ap['nombre']}",
                )
                story = []
                _encabezado_pdf_gestion(
                    story,
                    "Informe de Nivelación Académica — Resultados Faltantes",
                    ficha_meta,
                    f"Aprendiz por nivelar frente al {umbral_pct} % del grupo activo",
                    estilos,
                )
                story.append(Paragraph(f"{_esc_pdf(ap['nombre'].upper())}", estilos["subtitulo"]))
                story.append(Paragraph(
                    f"<b>Documento:</b> {_esc_pdf(ap['doc'])}  |  <b>Estado:</b> {_esc_pdf(ap['estado'])}  |  "
                    f"<b>Avance:</b> {ap['aprobados']}/{ap['total_ra']} aprobados  |  "
                    f"<b>Faltantes vs. grupo:</b> {len(ap['faltantes_grupo'])}",
                    estilos["meta"],
                ))
                story.append(Spacer(1, 6))
                filas = [
                    [r["competencia"], r["ra"], f"{r.get('porcentaje_grupo', 0)} %", r.get("instructor_grupo", "—")]
                    for r in ap["faltantes_grupo"]
                ]
                story.append(_tabla_items_gestion(
                    filas,
                    ["Competencia", "Resultado de Aprendizaje faltante", "Grupo", "Instructor ref."],
                    [4.6 * cm, 7.6 * cm, 1.8 * cm, 4.0 * cm],
                    _NARANJA_PDF,
                ))
                doc_pdf.build(story)
            ok(f"Carpeta de rezagados generada ({len(lista)} PDFs) en {time.time() - _t0:.1f} s")
            return carpeta_out

        # Consolidado de rezagados
        nombre_arch = f"Informe_Rezagados_{numero_ficha}_{timestamp}.pdf"
        ruta_pdf = os.path.join(carpeta_f, nombre_arch)
        doc_pdf = SimpleDocTemplate(
            ruta_pdf, pagesize=letter,
            leftMargin=1.8 * cm, rightMargin=1.8 * cm,
            topMargin=1.8 * cm, bottomMargin=1.8 * cm,
            title=f"Rezagados Ficha {numero_ficha}",
        )
        story = []
        _encabezado_pdf_gestion(
            story,
            "Informe de Aprendices Rezagados (Por Nivelar)",
            ficha_meta,
            f"Solo aprendices activos con resultados pendientes que al menos el {umbral_pct} % del grupo ya cursó ({len(lista)} aprendiz(ces))",
            estilos,
        )
        for idx, ap in enumerate(lista):
            if idx > 0:
                story.append(Spacer(1, 10))
                story.append(HRFlowable(width="100%", thickness=0.6, color=_GRIS_LINEA, spaceAfter=6))
            story.append(Paragraph(f"{idx + 1}. {_esc_pdf(ap['nombre'].upper())}", estilos["subtitulo"]))
            story.append(Paragraph(
                f"<b>Documento:</b> {_esc_pdf(ap['doc'])}  |  <b>Estado:</b> {_esc_pdf(ap['estado'])}  |  "
                f"<b>Avance:</b> {ap['aprobados']}/{ap['total_ra']} aprobados  |  "
                f"<b>Faltantes vs. grupo:</b> {len(ap['faltantes_grupo'])}",
                estilos["meta"],
            ))
            story.append(Spacer(1, 4))
            filas = [
                [r["competencia"], r["ra"], f"{r.get('porcentaje_grupo', 0)} %", r.get("instructor_grupo", "—")]
                for r in ap["faltantes_grupo"]
            ]
            story.append(_tabla_items_gestion(
                filas,
                ["Competencia", "Resultado de Aprendizaje faltante", "Grupo", "Instructor ref."],
                [4.6 * cm, 7.6 * cm, 1.8 * cm, 4.0 * cm],
                _NARANJA_PDF,
            ))
        doc_pdf.build(story)
        ok(f"Informe de rezagados generado en {time.time() - _t0:.1f} s: {nombre_arch}")
        return ruta_pdf

    # ── 4. Solo adelantados (sobre la línea base del 70 %) ────────────────────
    if alcance == "adelantados":
        titulo("Generando informe de aprendices adelantados")
        lista = [
            a for a in aprendices
            if a.get("estado") in ("EN FORMACION", "CONDICIONADO") and len(a.get("adelantados_grupo") or []) > 0
        ]
        if not lista:
            err(f"No hay aprendices activos con resultados adelantados frente al {umbral_pct} % del grupo.")
            return None

        ok(f"{len(lista)} aprendiz(ces) adelantado(s) encontrado(s)")

        if tipo == "independiente":
            carpeta_out = os.path.join(carpeta_f, f"Adelantados_{numero_ficha}_{timestamp}")
            os.makedirs(carpeta_out, exist_ok=True)
            for idx, ap in enumerate(lista, 1):
                info(f"[{idx}/{len(lista)}] {ap['nombre']} ({len(ap['adelantados_grupo'])} adelantados)")
                ruta_p = os.path.join(carpeta_out, f"Adelantado_{_safe_filename(ap['nombre'])}_{ap['doc']}.pdf")
                doc_pdf = SimpleDocTemplate(
                    ruta_p, pagesize=letter,
                    leftMargin=1.8 * cm, rightMargin=1.8 * cm,
                    topMargin=1.8 * cm, bottomMargin=1.8 * cm,
                    title=f"Adelantados - {ap['nombre']}",
                )
                story = []
                _encabezado_pdf_gestion(
                    story,
                    "Informe de Resultados Adelantados / Homologados",
                    ficha_meta,
                    f"Resultados evaluados por encima de la línea base del {umbral_pct} % del grupo activo",
                    estilos,
                )
                story.append(Paragraph(f"{_esc_pdf(ap['nombre'].upper())}", estilos["subtitulo"]))
                story.append(Paragraph(
                    f"<b>Documento:</b> {_esc_pdf(ap['doc'])}  |  <b>Estado:</b> {_esc_pdf(ap['estado'])}  |  "
                    f"<b>Avance:</b> {ap['aprobados']}/{ap['total_ra']} aprobados  |  "
                    f"<b>Adelantados:</b> {len(ap['adelantados_grupo'])}",
                    estilos["meta"],
                ))
                story.append(Spacer(1, 6))
                filas = [
                    [r["competencia"], r["ra"], r.get("juicio", "—"), r.get("fecha", "—"), r.get("instructor", "—")]
                    for r in ap["adelantados_grupo"]
                ]
                story.append(_tabla_items_gestion(
                    filas,
                    ["Competencia", "Resultado de Aprendizaje adelantado", "Juicio", "Fecha", "Instructor"],
                    [4.2 * cm, 6.8 * cm, 2.0 * cm, 2.0 * cm, 3.0 * cm],
                    _SENA_AZUL,
                ))
                doc_pdf.build(story)
            ok(f"Carpeta de adelantados generada ({len(lista)} PDFs) en {time.time() - _t0:.1f} s")
            return carpeta_out

        # Consolidado de adelantados
        nombre_arch = f"Informe_Adelantados_{numero_ficha}_{timestamp}.pdf"
        ruta_pdf = os.path.join(carpeta_f, nombre_arch)
        doc_pdf = SimpleDocTemplate(
            ruta_pdf, pagesize=letter,
            leftMargin=1.8 * cm, rightMargin=1.8 * cm,
            topMargin=1.8 * cm, bottomMargin=1.8 * cm,
            title=f"Adelantados Ficha {numero_ficha}",
        )
        story = []
        _encabezado_pdf_gestion(
            story,
            "Informe de Aprendices Adelantados",
            ficha_meta,
            f"Solo aprendices activos con resultados evaluados por encima del {umbral_pct} % del grupo ({len(lista)} aprendiz(ces))",
            estilos,
        )
        for idx, ap in enumerate(lista):
            if idx > 0:
                story.append(Spacer(1, 10))
                story.append(HRFlowable(width="100%", thickness=0.6, color=_GRIS_LINEA, spaceAfter=6))
            story.append(Paragraph(f"{idx + 1}. {_esc_pdf(ap['nombre'].upper())}", estilos["subtitulo"]))
            story.append(Paragraph(
                f"<b>Documento:</b> {_esc_pdf(ap['doc'])}  |  <b>Estado:</b> {_esc_pdf(ap['estado'])}  |  "
                f"<b>Avance:</b> {ap['aprobados']}/{ap['total_ra']} aprobados  |  "
                f"<b>Adelantados:</b> {len(ap['adelantados_grupo'])}",
                estilos["meta"],
            ))
            story.append(Spacer(1, 4))
            filas = [
                [r["competencia"], r["ra"], r.get("juicio", "—"), r.get("fecha", "—"), r.get("instructor", "—")]
                for r in ap["adelantados_grupo"]
            ]
            story.append(_tabla_items_gestion(
                filas,
                ["Competencia", "Resultado de Aprendizaje adelantado", "Juicio", "Fecha", "Instructor"],
                [4.2 * cm, 6.8 * cm, 2.0 * cm, 2.0 * cm, 3.0 * cm],
                _SENA_AZUL,
            ))
        doc_pdf.build(story)
        ok(f"Informe de adelantados generado en {time.time() - _t0:.1f} s: {nombre_arch}")
        return ruta_pdf

    # ── 5. Solo resultados No Aprobados ───────────────────────────────────────
    if alcance == "no_aprobados":
        titulo("Generando informe de resultados No Aprobados")
        items = list(datos.get("no_aprobados_global") or [])
        if solo_activos:
            items = [x for x in items if x.get("estado") in ("EN FORMACION", "CONDICIONADO")]

        if not items:
            err("No se registran resultados No Aprobados con los filtros seleccionados.")
            return None

        ok(f"{len(items)} resultado(s) No Aprobado(s) encontrado(s)")

        # Agrupar por aprendiz (doc, nombre, estado)
        por_ap = {}
        for it in items:
            clave = (it.get("doc", "—"), it.get("nombre", ""), it.get("estado", ""))
            por_ap.setdefault(clave, []).append(it)

        if tipo == "independiente":
            carpeta_out = os.path.join(carpeta_f, f"No_Aprobados_{numero_ficha}_{timestamp}")
            os.makedirs(carpeta_out, exist_ok=True)
            for idx, ((doc_a, nom_a, est_a), regs) in enumerate(por_ap.items(), 1):
                info(f"[{idx}/{len(por_ap)}] {nom_a} ({len(regs)} No aprobados)")
                ruta_p = os.path.join(carpeta_out, f"NoAprobado_{_safe_filename(nom_a)}_{doc_a}.pdf")
                doc_pdf = SimpleDocTemplate(
                    ruta_p, pagesize=letter,
                    leftMargin=1.8 * cm, rightMargin=1.8 * cm,
                    topMargin=1.8 * cm, bottomMargin=1.8 * cm,
                    title=f"No Aprobados - {nom_a}",
                )
                story = []
                _encabezado_pdf_gestion(
                    story,
                    "Informe de Resultados No Aprobados — Plan de Mejoramiento",
                    ficha_meta,
                    f"Aprendiz: {nom_a} (Doc. {doc_a})",
                    estilos,
                )
                story.append(Paragraph(f"{_esc_pdf(nom_a.upper())}", estilos["subtitulo"]))
                story.append(Paragraph(
                    f"<b>Documento:</b> {_esc_pdf(doc_a)}  |  <b>Estado:</b> {_esc_pdf(est_a)}  |  "
                    f"<b>Total No Aprobados:</b> {len(regs)}",
                    estilos["meta"],
                ))
                story.append(Spacer(1, 6))
                filas = [
                    [r["competencia"], r["ra"], r.get("fecha", "—"), r.get("instructor", "—")]
                    for r in regs
                ]
                story.append(_tabla_items_gestion(
                    filas,
                    ["Competencia", "Resultado de Aprendizaje No Aprobado", "Fecha", "Instructor"],
                    [4.6 * cm, 7.6 * cm, 2.2 * cm, 3.6 * cm],
                    _ROJO_PDF,
                ))
                doc_pdf.build(story)
            ok(f"Carpeta de No Aprobados generada ({len(por_ap)} PDFs) en {time.time() - _t0:.1f} s")
            return carpeta_out

        # Consolidado de No Aprobados
        nombre_arch = f"Informe_No_Aprobados_{numero_ficha}_{timestamp}.pdf"
        ruta_pdf = os.path.join(carpeta_f, nombre_arch)
        doc_pdf = SimpleDocTemplate(
            ruta_pdf, pagesize=letter,
            leftMargin=1.8 * cm, rightMargin=1.8 * cm,
            topMargin=1.8 * cm, bottomMargin=1.8 * cm,
            title=f"No Aprobados Ficha {numero_ficha}",
        )
        story = []
        filtro_txt = "Solo aprendices activos" if solo_activos else "Todos los estados de matrícula"
        _encabezado_pdf_gestion(
            story,
            "Informe de Resultados No Aprobados",
            ficha_meta,
            f"Comité de evaluación / Plan de mejoramiento · {filtro_txt} ({len(items)} resultado(s) en {len(por_ap)} aprendiz(ces))",
            estilos,
        )
        for idx, ((doc_a, nom_a, est_a), regs) in enumerate(por_ap.items()):
            if idx > 0:
                story.append(Spacer(1, 10))
                story.append(HRFlowable(width="100%", thickness=0.6, color=_GRIS_LINEA, spaceAfter=6))
            story.append(Paragraph(f"{idx + 1}. {_esc_pdf(nom_a.upper())}", estilos["subtitulo"]))
            story.append(Paragraph(
                f"<b>Documento:</b> {_esc_pdf(doc_a)}  |  <b>Estado:</b> {_esc_pdf(est_a)}  |  "
                f"<b>Resultados No Aprobados:</b> {len(regs)}",
                estilos["meta"],
            ))
            story.append(Spacer(1, 4))
            filas = [
                [r["competencia"], r["ra"], r.get("fecha", "—"), r.get("instructor", "—")]
                for r in regs
            ]
            story.append(_tabla_items_gestion(
                filas,
                ["Competencia", "Resultado de Aprendizaje No Aprobado", "Fecha", "Instructor"],
                [4.6 * cm, 7.6 * cm, 2.2 * cm, 3.6 * cm],
                _ROJO_PDF,
            ))
        doc_pdf.build(story)
        ok(f"Informe de No Aprobados generado en {time.time() - _t0:.1f} s: {nombre_arch}")
        return ruta_pdf

    err(f"Alcance de informe no reconocido: {alcance}")
    return None


# ── Helpers de análisis ───────────────────────────────────────────

def _mostrar_muestra(df: pd.DataFrame, meta: _ColumnasMeta) -> None:
    info("Muestra de nombres en el Excel:")
    for _, fila in df[[meta.nombre, meta.apellido]].drop_duplicates().head(10).iterrows():
        print(f"     {fila[meta.nombre]} | {fila[meta.apellido]}")


def _describir_criterio(
    nombre: str, apellido: str, aprendices_unicos: pd.DataFrame, meta: _ColumnasMeta
) -> str:
    if len(aprendices_unicos) == 1:
        f = aprendices_unicos.iloc[0]
        return f"{f[meta.nombre]} {f[meta.apellido]}"
    if not nombre and not apellido:
        return "Todos los aprendices de la ficha"
    if nombre and not apellido:
        return f"Aprendices con nombre: {nombre}"
    if apellido and not nombre:
        return f"Aprendices con apellido: {apellido}"
    return f"{nombre} {apellido}"


def _sufijo_nombre_archivo(nombre: str, apellido: str) -> str:
    if not nombre and not apellido:
        return "TODOS"
    if nombre and not apellido:
        return f"nombre_{nombre.replace(' ', '_')}"
    if apellido and not nombre:
        return f"apellido_{apellido.replace(' ', '_')}"
    return f"{apellido.replace(' ', '_')}_{nombre.replace(' ', '_')}"


# ══════════════════════════════════════════════════════════════════
#  UTILIDADES DE ARCHIVOS
# ══════════════════════════════════════════════════════════════════

def _carpeta_ficha(numero_ficha: str) -> str:
    ruta = os.path.join(cfg.carpeta_descarga, f"Ficha_{numero_ficha}")
    os.makedirs(ruta, exist_ok=True)
    return ruta


def buscar_excel_ficha(numero_ficha: str) -> Optional[str]:
    for ext in (".xls", ".xlsx"):
        ruta = os.path.join(
            cfg.carpeta_descarga, f"Ficha_{numero_ficha}",
            f"Reporte de Juicios Evaluativos - {numero_ficha}{ext}",
        )
        if os.path.exists(ruta):
            return ruta
    subcarpeta = os.path.join(cfg.carpeta_descarga, f"Ficha_{numero_ficha}")
    if os.path.isdir(subcarpeta):
        for f in glob.glob(os.path.join(subcarpeta, "*.xls*")):
            return f
    for f in glob.glob(os.path.join(cfg.carpeta_descarga, "*.xls*")):
        if numero_ficha in os.path.basename(f):
            return f
    return None



# ══════════════════════════════════════════════════════════════════
#  DASHBOARD
# ══════════════════════════════════════════════════════════════════

# Colombia no tiene horario de verano: el offset respecto a UTC es siempre
# fijo (-5). Usamos esto en vez de datetime.fromtimestamp() "a secas" porque
# ese método usa el huso horario configurado en el sistema operativo, y en
# la VM el reloj suele estar en UTC en vez de en hora de Colombia — lo que
# hacía que la hora mostrada saliera 5 horas adelantada.
_TZ_COLOMBIA = timezone(timedelta(hours=-5))
UMBRAL_LINEA_BASE_GRUPO = 0.70  # 70 % de aprendices activos para definir el ritmo del grupo
_META_CACHE: dict[tuple[str, float], dict] = {}


def _limpiar_doc(val) -> str:
    s = str(val).strip()
    if s.endswith(".0"):
        s = s[:-2]
    return s


def _limpiar_texto_catalogo(s) -> str:
    txt = _re.sub(r"^\d+\s*-\s*", "", str(s)).strip()
    if not txt:
        return "—"
    return txt[0].upper() + txt[1:].lower() if txt.isupper() else txt


def _limpiar_funcionario_nombre(s) -> str:
    txt = _re.sub(r"^(CC|TI|CE|PEP|PPT)\s+\d+\s+-\s+", "", str(s), flags=_re.IGNORECASE).strip()
    if not txt or txt in ("-", "nan", "None"):
        return "—"
    return txt.title()


def _fecha_y_hora_archivo(ruta: str) -> tuple[str, str, float]:
    """Devuelve (fecha_dd_mm_yyyy, hora_12h, mtime) en hora local de Colombia."""
    try:
        mtime = os.path.getmtime(ruta)
        dt_utc = datetime.fromtimestamp(mtime, tz=timezone.utc)
        dt = dt_utc.astimezone(_TZ_COLOMBIA)
        fecha = dt.strftime("%d/%m/%Y")
        hora12 = dt.strftime("%I:%M").lstrip("0") or "12:00"
        sufijo = "a. m." if dt.hour < 12 else "p. m."
        return fecha, f"{hora12} {sufijo}", mtime
    except Exception:
        return "—", "—", 0.0


def _hora_guardado_archivo(ruta: str) -> str:
    """Hora local de Colombia en la que el archivo del reporte quedó
    guardado en disco, en formato 12h, ej. '10:32 a. m.'."""
    _, hora, _ = _fecha_y_hora_archivo(ruta)
    return hora


def _leer_metadatos_excel(ruta_excel: str) -> dict:
    """Lee las primeras 12 filas de metadatos de un reporte SofiaPlus (.xls o .xlsx)."""
    fecha_desc, hora_desc, mtime = _fecha_y_hora_archivo(ruta_excel)
    cache_key = (ruta_excel, mtime)
    if cache_key in _META_CACHE:
        return dict(_META_CACHE[cache_key])

    meta_raw: dict[str, str] = {}
    ext = os.path.splitext(ruta_excel)[1].lower()
    datemode = 0
    usado_xlrd = False

    if ext == ".xls":
        try:
            import xlrd as _xlrd
            wb = _xlrd.open_workbook(ruta_excel)
            ws = wb.sheet_by_index(0)
            datemode = wb.datemode
            usado_xlrd = True
            for i in range(min(12, ws.nrows)):
                k = str(ws.cell_value(i, 0)).strip() if ws.ncols > 0 else ""
                v = ws.cell_value(i, 2) if ws.ncols > 2 else ""
                if k:
                    meta_raw[k] = v
        except Exception:
            meta_raw = {}

    if not meta_raw:
        try:
            import openpyxl as _openpyxl
            wb = _openpyxl.load_workbook(ruta_excel, read_only=True, data_only=True)
            ws = wb.active
            for i, row in enumerate(ws.iter_rows(min_row=1, max_row=12, values_only=True)):
                if not row:
                    continue
                k = str(row[0]).strip() if len(row) > 0 and row[0] is not None else ""
                v = row[2] if len(row) > 2 and row[2] is not None else ""
                if k:
                    meta_raw[k] = v
            wb.close()
        except Exception:
            pass

    def _meta(key: str, default: str = "—") -> str:
        val = meta_raw.get(key, default)
        if val is None:
            return default
        if hasattr(val, "strftime"):
            return val.strftime("%d/%m/%Y")
        s = str(val).strip()
        return s or default

    def _fmt_fecha(key: str) -> str:
        val = meta_raw.get(key)
        if val is None or val == "":
            return "—"
        if hasattr(val, "strftime"):
            return val.strftime("%d/%m/%Y")
        if usado_xlrd:
            try:
                import xlrd as _xlrd
                dt = _xlrd.xldate_as_datetime(float(val), datemode)
                return dt.strftime("%d/%m/%Y")
            except Exception:
                pass
        return str(val).strip() or "—"

    ficha_val = _meta("Ficha de Caracterización:").replace(".0", "")
    resultado = {
        "ficha":          ficha_val,
        "denominacion":   _meta("Denominación:"),
        "estado_ficha":   _meta("Estado de la Ficha de Caracterización:"),
        "fecha_inicio":   _fmt_fecha("Fecha Inicio:"),
        "fecha_fin":      _fmt_fecha("Fecha Fin:"),
        "modalidad":      _meta("Modalidad de Formación:"),
        "regional":       _meta("Regional:"),
        "centro":         _meta("Centro de Formación:"),
        "fecha_reporte":  _meta("Fecha del Reporte:"),
        "fecha_descarga": fecha_desc,
        "hora_descarga":  hora_desc,
        "mtime":          mtime,
    }
    _META_CACHE[cache_key] = dict(resultado)
    return resultado


def listar_fichas_servidor() -> list[dict]:
    """Escanea la carpeta fija de descargas del servidor y devuelve las fichas
    con reportes previamente descargados, ordenadas de la más reciente a la más antigua."""
    base = cfg.carpeta_descarga
    if not base or not os.path.isdir(base):
        return []

    candidatos: dict[str, tuple[float, str]] = {}

    def _registrar(ficha_num: str, ruta: str) -> None:
        if not ficha_num or not os.path.isfile(ruta):
            return
        try:
            mt = os.path.getmtime(ruta)
        except OSError:
            mt = 0.0
        prev = candidatos.get(ficha_num)
        if prev is None or mt > prev[0]:
            candidatos[ficha_num] = (mt, ruta)

    try:
        for entry in os.scandir(base):
            if entry.name.startswith("_tmp_") or entry.name.startswith("."):
                continue
            if entry.is_dir() and entry.name.startswith("Ficha_"):
                ficha_num = entry.name.replace("Ficha_", "", 1).strip()
                if ficha_num.isdigit():
                    for f in glob.glob(os.path.join(entry.path, "*.xls*")):
                        _registrar(ficha_num, f)
            elif entry.is_file() and entry.name.lower().endswith((".xls", ".xlsx")):
                m = _re.search(r"(\d{5,9})", entry.name)
                if m:
                    _registrar(m.group(1), entry.path)
    except OSError:
        return []

    salida = []
    for ficha_num, (_, ruta) in candidatos.items():
        meta = _leer_metadatos_excel(ruta)
        fecha_d = meta["fecha_descarga"]
        hora_d = meta["hora_descarga"]
        salida.append({
            "ficha":               ficha_num,
            "denominacion":        meta["denominacion"],
            "regional":            meta["regional"],
            "centro":              meta["centro"],
            "fecha_reporte":       meta["fecha_reporte"],
            "fecha_descarga":      fecha_d,
            "hora_descarga":       hora_d,
            "fecha_hora_descarga": f"{fecha_d} · {hora_d}" if fecha_d != "—" else hora_d,
            "mtime":               meta["mtime"],
        })

    salida.sort(key=lambda x: x["mtime"], reverse=True)
    return salida


def generar_datos_dashboard(numero_ficha: str, umbral_grupo: float = UMBRAL_LINEA_BASE_GRUPO) -> dict:
    """
    Lee el Excel de la ficha y devuelve un dict JSON-serializable con todos los
    datos del dashboard, incluyendo la nivelación frente al grupo (umbral 70 % de activos).
    """
    ruta_excel = buscar_excel_ficha(numero_ficha)
    if not ruta_excel:
        return {"error": f"No hay reporte descargado para la ficha {numero_ficha}."}

    meta_leida = _leer_metadatos_excel(ruta_excel)
    ficha_meta = {
        "ficha":          meta_leida["ficha"] if meta_leida["ficha"] != "—" else numero_ficha,
        "denominacion":   meta_leida["denominacion"],
        "estado_ficha":   meta_leida["estado_ficha"],
        "fecha_inicio":   meta_leida["fecha_inicio"],
        "fecha_fin":      meta_leida["fecha_fin"],
        "modalidad":      meta_leida["modalidad"],
        "regional":       meta_leida["regional"],
        "centro":         meta_leida["centro"],
        "fecha_reporte":  meta_leida["fecha_reporte"],
        "fecha_descarga": meta_leida["fecha_descarga"],
        "hora_descarga":  meta_leida["hora_descarga"],
    }

    df = pd.read_excel(ruta_excel, header=12)
    df.columns = [
        "tipo_doc", "num_doc", "nombre", "apellidos",
        "estado", "competencia", "ra", "juicio",
        "_", "fecha", "funcionario",
    ]
    for col in ["nombre", "apellidos", "estado", "competencia", "ra", "juicio", "funcionario"]:
        df[col] = df[col].astype(str).str.strip()
    df["num_doc_clean"] = df["num_doc"].map(_limpiar_doc)
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")

    # ── Métricas generales ────────────────────────────────────────
    total_aprendices   = int(df["num_doc_clean"].nunique())
    activos_estados    = ["EN FORMACION", "CONDICIONADO"]
    df_activos         = df[df["estado"].isin(activos_estados)]
    aprendices_activos = int(df_activos["num_doc_clean"].nunique())
    ra_no_aprobados    = int((df["juicio"] == "NO APROBADO").sum())

    df_no_traslado = df[df["estado"] != "TRASLADADO"]
    comp_juicios = df_no_traslado.groupby("competencia")["juicio"].apply(list)
    competencias_sin_evaluar = int(
        sum(1 for ras in comp_juicios if all(j == "POR EVALUAR" for j in ras))
    )

    # ── Estado de aprendices ──────────────────────────────────────
    estado_counts = (
        df.groupby("num_doc_clean")["estado"].first()
        .value_counts().to_dict()
    )
    estados = {str(k): int(v) for k, v in estado_counts.items()}

    # ── Distribución de juicios ───────────────────────────────────
    juicio_counts = df["juicio"].value_counts().to_dict()
    juicios = {str(k): int(v) for k, v in juicio_counts.items()}

    # ── Últimos 10 funcionarios ───────────────────────────────────
    df_con_fecha = df[
        df["fecha"].notna() &
        (~df["funcionario"].isin(["", "  -   ", "nan", "None"]))
    ].copy()
    df_con_fecha = df_con_fecha.sort_values("fecha", ascending=False)
    ultimos_func = df_con_fecha.drop_duplicates(subset=["funcionario"], keep="first").head(10)

    ultimos_funcionarios = [
        {
            "nombre": _limpiar_funcionario_nombre(r["funcionario"]),
            "ra":     _limpiar_texto_catalogo(r["ra"]),
            "fecha":  r["fecha"].strftime("%d/%m/%Y %H:%M"),
        }
        for _, r in ultimos_func.iterrows()
    ]

    # ── Línea base del grupo (umbral >= 70 % de aprendices activos) ──
    rap_stats: dict[tuple[str, str], dict] = {}
    for (comp_raw, ra_raw), grp in df.groupby(["competencia", "ra"], sort=False):
        grp_act = grp[grp["estado"].isin(activos_estados)]
        grp_act_eval = grp_act[grp_act["juicio"].isin(["APROBADO", "NO APROBADO"])]
        n_eval_act = int(grp_act_eval["num_doc_clean"].nunique())
        ratio = (n_eval_act / aprendices_activos) if aprendices_activos > 0 else 0.0
        pct = round(ratio * 100)

        # Instructor principal que evaluó este RAP en el grupo activo
        inst_valid = grp_act_eval[
            ~grp_act_eval["funcionario"].isin(["", "  -   ", "nan", "None"])
        ]["funcionario"]
        if not inst_valid.empty:
            inst_top = _limpiar_funcionario_nombre(inst_valid.mode().iloc[0])
        else:
            inst_top = "—"

        rap_stats[(comp_raw, ra_raw)] = {
            "competencia":      _limpiar_texto_catalogo(comp_raw),
            "ra":               _limpiar_texto_catalogo(ra_raw),
            "eval_activos":     n_eval_act,
            "porcentaje_grupo": pct,
            "en_linea_base":    aprendices_activos > 0 and ratio >= umbral_grupo,
            "instructor_grupo": inst_top,
        }

    base_keys = [k for k, info in rap_stats.items() if info["en_linea_base"]]
    base_keys_set = set(base_keys)

    # ── Avance y nivelación por aprendiz ──────────────────────────
    aprendices_list = []
    no_aprobados_global = []
    activos_atrasados = 0
    activos_adelantados = 0
    activos_al_dia = 0

    for num_doc, grupo in df.groupby("num_doc_clean"):
        nombre_ap   = grupo["nombre"].iloc[0]
        apellido_ap = grupo["apellidos"].iloc[0]
        nombre_full = f"{nombre_ap} {apellido_ap}".title()
        estado_ap   = grupo["estado"].iloc[0]
        total_ra    = int(len(grupo))
        aprobados   = int((grupo["juicio"] == "APROBADO").sum())
        no_aprobados = int((grupo["juicio"] == "NO APROBADO").sum())

        # Mapa de RAPs evaluados para este aprendiz
        eval_ap: dict[tuple[str, str], dict] = {}
        no_aprob_det = []
        raps_presentes_ap = set()

        for _, row in grupo.iterrows():
            key = (row["competencia"], row["ra"])
            raps_presentes_ap.add(key)
            juicio_val = row["juicio"]
            if juicio_val in ("APROBADO", "NO APROBADO"):
                fecha_str = row["fecha"].strftime("%d/%m/%Y %H:%M") if pd.notna(row["fecha"]) else "—"
                inst_str = _limpiar_funcionario_nombre(row["funcionario"])
                eval_ap[key] = {
                    "juicio":     juicio_val,
                    "fecha":      fecha_str,
                    "instructor": inst_str,
                }
                if juicio_val == "NO APROBADO":
                    item_na = {
                        "competencia": _limpiar_texto_catalogo(row["competencia"]),
                        "ra":          _limpiar_texto_catalogo(row["ra"]),
                        "fecha":       fecha_str,
                        "instructor":  inst_str,
                    }
                    no_aprob_det.append(item_na)
                    no_aprobados_global.append({
                        "nombre": nombre_full,
                        "doc":    num_doc,
                        "estado": estado_ap,
                        **item_na,
                    })

        # Faltantes frente al conjunto base (>= 70 % de activos)
        faltantes_grupo = []
        for k in base_keys:
            if k in raps_presentes_ap and k not in eval_ap:
                st = rap_stats[k]
                faltantes_grupo.append({
                    "competencia":       st["competencia"],
                    "ra":                st["ra"],
                    "evaluados_activos": st["eval_activos"],
                    "total_activos":     aprendices_activos,
                    "porcentaje_grupo":  st["porcentaje_grupo"],
                    "instructor_grupo":  st["instructor_grupo"],
                })

        # Adelantados por encima del grupo (< 70 % de activos)
        adelantados_grupo = []
        for k, det in eval_ap.items():
            if k not in base_keys_set:
                st = rap_stats[k]
                adelantados_grupo.append({
                    "competencia":       st["competencia"],
                    "ra":                st["ra"],
                    "juicio":            det["juicio"],
                    "fecha":             det["fecha"],
                    "instructor":        det["instructor"],
                    "evaluados_activos": st["eval_activos"],
                    "total_activos":     aprendices_activos,
                    "porcentaje_grupo":  st["porcentaje_grupo"],
                })

        if estado_ap in activos_estados:
            if len(faltantes_grupo) > 0:
                activos_atrasados += 1
            if len(adelantados_grupo) > 0:
                activos_adelantados += 1
            if len(faltantes_grupo) == 0 and len(adelantados_grupo) == 0 and no_aprobados == 0:
                activos_al_dia += 1

        aprendices_list.append({
            "doc":                  num_doc,
            "nombre":               nombre_full,
            "estado":               estado_ap,
            "total_ra":             total_ra,
            "evaluados":            aprobados + no_aprobados,
            "aprobados":            aprobados,
            "no_aprobados":         no_aprobados,
            "faltantes_grupo":      faltantes_grupo,
            "adelantados_grupo":    adelantados_grupo,
            "no_aprobados_detalle": no_aprob_det,
        })

    _orden_estado = {"EN FORMACION": 0, "CONDICIONADO": 1}
    aprendices_list.sort(key=lambda x: (
        _orden_estado.get(x["estado"], 2),
        -len(x["faltantes_grupo"]),
        -x["no_aprobados"],
        -x["aprobados"] / max(x["total_ra"], 1),
    ))

    grupo_resumen = {
        "umbral_pct":          int(round(umbral_grupo * 100)),
        "linea_base_raps":     len(base_keys),
        "total_raps_programa": len(rap_stats),
        "activos_atrasados":   activos_atrasados,
        "activos_al_dia":      activos_al_dia,
        "activos_adelantados": activos_adelantados,
    }

    return {
        "ficha_meta":               ficha_meta,
        "total_aprendices":         total_aprendices,
        "aprendices_activos":       aprendices_activos,
        "competencias_sin_evaluar": competencias_sin_evaluar,
        "ra_no_aprobados":          ra_no_aprobados,
        "estados":                  estados,
        "juicios":                  juicios,
        "ultimos_funcionarios":     ultimos_funcionarios,
        "aprendices":               aprendices_list,
        "no_aprobados_global":      no_aprobados_global,
        "grupo_resumen":            grupo_resumen,
    }


def generar_consulta_ra(numero_ficha: str, solo_activos: bool = False) -> dict:
    """
    Devuelve la estructura de competencias y RAs con datos de evaluación
    para la consulta interactiva (incluyendo número de documento y resumen por competencia).
    """
    ruta_excel = buscar_excel_ficha(numero_ficha)
    if not ruta_excel:
        return {"error": f"No hay reporte descargado para la ficha {numero_ficha}."}

    df = pd.read_excel(ruta_excel, header=12)
    df.columns = [
        "tipo_doc", "num_doc", "nombre", "apellidos",
        "estado", "competencia", "ra", "juicio",
        "_", "fecha", "funcionario",
    ]
    for col in ["nombre", "apellidos", "estado", "competencia", "ra", "juicio", "funcionario"]:
        df[col] = df[col].astype(str).str.strip()
    df["num_doc_clean"] = df["num_doc"].map(_limpiar_doc)
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")

    ACTIVOS = ["EN FORMACION", "CONDICIONADO"]
    if solo_activos:
        df = df[df["estado"].isin(ACTIVOS)]

    competencias_out = []

    for comp_raw, df_comp in df.groupby("competencia", sort=False):
        comp_nombre = _limpiar_texto_catalogo(comp_raw)
        ras_out = []
        ras_con_pendientes = 0
        ras_sin_evaluar = 0
        instructores_comp: list[str] = []

        for ra_raw, df_ra in df_comp.groupby("ra", sort=False):
            ra_nombre = _limpiar_texto_catalogo(ra_raw)

            evaluados = []
            sin_evaluar = []

            for num_doc, df_ap in df_ra.groupby("num_doc_clean"):
                nombre_ap = f"{df_ap['nombre'].iloc[0]} {df_ap['apellidos'].iloc[0]}".title()
                estado_ap = df_ap["estado"].iloc[0]

                fila_eval = df_ap[df_ap["juicio"].isin(["APROBADO", "NO APROBADO"])]

                if not fila_eval.empty:
                    fila = fila_eval.sort_values("fecha", ascending=False).iloc[0]
                    inst = _limpiar_funcionario_nombre(fila["funcionario"])
                    if inst != "—":
                        instructores_comp.append(inst)
                    evaluados.append({
                        "doc":        num_doc,
                        "nombre":     nombre_ap,
                        "estado":     estado_ap,
                        "juicio":     fila["juicio"],
                        "instructor": inst,
                        "fecha":      fila["fecha"].strftime("%d/%m/%Y %H:%M") if pd.notna(fila["fecha"]) else "—",
                    })
                else:
                    sin_evaluar.append({
                        "doc":    num_doc,
                        "nombre": nombre_ap,
                        "estado": estado_ap,
                    })

            if len(evaluados) == 0:
                ras_sin_evaluar += 1
            elif len(sin_evaluar) > 0:
                ras_con_pendientes += 1

            ras_out.append({
                "ra":          ra_nombre,
                "evaluados":   evaluados,
                "sin_evaluar": sin_evaluar,
            })

        # Estado agregado de la competencia para los selectores visuales
        if ras_sin_evaluar == len(ras_out):
            estado_comp = "sin_evaluar"
        elif ras_con_pendientes > 0:
            estado_comp = "con_pendientes"
        elif ras_sin_evaluar > 0:
            estado_comp = "en_curso"
        else:
            estado_comp = "al_dia"

        inst_principal = (
            max(set(instructores_comp), key=instructores_comp.count)
            if instructores_comp else "Sin instructor registrado"
        )

        competencias_out.append({
            "competencia":        comp_nombre,
            "estado":             estado_comp,
            "instructor":         inst_principal,
            "total_ras":          len(ras_out),
            "ras_con_pendientes": ras_con_pendientes,
            "ras_sin_evaluar":    ras_sin_evaluar,
            "ras":                ras_out,
        })

    return {"competencias": competencias_out}


# ══════════════════════════════════════════════════════════════════
#  INTERFAZ GRÁFICA (tkinter)
# ══════════════════════════════════════════════════════════════════

