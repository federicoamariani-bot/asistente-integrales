"""Registro de uso: manda cada intercambio a una planilla privada de Google, sin demorar el chat."""
import json
import threading
import urllib.request

from analisis import legible, metodo, revisar

INICIO = "https://script.google.com/macros/s/"
ESTADOS = {"correcto": "correcto", "incorrecto": "incorrecto", "paso_correcto": "paso correcto", "no_se_pudo_leer": "no se pudo leer",
           "no_coincide_con_lo_escrito": "no coincide con lo escrito"}


def activo(url):
    return str(url).startswith(INICIO)


def comprobaciones(contenidos):
    """Qué respondió el verificador durante el turno, por ejemplo: ["incorrecto"]."""
    return [p.function_response.response.get("estado", "") for c in contenidos for p in c.parts
            if p.function_response and "estado" in p.function_response.response]


def preparar(fila, estados, mensajes):
    """Completa la fila: el verificador, los motivos para revisarla y el texto con fórmulas fáciles de leer."""
    try:
        previo = mensajes[-2] if len(mensajes) > 1 else {}
        fila["revisar"] = revisar(fila["estudiante"], fila["asistente"], estados, [m["texto"] for m in mensajes], fila["foto"],
                                  bool(previo.get("foto")), any(m.get("resuelto") for m in mensajes), fila["segundos"], fila.get("error", ""))
        fila["metodo"] = metodo([m["texto"] for m in mensajes] + [fila["estudiante"], fila["asistente"]])
        fila["asistente"] = legible(fila["asistente"])
    except Exception as error:
        print("Registro: no se pudo analizar,", type(error).__name__)
        fila["revisar"] = "No se pudo analizar"
    fila["verificador"] = ", ".join(ESTADOS.get(e, e.replace("_", " ")) for e in estados)
    return fila


def enviar(url, fila):
    """Hace el envío. Devuelve si se guardó; un error acá nunca afecta al estudiante."""
    try:
        pedido = urllib.request.Request(url, json.dumps(fila).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(pedido, timeout=20) as r:
            bien = json.loads(r.read(2000)).get("ok") is True
    except Exception as error:  # sin detalles: el mensaje podría incluir el enlace privado
        print("Registro: no se pudo guardar,", type(error).__name__)
        return False
    if not bien:
        print("Registro: la planilla rechazó el dato")
    return bien


def registrar(url, estados, mensajes, **fila):
    """Analiza y envía en segundo plano, para que el estudiante no espere."""
    if activo(url):
        copia = [dict(m) for m in mensajes]
        threading.Thread(target=lambda: enviar(str(url), preparar(fila, estados, copia)), daemon=True).start()
