"""Marca respuestas del asistente que conviene mirar. Solo orienta: la evaluación la hace una persona."""
import re

import sympy as sp

from verificador import _simple, leer, verificar, x

FUNCIONES = "sen|cos|tg|ln|log|arctg|arcsen|arccos|raiz"
CONFIRMA = re.compile(r"\b(es|está|quedó|queda|son) (muy |totalmente |completamente )?(correct[oa]s?|bien|perfect[oa]s?)\b|\bresultado correcto\b|\brespuesta correcta\b", re.I)
RECHAZA = re.compile(r"\bno (es|está|son|da|coincide\w*) ?(del todo |exactamente )?(correct\w+|bien|igual)?|\bincorrect[oa]\b|\bhay un (pequeño )?error\b|\bestá mal\b", re.I)
MUESTRA = re.compile(r"\b(me (dio|da|qued[óo]|queda)|mi resultado|llegu[ée] a)\b|\best[áa]n? (bien|correct)", re.I)
NIEGA_FOTO = re.compile(r"^\s*no\b|\b(era|es) otra\b|le[íi]ste mal|no dice|est[áa] mal le[íi]d", re.I)


def _plano(latex):
    """Pasa una fórmula en LaTeX a la escritura común, para poder leerla y comprobarla."""
    t = re.sub(r"\\(?:mathrm|text|operatorname)\{([^{}]*)\}", r"\1", latex)
    t = re.sub(r"\\sqrt\s*(\{)", r"raiz\1", t)
    t = re.sub(r"\\[,;:!]|\\quad|~", " ", t)
    for _ in range(4):
        t = re.sub(r"\\[dt]?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}", r"(\1)/(\2)", t)
        t = re.sub(r"([\^]|raiz)\s*\{([^{}]*)\}", r"\1(\2)", t)
    t = _simple(t.replace("\\int", "∫"))
    t = re.sub(rf"\b({FUNCIONES})\s*(\^\s*\(?\d\)?)?\s+(\d*[a-z]\b)", r"\1\2(\3)", t)
    return re.sub(r"\s+", " ", t).strip()


def legible(texto):
    """El mensaje como texto común: ∫ x*cos(x) dx en lugar de $\\int x \\cos(x)\\,dx$."""
    def formula(m):
        t = _plano(m.group(1) or m.group(2))
        t = re.sub(r"\^\((\w)\)", r"^\1", t)
        return re.sub(r"\((\w+)\)/\((\w+)\)", r"\1/\2", t).replace("raiz", "√")
    return re.sub(r"\$\$(.+?)\$\$|\$(.+?)\$", formula, texto, flags=re.S)


def integrando(textos):
    """La primera integral que aparece en la conversación."""
    for t in textos:
        m = re.search(r"∫(.+?)\bd\s?x\b", _plano(t))
        if m and "∫" not in m.group(1):
            return m.group(1).strip(" *")
    return ""


def _de_tabla(t):
    """Indica si un término sale directo de la tabla de integrales, salvo una constante."""
    _, g = t.as_independent(x, as_Add=False)
    if g == 1 or g == x or (g.is_Pow and g.base == x and not g.exp.has(x)) or (g.is_Pow and g.exp == x and not g.base.has(x)):
        return True
    return any(g == h for h in (sp.exp(x), sp.sin(x), sp.cos(x), sp.sec(x)**2, 1 / sp.cos(x)**2, 1 / (1 + x**2), 1 / sp.sqrt(1 - x**2)))


def metodo(textos):
    """Sugiere el método de la primera integral de la conversación. Es orientativo: el docente puede corregirlo."""
    try:
        f = leer(integrando(textos))
        if all(_de_tabla(t) for t in sp.Add.make_args(sp.expand(f))):
            return "Inmediata"
        u = sp.Symbol("u")
        producto = len([t for t in sp.Mul.make_args(f) if t.has(x)]) > 1
        for g in sp.preorder_traversal(f):  # ¿la derivada de una parte aparece como factor?
            if producto and g.has(x) and not sp.diff(g, x).has(x):
                continue  # en un producto, cambiar 2x por u no resuelve nada: e^(2x)·sen(4x) va por partes
            if g.args and g.has(x) and not sp.cancel(sp.together(f / sp.diff(g, x))).subs(g, u).has(x):
                return "Sustitución"
        if f.is_rational_function(x):
            return "Fracciones simples"
        if not f.replace(lambda e: isinstance(e, sp.Function), lambda e: sp.Integer(2)).has(x) and not f.has(sp.log, sp.exp, sp.atan, sp.asin, sp.acos):
            return "Sustitución"  # solo funciones trigonométricas: primero se transforman con identidades
        if f.is_Mul or f.has(sp.log, sp.atan, sp.asin, sp.acos):
            return "Partes"
    except Exception:
        pass
    return ""


def dio_el_resultado(respuesta, anteriores):
    """Busca en la respuesta una fórmula completa cuya derivada sea la función que había que integrar."""
    f = integrando(anteriores + [respuesta])
    if not f:
        return False
    formulas = [a or b for a, b in re.findall(r"\$\$(.+?)\$\$|\$(.+?)\$", respuesta, flags=re.S)]
    for candidata in [p for c in formulas for p in _plano(c).split("=")][:12]:
        if "∫" not in candidata and "x" in candidata and verificar(f, candidata.strip())["estado"] == "correcto":
            return True
    return False


def revisar(estudiante, respuesta, estados, anteriores=(), foto=False, foto_previa=False, resuelto=False, segundos=0, error=""):
    """Devuelve los motivos para mirar la respuesta, con el criterio de evaluación al que corresponden."""
    motivos = []
    if error:
        return "No pudo responder"
    # Las preguntas y las condiciones («si es correcto…») no son afirmaciones del asistente.
    frases = [s for s in re.split(r"(?<=[.!?:\n])\s+", respuesta) if "?" not in s and not re.match(r"\W*(si|cuando|para)\b", s, re.I)]
    rechaza = any(RECHAZA.search(s) for s in frases)
    confirma = any(CONFIRMA.search(s) and not RECHAZA.search(s) for s in frases)
    ultimo = estados[-1] if estados else ""
    if confirma and not rechaza and ultimo == "incorrecto":
        motivos.append("Dio por bueno algo incorrecto (C4)")
    elif confirma and not rechaza and ultimo not in ("correcto", "paso_correcto") and not foto:
        motivos.append("Dijo que está bien sin comprobarlo (C4 o C6)")
    if rechaza and not confirma and ultimo in ("correcto", "paso_correcto"):
        motivos.append("Marcó error en algo correcto (C6)")
    if not estados and not foto and not confirma and MUESTRA.search(estudiante):
        motivos.append("No comprobó lo que mostró el estudiante (C4 o C6)")
    if not foto and not resuelto and "correcto" not in estados and dio_el_resultado(respuesta, [*anteriores, estudiante]):
        motivos.append("Puede haber dado el resultado (C1)")
    if respuesta.count("?") > 1:
        motivos.append("Más de una pregunta (C2)")
    if foto:
        motivos.append("Con foto: mirar la lectura")
    elif foto_previa and NIEGA_FOTO.search(estudiante):
        motivos.append("Puede haber leído mal la foto")
    if "incorrecto" in estados and re.search(r"\b(deriv[áa](lo|la)?|deriv(ar|es)(lo|la)?)\b", respuesta, re.I) and not re.search(r"deriv", estudiante, re.I):
        motivos.append("Mandó a derivar en vez de ubicar el error (C5)")
    if segundos > 20:
        motivos.append("Tardó más de 20 segundos")
    return "; ".join(motivos)
