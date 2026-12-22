"""
╔══════════════════════════════════════════════════════════════════╗
║     AUTOMATIZADOR DE JUICIOS DE EVALUACIÓN — SERVIDOR WEB        ║
║                      SENA Colombia                               ║
╚══════════════════════════════════════════════════════════════════╝

Ejecutar:
    pip install flask selenium webdriver-manager pandas openpyxl xlrd reportlab
    python app.py

Acceder en: http://localhost:5000
"""

from __future__ import annotations

import glob
import io
import json
import zipfile
import os
import queue
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Optional

from flask import Flask, Response, jsonify, render_template, request, send_file

# ── Import backend ────────────────────────────────────────────────
import sofia_backend as bk
from pathlib import Path as _Path
import platform as _platform

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16 MB upload limit

# ══════════════════════════════════════════════════════════════════
#  GESTIÓN DE TAREAS
# ══════════════════════════════════════════════════════════════════

_tasks: dict[str, dict] = {}   # task_id → {queue, status, archivo, error}
_task_lock = threading.Lock()
_TASK_TTL = 3600               # segundos antes de limpiar tarea antigua


def _cerrar_driver_forzado(driver) -> None:
    """
    Intenta un cierre normal del driver; si falla (navegador colgado /
    sin respuesta / conexión rota), mata el proceso a la fuerza para
    no dejar Chromium huérfano consumiendo RAM indefinidamente.

    También elimina la carpeta temporal de descargas (_tmp_xxxxx) creada
    por configurar_driver(), sin importar en qué paso haya fallado el
    proceso (login, navegación, búsqueda de ficha, etc.). Antes solo se
    limpiaba dentro de descargar_excel(), así que si el proceso fallaba
    antes de llegar ahí (credenciales inválidas, portal caído, ficha no
    encontrada...) la carpeta quedaba huérfana en el servidor.
    """
    carpeta_tmp = getattr(driver, "_sofia_tmp_dir", "")

    try:
        driver.quit()
    except Exception:
        # quit() falló: forzar el cierre del proceso subyacente.
        try:
            proc = getattr(getattr(driver, "service", None), "process", None)
            if proc:
                proc.kill()      # SIGKILL al chromedriver, que se lleva a chromium
                proc.wait(timeout=5)
        except Exception:
            pass

    if carpeta_tmp:
        bk._limpiar_tmp(carpeta_tmp, carpeta_tmp)


def _new_task(task_id: str) -> dict:
    task = {
        "id":      task_id,
        "queue":   queue.Queue(),
        "status":  "running",   # running | done | error
        "archivo": None,        # ruta local del PDF generado
        "created": time.time(),
    }
    with _task_lock:
        _tasks[task_id] = task
    return task


def _get_task(task_id: str) -> Optional[dict]:
    with _task_lock:
        return _tasks.get(task_id)


def _put(task: dict, type_: str, **kwargs) -> None:
    """Encola un evento SSE."""
    task["queue"].put({"type": type_, **kwargs})


def _cleanup_old_tasks():
    """Elimina tareas más antiguas de TTL del diccionario."""
    now = time.time()
    with _task_lock:
        dead = [tid for tid, t in _tasks.items() if now - t["created"] > _TASK_TTL]
        for tid in dead:
            del _tasks[tid]


# ══════════════════════════════════════════════════════════════════
#  CONTEXTO DE LOG → SSE
# ══════════════════════════════════════════════════════════════════

@contextmanager
def _log_context(task: dict):
    """
    Redirige todos los logs del backend (ok/err/info/titulo)
    al queue SSE de la tarea mediante contextvars.
    """
    def _cb(level: str, msg: str):
        # Limpiar ANSI antes de enviar al browser
        import re
        clean = re.sub(r"\x1b\[[0-9;]*m", "", msg)
        _put(task, "log", level=level, msg=clean)

    token = bk._log_ctx.set(_cb)
    try:
        yield
    finally:
        bk._log_ctx.reset(token)


# ══════════════════════════════════════════════════════════════════
#  HELPERS DE PASOS
# ══════════════════════════════════════════════════════════════════

def _paso(task: dict, index: int, estado: str):
    """Emite evento de actualización de paso (en_curso | listo | error)."""
    _put(task, "paso", index=index, estado=estado)


def _fin(task: dict, exito: bool, msg: str = ""):
    task["status"] = "done" if exito else "error"
    _put(task, "fin", exito=exito, msg=msg)
    # Señal especial para que el generador SSE cierre
    _put(task, "_cerrar")


# ══════════════════════════════════════════════════════════════════
#  LÓGICA DE TAREAS EN HILO
# ══════════════════════════════════════════════════════════════════

PASOS_DESCARGA = [
    "Abriendo navegador", "Iniciando sesión", "Seleccionando rol",
    "Navegando al reporte", "Buscando ficha", "Descargando archivo",
]
PASOS_CONSULTA = ["Leyendo reporte", "Filtrando aprendices", "Generando documento"]
PASOS_COMPLETO = [
    "Abriendo navegador", "Iniciando sesión", "Seleccionando rol",
    "Navegando al reporte", "Buscando ficha", "Descargando archivo",
    "Generando informe",
]


def _run_descargar(task_id: str, usuario: str, contrasena: str, numero_ficha: str):
    task   = _get_task(task_id)
    driver = None
    _t0    = time.time()
    with _log_context(task):
        try:
            _paso(task, 0, "en_curso")
            driver = bk.configurar_driver()
            _paso(task, 0, "listo")

            _paso(task, 1, "en_curso")
            bk.iniciar_sesion(driver, usuario, contrasena)
            _paso(task, 1, "listo")

            _paso(task, 2, "en_curso")
            bk.seleccionar_rol_instructor(driver)
            _paso(task, 2, "listo")

            _paso(task, 3, "en_curso")
            bk.navegar_reporte_juicios(driver)
            _paso(task, 3, "listo")

            _paso(task, 4, "en_curso")
            mtime_ref = [0.0]
            bk.buscar_ficha_y_aprendiz(driver, numero_ficha, mtime_ref)
            _paso(task, 4, "listo")

            _paso(task, 5, "en_curso")
            ruta = bk.descargar_excel(numero_ficha, mtime_ref[0],
                                      t_inicio=_t0,
                                      carpeta_tmp=getattr(driver, "_sofia_tmp_dir", ""))
            if ruta:
                task["archivo"] = ruta
                _paso(task, 5, "listo")
                _put(task, "archivo", nombre=os.path.basename(ruta))
                _fin(task, True, f"Reporte descargado: {os.path.basename(ruta)}")
            else:
                _paso(task, 5, "error")
                _fin(task, False, "No se encontró el archivo descargado.")

        except Exception as ex:
            _paso(task, -1, "error")
            _fin(task, False, _mensaje_error(ex))
        finally:
            if driver:
                _cerrar_driver_forzado(driver)


def _run_consultar(
    task_id: str, numero_ficha: str, nombre: str, apellido: str,
    tipo: str, solo_activos: bool,
    alcance: str = "grupo", doc_aprendiz: str = "",
):
    task = _get_task(task_id)
    with _log_context(task):
        try:
            _paso(task, 0, "en_curso")
            ruta_excel = bk.buscar_excel_ficha(numero_ficha)
            if not ruta_excel:
                _paso(task, 0, "error")
                _fin(task, False,
                     f"No hay reporte descargado para la ficha {numero_ficha}. "
                     "Descárgalo primero desde el Paso 1.")
                return
            _paso(task, 0, "listo")

            _paso(task, 1, "en_curso")
            _paso(task, 1, "listo")

            _paso(task, 2, "en_curso")
            alcance_norm = (alcance or "grupo").strip().lower()

            # Flujo moderno por alcance (grupo, aprendiz por doc, rezagados, adelantados, no_aprobados)
            if alcance_norm in ("rezagados", "adelantados", "no_aprobados") or (
                alcance_norm == "aprendiz" and doc_aprendiz
            ):
                resultado = bk.generar_informe_gestion(
                    numero_ficha,
                    alcance=alcance_norm,
                    tipo=tipo,
                    solo_activos=solo_activos,
                    doc_aprendiz=doc_aprendiz,
                )
                if not resultado:
                    _paso(task, 2, "error")
                    _fin(task, False, "No se encontraron registros para el alcance seleccionado.")
                    return

                task["archivo"] = resultado
                _paso(task, 2, "listo")
                if os.path.isdir(resultado):
                    _put(task, "archivo", nombre=os.path.basename(resultado) + ".zip", es_zip=True)
                    _fin(task, True, "Informes independientes generados.")
                else:
                    _put(task, "archivo", nombre=os.path.basename(resultado))
                    _fin(task, True, f"Informe generado: {os.path.basename(resultado)}")
                return

            # Flujo clásico (grupo completo o búsqueda heredada por nombre/apellido)
            if tipo == "independiente":
                carpeta = bk.analizar_juicios_independientes(
                    ruta_excel, nombre, apellido, numero_ficha,
                    solo_activos=solo_activos,
                )
                if not carpeta:
                    _paso(task, 2, "error")
                    _fin(task, False, "No se generaron informes. Revisa el registro.")
                    return
                task["archivo"] = carpeta
                _paso(task, 2, "listo")
                _put(task, "archivo", nombre=os.path.basename(carpeta) + ".zip", es_zip=True)
                _fin(task, True, "Informes independientes generados.")
            else:
                ruta_doc = bk.analizar_juicios(
                    ruta_excel, nombre, apellido, solo_activos=solo_activos
                )
                if ruta_doc:
                    task["archivo"] = ruta_doc
                    _paso(task, 2, "listo")
                    _put(task, "archivo", nombre=os.path.basename(ruta_doc))
                    _fin(task, True, f"Informe generado: {os.path.basename(ruta_doc)}")
                else:
                    _paso(task, 2, "error")
                    _fin(task, False, "No se generó el informe. Revisa el registro.")

        except Exception as ex:
            _paso(task, -1, "error")
            _fin(task, False, _mensaje_error(ex))


def _run_completo(
    task_id: str, usuario: str, contrasena: str, numero_ficha: str,
    nombre: str, apellido: str, tipo: str, solo_activos: bool,
):
    task   = _get_task(task_id)
    driver = None
    _t0    = time.time()
    with _log_context(task):
        try:
            _paso(task, 0, "en_curso")
            driver = bk.configurar_driver()
            _paso(task, 0, "listo")

            _paso(task, 1, "en_curso")
            bk.iniciar_sesion(driver, usuario, contrasena)
            _paso(task, 1, "listo")

            _paso(task, 2, "en_curso")
            bk.seleccionar_rol_instructor(driver)
            _paso(task, 2, "listo")

            _paso(task, 3, "en_curso")
            bk.navegar_reporte_juicios(driver)
            _paso(task, 3, "listo")

            _paso(task, 4, "en_curso")
            mtime_ref = [0.0]
            bk.buscar_ficha_y_aprendiz(driver, numero_ficha, mtime_ref)
            _paso(task, 4, "listo")

            _paso(task, 5, "en_curso")
            ruta_excel = bk.descargar_excel(numero_ficha, mtime_ref[0],
                                             t_inicio=_t0,
                                             carpeta_tmp=getattr(driver, "_sofia_tmp_dir", ""))
            if not ruta_excel:
                _paso(task, 5, "error")
                _fin(task, False, "No se encontró el archivo descargado.")
                return
            _paso(task, 5, "listo")

            _paso(task, 6, "en_curso")
            if tipo == "independiente":
                carpeta = bk.analizar_juicios_independientes(
                    ruta_excel, nombre, apellido, numero_ficha,
                    solo_activos=solo_activos,
                )
                task["archivo"] = carpeta
                _put(task, "archivo", nombre=os.path.basename(carpeta) + ".zip", es_zip=True)
                _paso(task, 6, "listo")
                _fin(task, True, "Proceso completo — informes independientes generados.")
            else:
                ruta_doc = bk.analizar_juicios(
                    ruta_excel, nombre, apellido, solo_activos=solo_activos
                )
                if ruta_doc:
                    task["archivo"] = ruta_doc
                    _put(task, "archivo", nombre=os.path.basename(ruta_doc))
                    _paso(task, 6, "listo")
                    _fin(task, True, f"Proceso completo — {os.path.basename(ruta_doc)}")
                else:
                    _paso(task, 6, "error")
                    _fin(task, False, "No se generó el informe. Revisa el log.")

        except Exception as ex:
            _paso(task, -1, "error")
            _fin(task, False, _mensaje_error(ex))
        finally:
            if driver:
                _cerrar_driver_forzado(driver)


def _mensaje_error(ex: Exception) -> str:
    txt = str(ex).lower()
    if "portal_no_disponible" in txt:
        return (
            "⚠️ El portal Sofía Plus no se encuentra disponible en este momento. "
            "Por favor intenta de nuevo más tarde."
        )
    if "credenciales_invalidas" in txt:
        return "Usuario o contraseña incorrectos. Verifica tus credenciales de Sofía Plus."
    if "formulario_no_encontrado" in txt:
        return (
            "⚠️ El portal Sofía Plus no se encuentra disponible en este momento. "
            "Por favor intenta de nuevo más tarde."
        )
    if "navegador_no_encontrado" in txt:
        return ("No se encontró Chrome ni Edge instalado. "
                "Instala uno de los dos navegadores para continuar.")
    if "ficha_no_encontrada" in txt:
        return f"La ficha no fue encontrada en Sofía Plus. Verifica el número."
    if "popup_no_abierto" in txt:
        return "No se pudo abrir el popup de fichas. Intenta de nuevo."
    if "consultar_fallido" in txt:
        return "No se pudo hacer clic en 'Consultar'. Intenta de nuevo."
    if "read timed out" in txt or "readtimeouterror" in txt:
        print(f"[DEBUG timeout navegador] {str(ex)}")
        return (
            "⚠️ El portal Sofía Plus tardó demasiado en responder (más de 2 minutos) "
            "y el navegador se quedó esperando. Puede ser el portal, o la conexión "
            "del servidor hacia SENA. Intenta de nuevo en unos minutos."
        )
    if "chrome" in txt or "driver" in txt or "webdriver" in txt:
        print(f"[DEBUG navegador] {str(ex)}")
        return "Problema con el navegador. Asegúrate de tener Chrome o Edge instalado y actualizado."
    return f"Error inesperado: {str(ex)[:200]}"


# ══════════════════════════════════════════════════════════════════
#  RUTAS API
# ══════════════════════════════════════════════════════════════════

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/descargar", methods=["POST"])
def api_descargar():
    data         = request.get_json(force=True)
    usuario      = data.get("usuario", "").strip()
    contrasena   = data.get("contrasena", "").strip()
    numero_ficha = data.get("numero_ficha", "").strip()

    if not all([usuario, contrasena, numero_ficha]):
        return jsonify(error="Faltan campos obligatorios"), 400

    task_id = str(uuid.uuid4())
    _new_task(task_id)
    # Enviar definición de pasos al cliente junto con el task_id
    t = threading.Thread(
        target=_run_descargar,
        args=(task_id, usuario, contrasena, numero_ficha),
        daemon=True,
    )
    t.start()
    return jsonify(task_id=task_id, pasos=PASOS_DESCARGA)


@app.route("/api/consultar", methods=["POST"])
def api_consultar():
    data         = request.get_json(force=True)
    numero_ficha = _sanitizar_ficha(data.get("numero_ficha", ""))
    nombre       = data.get("nombre", "").strip()
    apellido     = data.get("apellido", "").strip()
    tipo         = data.get("tipo", "consolidado")
    solo_activos = bool(data.get("solo_activos", False))
    alcance      = (data.get("alcance") or "grupo").strip().lower()
    doc_aprendiz = (data.get("doc_aprendiz") or "").strip()

    if not numero_ficha:
        return jsonify(error="Número de ficha requerido"), 400
    if alcance not in ("grupo", "aprendiz", "rezagados", "adelantados", "no_aprobados"):
        return jsonify(error="Alcance de informe no válido"), 400
    if alcance == "aprendiz" and not doc_aprendiz and not (nombre or apellido):
        return jsonify(error="Seleccione un aprendiz para generar el informe individual"), 400

    task_id = str(uuid.uuid4())
    _new_task(task_id)
    t = threading.Thread(
        target=_run_consultar,
        args=(task_id, numero_ficha, nombre, apellido, tipo, solo_activos, alcance, doc_aprendiz),
        daemon=True,
    )
    t.start()
    return jsonify(task_id=task_id, pasos=PASOS_CONSULTA)


@app.route("/api/completo", methods=["POST"])
def api_completo():
    data         = request.get_json(force=True)
    usuario      = data.get("usuario", "").strip()
    contrasena   = data.get("contrasena", "").strip()
    numero_ficha = data.get("numero_ficha", "").strip()
    nombre       = data.get("nombre", "").strip()
    apellido     = data.get("apellido", "").strip()
    tipo         = data.get("tipo", "consolidado")
    solo_activos = bool(data.get("solo_activos", False))

    if not all([usuario, contrasena, numero_ficha]):
        return jsonify(error="Faltan campos obligatorios"), 400

    task_id = str(uuid.uuid4())
    _new_task(task_id)
    t = threading.Thread(
        target=_run_completo,
        args=(task_id, usuario, contrasena, numero_ficha,
              nombre, apellido, tipo, solo_activos),
        daemon=True,
    )
    t.start()
    return jsonify(task_id=task_id, pasos=PASOS_COMPLETO)


@app.route("/api/stream/<task_id>")
def api_stream(task_id: str):
    """Server-Sent Events — transmite el progreso de la tarea en tiempo real."""
    task = _get_task(task_id)
    if not task:
        return Response("Task not found", status=404)

    def _generate():
        q = task["queue"]
        while True:
            try:
                event = q.get(timeout=30)
            except queue.Empty:
                yield "event: ping\ndata: {}\n\n"
                continue

            if event.get("type") == "_cerrar":
                break

            payload = json.dumps(event, ensure_ascii=False)
            yield f"data: {payload}\n\n"

        # Enviar evento final y cerrar stream
        yield f"data: {json.dumps({'type': '_eof'})}\n\n"

    return Response(
        _generate(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control":  "no-cache",
            "X-Accel-Buffering": "no",  # Nginx: deshabilitar buffering
        },
    )


@app.route("/api/descargar-archivo/<task_id>")
def api_descargar_archivo(task_id: str):
    """Sirve el PDF (o ZIP de carpeta) generado para descarga en el browser."""
    task = _get_task(task_id)
    if not task or not task.get("archivo"):
        return jsonify(error="Archivo no disponible"), 404

    ruta = task["archivo"]

    # ── Carpeta de independientes → empaquetar en ZIP en memoria ─
    if os.path.isdir(ruta):
        nombre_zip = os.path.basename(ruta) + ".zip"
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            for raiz, _, archivos in os.walk(ruta):
                for archivo in archivos:
                    ruta_abs = os.path.join(raiz, archivo)
                    ruta_rel = os.path.relpath(ruta_abs, ruta)
                    zf.write(ruta_abs, ruta_rel)
        buf.seek(0)
        return send_file(
            buf,
            as_attachment=True,
            download_name=nombre_zip,
            mimetype="application/zip",
        )

    # ── Archivo único (PDF) ──────────────────────────────────────
    if not os.path.isfile(ruta):
        return jsonify(error="Archivo no encontrado en disco"), 404

    ext = os.path.splitext(ruta)[1].lower()
    mimetype = (
        "application/pdf"
        if ext == ".pdf" else "application/octet-stream"
    )
    return send_file(
        ruta,
        as_attachment=True,
        download_name=os.path.basename(ruta),
        mimetype=mimetype,
    )


def _sanitizar_ficha(numero_ficha: str) -> str:
    """Permite únicamente dígitos en el número de ficha para evitar path traversal."""
    limpio = "".join(ch for ch in (numero_ficha or "").strip() if ch.isdigit())
    return limpio


@app.route("/api/fichas")
def api_fichas():
    """Lista los reportes de fichas previamente descargados en el servidor."""
    return jsonify(fichas=bk.listar_fichas_servidor())


@app.route("/api/dashboard/<numero_ficha>")
def api_dashboard(numero_ficha: str):
    """Devuelve los datos calculados del dashboard para una ficha (umbral grupo: 70%)."""
    ficha = _sanitizar_ficha(numero_ficha)
    if not ficha:
        return jsonify(error="Número de ficha inválido"), 400
    datos = bk.generar_datos_dashboard(ficha)
    if "error" in datos:
        return jsonify(datos), 404
    return jsonify(datos)


@app.route("/api/dashboard/subir", methods=["POST"])
def api_dashboard_subir():
    """Permite subir manualmente el archivo Excel del reporte de una ficha
    (por si el usuario ya lo tiene descargado y no quiere volver a
    descargarlo desde Sofía Plus). El archivo se guarda con el nombre
    esperado por buscar_excel_ficha() para que el resto del flujo del
    dashboard funcione sin cambios."""
    numero_ficha = _sanitizar_ficha(request.form.get("numero_ficha", ""))
    archivo = request.files.get("archivo")

    if not numero_ficha:
        return jsonify(error="Número de ficha inválido o vacío"), 400
    if not archivo or not archivo.filename:
        return jsonify(error="No se recibió ningún archivo"), 400

    ext = os.path.splitext(archivo.filename)[1].lower()
    if ext not in (".xls", ".xlsx"):
        return jsonify(error="El archivo debe ser un Excel (.xls o .xlsx)"), 400

    carpeta = bk._carpeta_ficha(numero_ficha)
    destino = os.path.join(
        carpeta, f"Reporte de Juicios Evaluativos - {numero_ficha}{ext}"
    )
    try:
        archivo.save(destino)
    except Exception as e:
        return jsonify(error=f"No se pudo guardar el archivo: {e}"), 500

    return jsonify(ok=True, ficha=numero_ficha)


@app.route("/api/consulta_ra/<numero_ficha>")
def api_consulta_ra(numero_ficha: str):
    """Devuelve competencias y RAs con datos de evaluación para consulta interactiva."""
    ficha = _sanitizar_ficha(numero_ficha)
    if not ficha:
        return jsonify(error="Número de ficha inválido"), 400
    solo_activos = request.args.get("solo_activos", "false").lower() == "true"
    datos = bk.generar_consulta_ra(ficha, solo_activos=solo_activos)
    if "error" in datos:
        return jsonify(datos), 404
    return jsonify(datos)


@app.route("/api/estado")
def api_estado():
    """Ping para verificar que el servidor está activo."""
    _cleanup_old_tasks()
    return jsonify(ok=True, version="2.0.0", umbral_grupo_pct=int(round(bk.UMBRAL_LINEA_BASE_GRUPO * 100)))


@app.route("/api/carpeta")
def api_carpeta():
    """Solo lectura: devuelve el nombre lógico de la carpeta fija del servidor."""
    nombre = os.path.basename(os.path.normpath(str(bk.cfg.carpeta_descarga))) or "descargas"
    return jsonify(carpeta=nombre, solo_lectura=True)


# ══════════════════════════════════════════════════════════════════
#  PUNTO DE ENTRADA
# ══════════════════════════════════════════════════════════════════

def _limpiar_temporales_huerfanas() -> None:
    """Elimina carpetas _tmp_xxxxx que hayan quedado de una ejecución
    anterior interrumpida abruptamente (ej. el proceso murió antes de
    llegar al bloque finally que limpia normalmente cada descarga)."""
    try:
        patron = os.path.join(bk.cfg.carpeta_descarga, "_tmp_*")
        huerfanas = glob.glob(patron)
        for carpeta in huerfanas:
            if os.path.isdir(carpeta):
                bk._limpiar_tmp(carpeta, carpeta)
        if huerfanas:
            print(f"  🧹 {len(huerfanas)} carpeta(s) temporal(es) huérfana(s) eliminada(s) al iniciar.")
    except Exception as e:
        print(f"  ⚠ No se pudieron limpiar carpetas temporales huérfanas: {e}")


if __name__ == "__main__":
    _limpiar_temporales_huerfanas()
    port = int(os.environ.get("PORT", 5000))
    host = os.environ.get("HOST", "127.0.0.1")
    print(f"\n  🌿 Sofía Plus — Servidor web corriendo en http://{host}:{port}\n")
    # use_reloader=False importante: evita que el driver se inicie dos veces
    app.run(host=host, port=port, debug=False, use_reloader=False, threaded=True)
