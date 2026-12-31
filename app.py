"""Página del asistente didáctico de integrales (Streamlit)."""
import hmac
import io
import secrets
import time

import streamlit as st
from PIL import Image, ImageOps

from asistente import crear_cliente, mensaje_usuario, responder_con_respaldo
from ejemplos import CARPETA, entregado
from formulas import en_grande, mensaje_asistente, mensaje_estudiante
from registro import activo, comprobaciones, registrar
from teclado import teclado

TITULO = "Asistente de integrales – AM I"
MAX_MENSAJES = 80  # entre los dos: 40 del estudiante y 40 del asistente

st.set_page_config(page_title=TITULO, page_icon="∫")


def ajuste(nombre, defecto=""):
    try:
        return st.secrets.get(nombre, defecto)
    except FileNotFoundError:
        return defecto


def preparar_foto(archivo):
    """Endereza, achica y vuelve a guardar la foto, sin ubicación ni otros datos ocultos."""
    imagen = ImageOps.exif_transpose(Image.open(archivo)).convert("RGB")
    imagen.thumbnail((1600, 1600))
    salida = io.BytesIO()
    imagen.save(salida, "JPEG", quality=88)
    return salida.getvalue()


def explicar_error(error):
    codigo = getattr(error, "code", None)
    if codigo == 429:
        return "Se llegó al límite de uso gratuito. Esperá un minuto y probá de nuevo; si sigue igual, volvé mañana."
    if codigo in (401, 403) or (codigo == 400 and "api key" in str(error).lower()):
        return "La clave de Gemini no funciona. Si la acabás de crear, esperá un minuto. Si no, revisala."
    if codigo == 503:
        return "El servicio de Google está saturado. Probá de nuevo en unos minutos."
    if codigo == 404:
        return "El modelo configurado no está disponible."
    return "No pude responder en este momento. Probá de nuevo en unos segundos."


def mostrar(m, numero=0):
    with st.chat_message("user" if m["rol"] == "user" else "assistant"):
        if m.get("foto"):
            st.image(m["foto"], width=320)
        if m["texto"]:
            st.markdown(en_grande((mensaje_estudiante if m["rol"] == "user" else mensaje_asistente)(m["texto"])))
        if m.get("ejemplo"):
            st.download_button("📄 Descargar ejemplo resuelto (PDF)", (CARPETA / f"{m['ejemplo']}.pdf").read_bytes(), "ejemplo_resuelto.pdf",
                               "application/pdf", key=f"ejemplo_{numero}", on_click="ignore")
        if m.get("segundos") and ajuste("MOSTRAR_TIEMPO", False):
            st.caption(f"{m['segundos']:.1f} segundos · {m['modelo']}")


def reiniciar():
    st.session_state.mensajes, st.session_state.historial = [], []
    st.session_state.pendiente = st.session_state.aviso = None
    st.session_state.conversacion = "C-" + secrets.token_hex(3)  # número al azar: no identifica a la persona


def enviar():
    """Guarda el mensaje antes de responder: así no se pierde y el cuadro queda bloqueado mientras el asistente piensa."""
    st.session_state.pendiente, st.session_state.aviso = st.session_state.cuadro, None


def terminar(aviso=None):
    """Libera el cuadro de texto. Si algo falló, muestra el motivo debajo de la conversación."""
    st.session_state.pendiente, st.session_state.aviso = None, aviso
    st.rerun()


if "mensajes" not in st.session_state:
    reiniciar()

izquierda, derecha = st.columns([4, 1.4], vertical_alignment="center")
izquierda.subheader(TITULO)
izquierda.caption("Te guío para resolver, sin darte la respuesta.")
REGISTRO = str(ajuste("REGISTRO_URL")).strip()
if activo(REGISTRO) and not st.session_state.mensajes:
    st.caption("📝 Lo que se escribe acá se guarda, sin tu nombre ni tus fotos, para evaluar y mejorar el asistente. Si no estás de acuerdo, no lo uses.")

contrasena = str(ajuste("CONTRASENA"))
if contrasena and not st.session_state.get("entro"):
    with st.form("entrada"):
        escrita = st.text_input("Contraseña de acceso", type="password")
        if st.form_submit_button("Entrar"):
            if hmac.compare_digest(escrita.encode(), contrasena.encode()):
                st.session_state.entro = True
                st.rerun()
            time.sleep(1)
            st.error("La contraseña no es correcta.")
    st.stop()

derecha.button("Nueva integral", on_click=reiniciar, use_container_width=True)

clave = str(ajuste("GEMINI_API_KEY")).strip()
if not clave:
    st.info("Falta la clave de Gemini. Copiala, abrí «1 - Poner mi clave.bat» y después actualizá esta página.")
    st.stop()

if not st.session_state.mensajes:
    with st.chat_message("assistant"):
        st.markdown("¡Hola! Escribí tu integral o subí una foto y la pensamos juntos. ¿Con cuál querés empezar?")
        st.caption("Para escribir: x^2 es $x^2$, e^(3x) es $e^{3x}$, raiz(x) es $\\sqrt{x}$, (x+1)/2 es $\\frac{x+1}{2}$.")
for numero, m in enumerate(st.session_state.mensajes):
    mostrar(m, numero)
quedan = (MAX_MENSAJES - len(st.session_state.mensajes)) // 2
if 0 < quedan <= 5:
    st.info(f"En esta conversación {'te queda 1 mensaje' if quedan == 1 else f'te quedan {quedan} mensajes'}. Para otra integral, tocá «Nueva integral».")

with st.bottom:
    st.chat_input("Esperá la respuesta…" if st.session_state.pendiente else "Escribí tu integral o subí una foto", accept_file=True,
                  file_type=["jpg", "jpeg", "png", "webp"], max_chars=1500, key="cuadro", on_submit=enviar,
                  disabled=bool(st.session_state.pendiente))
    teclado()
    st.caption("Puede equivocarse: verificá derivando. No subas datos personales: Google puede usar estas conversaciones.")

if st.session_state.aviso:
    st.error(st.session_state.aviso)
entrada = st.session_state.pendiente
if entrada:
    if len(st.session_state.mensajes) >= MAX_MENSAJES:
        terminar("Esta conversación ya es muy larga. Tocá «Nueva integral» para seguir.")
    foto = None
    if entrada.files:
        try:
            foto = preparar_foto(entrada.files[0])
        except Exception:
            terminar("No pude abrir esa imagen. Probá con otra foto en JPG o PNG.")
    nuevo = {"rol": "user", "texto": entrada.text or "", "foto": foto}
    mostrar(nuevo)
    # Se trabaja sobre una copia: si algo falla, la conversación queda como estaba.
    historial = st.session_state.historial + [mensaje_usuario(entrada.text, foto)]
    with st.chat_message("assistant"):
        inicio, texto, lugar = time.time(), "", st.empty()
        lugar.caption("Pensando…")
        try:
            cliente = crear_cliente(clave)
            modelos = [m for m in (ajuste("MODELO", "gemini-3.5-flash-lite"), ajuste("MODELO_RESPALDO", "gemini-3.1-flash-lite")) if m]
            usado = []
            for trozo in responder_con_respaldo(cliente, modelos, ajuste("RAZONAMIENTO", "medium"), historial, usado):
                texto += trozo
                lugar.markdown(en_grande(mensaje_asistente(texto, terminado=False)) or "…")
            if not texto.strip():
                raise RuntimeError("respuesta vacía")
        except Exception as error:
            print("Error al consultar Gemini:", type(error).__name__, getattr(error, "code", ""))
            registrar(REGISTRO, [], st.session_state.mensajes, conversacion=st.session_state.conversacion, numero=len(st.session_state.mensajes) // 2 + 1,
                      foto=bool(foto), estudiante=nuevo["texto"], asistente=texto, segundos=round(time.time() - inicio, 1),
                      error=f"{type(error).__name__} {getattr(error, 'code', '') or ''}".strip())
            terminar(explicar_error(error) + (f" Tu mensaje era: {nuevo['texto']}" if nuevo["texto"] else ""))
    segundos, modelo = time.time() - inicio, usado[0] if usado else ""
    turno = historial[len(st.session_state.historial) + 1:]
    estados, ejemplo = comprobaciones(turno), entregado(turno)
    registrar(REGISTRO, estados, st.session_state.mensajes, conversacion=st.session_state.conversacion, numero=len(st.session_state.mensajes) // 2 + 1,
              foto=bool(foto), estudiante=nuevo["texto"], asistente=texto + (f" [Ejemplo en PDF: {ejemplo}]" if ejemplo else ""), segundos=round(segundos, 1), modelo=modelo)
    st.session_state.historial = historial
    st.session_state.mensajes += [nuevo, {"rol": "model", "texto": texto, "segundos": segundos, "modelo": modelo, "ejemplo": ejemplo,
                                         "resuelto": "correcto" in estados}]
    terminar()
