"""Ejemplos resueltos en PDF: son el último recurso, cuando las pistas no alcanzaron."""
import re
from pathlib import Path

from analisis import _plano
from verificador import leer, x

CARPETA = Path(__file__).with_name("ejemplos")
PISTAS_ANTES = 3  # respuestas del asistente antes de poder ofrecer un ejemplo

# código: (integral, para qué ejercicios sirve, otras integrales que el PDF resuelve en el camino)
CATALOGO = {
    "inmediata_producto": ("raiz(x)*(x^2+3)", "inmediata: producto de potencias o raíces que se distribuye", ()),
    "inmediata_cuadrado": ("(x^3+2)^2", "inmediata: cuadrado que hay que desarrollar", ()),
    "inmediata_cociente": ("(x^3+4*x^2-2)/x^2", "inmediata: cociente con un solo término abajo, o una suma de tabla", ()),
    "sustitucion_lineal": ("cos(3*x+2)", "sustitución: función con ax+b adentro", ()),
    "sustitucion_potencia": ("x^2*(x^3+4)^5", "sustitución: potencia, raíz, cociente o exponencial con la derivada de lo de adentro como factor", ()),
    "sustitucion_logaritmo": ("ln(x)^3/x", "sustitución: aparece ln(x) junto con 1/x", ()),
    "sustitucion_trigonometrica": ("sen(x)^3", "sustitución: potencias de seno y coseno, con identidades", ()),
    "partes_una_vez": ("x*e^(3*x)", "partes una vez: polinomio de grado 1 por exponencial, seno o coseno", ()),
    "partes_dos_veces": ("x^2*cos(x)", "partes dos veces: polinomio de grado 2 o más por exponencial, seno o coseno", ("x*sen(x)",)),
    "partes_logaritmo": ("x^2*ln(x)", "partes: con logaritmo o función inversa", ()),
    "partes_ciclica": ("e^(2*x)*cos(x)", "partes cíclica: exponencial por seno o coseno", ("e^(2*x)*sen(x)",)),
    "fracciones_raices_distintas": ("(x+7)/(x^2-x-6)", "fracciones simples: raíces reales distintas", ()),
    "fracciones_raiz_multiple": ("(x+4)/(x*(x-2)^2)", "fracciones simples: raíz múltiple", ()),
    "fracciones_con_division": ("(x^3+x^2-3*x)/(x^2-x-2)", "fracciones simples: primero hay que dividir", ()),
    "fracciones_raices_complejas": ("1/(x^2+4*x+13)", "cociente sin raíces reales abajo: completar cuadrados y arco tangente", ()),
}


def habilitado(historial):
    """El ejemplo se habilita solo después de varias respuestas del asistente en esta conversación."""
    return sum(1 for c in historial if c.role == "model" and any(p.text and not p.thought for p in c.parts)) >= PISTAS_ANTES


def _integrales(textos):
    for t in textos:
        for m in re.finditer(r"∫([^∫]+?)\bd\s?x\b", _plano(t)):
            try:
                yield leer(m.group(1).strip(" *"))
            except Exception:
                continue


def _misma(f, texto):
    """Verdadero si son la misma integral, salvo una constante."""
    try:
        g = leer(texto)
        a, b = [complex((f / g).subs(x, v).evalf()) for v in (0.7, 1.9)]
        d = complex((f / g).subs(x, 2.6).evalf())
        return abs(a - b) < 1e-9 * (1 + abs(a)) and abs(a - d) < 1e-9 * (1 + abs(a))
    except Exception:
        return False


def entregar(codigo, textos):
    """Decide si se puede dar ese ejemplo: nunca uno que resuelva la integral del estudiante."""
    if codigo not in CATALOGO or not (CARPETA / f"{codigo}.pdf").is_file():
        return {"entregado": False, "detalle": "Ese ejemplo no existe. Elegí otro código de la lista."}
    integral, _, dentro = CATALOGO[codigo]
    propias = list(_integrales(textos))
    if any(_misma(f, g) for f in propias for g in (integral, *dentro)):
        return {"entregado": False, "detalle": "Ese ejemplo resolvería su ejercicio. Elegí otro código parecido; si no hay, mostrale en el chat solo el paso trabado con otra función."}
    return {"entregado": True, "codigo": codigo, "integral_del_ejemplo": integral,
            "detalle": "El botón para descargarlo ya aparece debajo de tu mensaje. No copies la resolución. Pedile que lo lea y vuelva a su ejercicio, con una sola pregunta sobre el paso que lo trababa."}


def entregado(contenidos):
    """Código del ejemplo que se dio durante el turno, o vacío."""
    for c in contenidos:
        for p in c.parts:
            r = p.function_response.response if p.function_response else {}
            if r.get("entregado"):
                return r["codigo"]
    return ""


REGLA = """

EJEMPLOS RESUELTOS EN PDF: ÚLTIMO RECURSO
""" 
TODAVIA_NO = REGLA + """Por ahora no hay ejemplos disponibles: primero van las pistas. No los menciones por tu cuenta y no resuelvas un ejercicio parecido. Si el estudiante lo pide, no se lo niegues: decile algo como "Primero intentémoslo juntos; si seguís trabado, te paso uno" y hacele una pregunta que lo ayude a dar el próximo paso.
"""
DISPONIBLE = REGLA + """Ya podés usarlos, pero solo cuando las pistas no alcanzaron. Mientras avance, seguí con preguntas y no los menciones.
- Está trabado si en el mismo paso ya recibió pistas, ya le explicaste la idea con un caso más simple y sigue sin saber cómo avanzar: dice "no sé", "no entiendo", "me perdí", o repite el mismo error.
- Si todavía no probaste con el caso más simple, hacelo antes de ofrecer el PDF.
- Si está trabado y no pidió un ejemplo, ofrecéselo: "¿Necesitás un ejemplo resuelto de uno parecido?". Que sea la única pregunta del mensaje y no lo entregues todavía.
- Si acepta el ofrecimiento, o si pide un ejemplo resuelto, llamá en ese momento a entregar_ejemplo con el código más parecido a su integral. Nunca digas que se lo mandás sin llamar a la función.
- Si lo rechaza, seguí con una pista distinta.
- Nunca lo uses para mostrarle el resultado de su ejercicio. No escribas la resolución del ejemplo en el chat.
- Después de entregarlo, pedile que haga el paso equivalente en el suyo. No entregues otro salvo que cambie el tipo de dificultad.
Códigos:
""" + "\n".join(f"- {c}: {d[1]}. Es ∫ {d[0]} dx" for c, d in CATALOGO.items()) + "\n"
