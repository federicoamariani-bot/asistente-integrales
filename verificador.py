"""Comprueba una integral derivando el resultado, sin usar inteligencia artificial.

Las expresiones se leen con una lista cerrada de operaciones permitidas:
nunca se ejecuta como código lo que escribe el estudiante o el modelo.
"""
import ast
import re

import sympy as sp

x = sp.Symbol("x", real=True)
NOMBRES = {"x": x, "e": sp.E, "pi": sp.pi, "k": sp.Symbol("k"), "c": sp.Symbol("k")}
FUNCIONES = {
    "sen": sp.sin, "sin": sp.sin, "cos": sp.cos, "tg": sp.tan, "tan": sp.tan,
    "sec": sp.sec, "cosec": sp.csc, "csc": sp.csc, "cotg": sp.cot, "cot": sp.cot,
    "ln": sp.log, "log": sp.log, "exp": sp.exp, "raiz": sp.sqrt, "sqrt": sp.sqrt,
    "arctg": sp.atan, "arctan": sp.atan, "atan": sp.atan, "arcsen": sp.asin,
    "arcsin": sp.asin, "asin": sp.asin, "arccos": sp.acos, "acos": sp.acos, "abs": sp.Abs,
}
SIMBOLOS = {"−": "-", "–": "-", "·": "*", "×": "*", "÷": "/", "²": "^2", "³": "^3",
            "√": "raiz", "π": "pi", "[": "(", "]": ")", "{": "(", "}": ")"}
PUNTOS = [-7.31, -2.43, -0.67, 0.29, 0.71, 1.37, 2.19, 3.61, 5.83]


PENDIENTES = {n: sp.Symbol(n) for n in ("inta", "intb", "intc")}  # integrales que el estudiante dejó sin resolver
NOMBRES.update(PENDIENTES)


class ExpresionInvalida(ValueError):
    pass


def _normalizar(texto):
    if not texto or len(texto) > 300:
        raise ExpresionInvalida("La expresión está vacía o es demasiado larga.")
    for a, b in SIMBOLOS.items():
        texto = texto.replace(a, b)
    texto = re.sub(r"\|([^|]+)\|", r"(abs(\1))", texto).replace("**", "^")
    piezas = re.findall(r"\d+(?:\.\d+)?|[A-Za-z]+|[-+*/^()]|\S", texto)
    salida, previa = [], None
    for p in piezas:
        if p[0].isalpha():
            p = p.lower()
            if p not in NOMBRES and p not in FUNCIONES:
                raise ExpresionInvalida(f"No reconozco «{p}».")
        elif not (p[0].isdigit() or p in "+-*/^()"):
            raise ExpresionInvalida(f"No reconozco «{p}».")
        cierra = previa is not None and (previa == ")" or previa[0].isdigit() or previa in NOMBRES)
        if cierra and (p == "(" or p[0].isalnum()):
            salida.append("*")  # multiplicación sin escribir: 3x, x cos(x)
        salida.append(p)
        previa = p
    return "".join("**" if p == "^" else p for p in salida)


def _construir(n):
    if isinstance(n, ast.Constant) and type(n.value) in (int, float):
        return sp.Rational(str(n.value))
    if isinstance(n, ast.Name) and n.id in NOMBRES:
        return NOMBRES[n.id]
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.UAdd, ast.USub)):
        v = _construir(n.operand)
        return -v if isinstance(n.op, ast.USub) else v
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in FUNCIONES \
            and len(n.args) == 1 and not n.keywords:
        return FUNCIONES[n.func.id](_construir(n.args[0]))
    if isinstance(n, ast.BinOp):
        a, b = _construir(n.left), _construir(n.right)
        if isinstance(n.op, ast.Add):
            return a + b
        if isinstance(n.op, ast.Sub):
            return a - b
        if isinstance(n.op, ast.Mult):
            return a * b
        if isinstance(n.op, ast.Div):
            if b == 0:
                raise ExpresionInvalida("Hay una división por cero.")
            return a / b
        if isinstance(n.op, ast.Pow):
            if b.is_number and abs(b) > 20:
                raise ExpresionInvalida("El exponente es demasiado grande.")
            return a ** b
    raise ExpresionInvalida("No pude leer la expresión.")


def leer(texto):
    try:
        return _construir(ast.parse(_normalizar(texto), mode="eval").body)
    except ExpresionInvalida:
        raise
    except Exception as error:
        raise ExpresionInvalida("No pude leer la expresión.") from error


def con_signo_integral(texto):
    """Pasa int(h, dx) o integral(h, x) a la escritura ∫ h dx."""
    for _ in PENDIENTES:
        m = re.search(r"\b(?:int|integral|integrate)\s*\(", texto, re.I)
        if not m:
            break
        nivel, coma = 1, None
        for i in range(m.end(), len(texto)):
            nivel += {"(": 1, ")": -1}.get(texto[i], 0)
            if texto[i] == "," and nivel == 1:
                coma = i
            if nivel == 0:
                break
        if nivel or coma is None or texto[coma + 1:i].strip().lower() not in ("x", "dx"):
            break
        texto = f"{texto[:m.start()]}∫ {texto[m.end():coma].strip()} dx{texto[i + 1:]}"
    return texto


def _separar_integrales(texto):
    """Cambia cada «∫ h dx» por un nombre y devuelve también las funciones h que quedan por integrar."""
    funciones = {}

    def cambiar(m):
        if len(funciones) == len(PENDIENTES):
            raise ExpresionInvalida("Hay demasiadas integrales.")
        nombre = list(PENDIENTES)[len(funciones)]
        funciones[PENDIENTES[nombre]] = leer(m.group(1))
        return f"({nombre})"
    return re.sub(r"∫([^∫]+?)\*?\s*(?<![a-zA-Z])d\s?x\b", cambiar, str(texto)), funciones


def verificar(integrando, resultado):
    """Devuelve si la derivada del resultado coincide con el integrando.

    También acepta un paso con integrales sin resolver, como x^2/2*ln(x) - ∫ x/2 dx."""
    try:
        resultado, pendientes = _separar_integrales(resultado)
        f, F = leer(integrando), leer(resultado)
        k = NOMBRES["k"]
        if f.has(k):
            raise ExpresionInvalida("El integrando no puede tener la constante k.")
        falta_k = not F.has(k)
        d = sp.diff(F, x)
        for simbolo, h in pendientes.items():
            coeficiente = sp.diff(F, simbolo)
            if coeficiente.free_symbols:
                raise ExpresionInvalida("Una integral está multiplicada por algo que depende de x.")
            d = d + coeficiente * h
        pares = []
        for p in PUNTOS:
            a, b = (complex(sp.N(g.subs({x: p, k: 1}))) for g in (d, f))
            if all(abs(v) < 1e12 for v in (a, b)):  # descarta infinitos y NaN
                pares.append((a, b))
        # Se compara donde la función existe en los reales: con ln(x), ln|x| también es correcto.
        reales = [(a, b) for a, b in pares if abs(b.imag) < 1e-12]
        pares = reales if len(reales) >= 3 else pares
    except ExpresionInvalida as error:
        return {"estado": "no_se_pudo_leer", "detalle": str(error)}
    except Exception:
        return {"estado": "no_se_pudo_comprobar"}
    if len(pares) < 3:
        return {"estado": "no_se_pudo_comprobar"}
    if all(abs(a - b) <= 1e-8 * max(1, abs(b)) for a, b in pares):
        if pendientes:
            return {"estado": "paso_correcto", "detalle": "El paso está bien, pero todavía queda una integral por resolver."}
        return {"estado": "correcto", "falta_constante_k": falta_k}
    if pendientes:
        return {"estado": "incorrecto", "detalle": "Es un paso con una integral por resolver. Hay un error en u·v, en el signo o en la integral que queda."}
    r = {"estado": "incorrecto", "falta_constante_k": falta_k}
    cocientes = [a / b for a, b in pares if abs(b) > 1e-9]
    if len(cocientes) >= 3 and abs(cocientes[0]) > 1e-9 and all(
            abs(c - cocientes[0]) < 1e-8 * max(1, abs(cocientes[0])) for c in cocientes):
        c = cocientes[0]
        r["ubicacion_del_error"] = ("El signo de todo el resultado está al revés." if abs(c + 1) < 1e-8 else
                                    "La función está bien, pero está mal el coeficiente que multiplica a todo el resultado.")
    else:
        lugar = ubicar_error(f, F)
        if lugar:
            r["ubicacion_del_error"] = lugar
    return r


def _legible(expresion):
    """Escribe la expresión con la notación del curso: ln|x+1| en lugar de log(Abs(x + 1))."""
    t = str(expresion).replace("**", "^").replace("log(", "ln(").replace("sin(", "sen(").replace("atan(", "arctg(").replace("tan(", "tg(")
    return re.sub(r"exp\(([^()]*)\)", r"e^(\1)", re.sub(r"ln\(Abs\(([^()]*)\)\)", r"ln|\1|", t))


def _constante(expresion, puntos=PUNTOS):
    """Si la expresión vale siempre lo mismo, devuelve ese número; si no, None."""
    valores = []
    for p in puntos:
        v = complex(sp.N(expresion.subs({x: p, NOMBRES["k"]: 1})))
        if abs(v) < 1e12:
            valores.append(v)
    if len(valores) >= 3 and all(abs(v - valores[0]) < 1e-8 * max(1, abs(valores[0])) for v in valores):
        return valores[0]
    return None


def ubicar_error(f, F):
    """Busca un único término cuyo signo o coeficiente explique el error, o una función interna no tenida en cuenta."""
    try:
        puntos = [p for p in PUNTOS if abs(complex(sp.N(f.subs(x, p))).imag) < 1e-12]  # donde la función existe
        for forma in dict.fromkeys((F, sp.expand(F))):
            terminos = [t for t in sp.Add.make_args(forma) if t.has(x)]
            if len(terminos) < 2:
                continue
            for t in terminos:
                resto = sp.diff(forma - t, x)
                c = _constante((f - resto) / sp.diff(t, x), puntos)
                if c is None:
                    continue
                if abs(c) < 1e-8:
                    return f"El término {_legible(t)} está de más."
                que = "el signo" if abs(c + 1) < 1e-8 else "el coeficiente y el signo" if c.real < 0 else "el coeficiente"
                return f"Lo demás está bien; está mal {que} del término {_legible(t)}."
        cociente = sp.diff(F, x) / f
        for g in sp.preorder_traversal(F):
            if g != F and g.args and g.has(x) and sp.diff(g, x).has(x) and _constante(cociente / sp.diff(g, x), puntos) is not None:
                return f"Se integró como si {_legible(g)} fuera solo x: no se tuvo en cuenta la función interna."
    except Exception:
        pass
    return ""


def comparar(expresion, escrito):
    """Devuelve si dos expresiones en x valen lo mismo. Sirve para los pasos intermedios."""
    try:
        f, g = leer(expresion), leer(escrito)
        pares = []
        for p in PUNTOS:
            a, b = (complex(sp.N(h.subs({x: p, NOMBRES["k"]: 1}))) for h in (f, g))
            if all(abs(v) < 1e12 for v in (a, b)):
                pares.append((a, b))
    except ExpresionInvalida as error:
        return {"estado": "no_se_pudo_leer", "detalle": str(error)}
    except Exception:
        return {"estado": "no_se_pudo_comprobar"}
    if len(pares) < 3:
        return {"estado": "no_se_pudo_comprobar"}
    iguales = all(abs(a - b) <= 1e-8 * max(1, abs(b)) for a, b in pares)
    return {"estado": "correcto" if iguales else "incorrecto"}


def _simple(texto):
    """Unifica la escritura para comparar textos: símbolos, sen/sin, LaTeX básico."""
    t = texto.lower().replace("\\int", "∫").replace("\\,", " ").replace("\\cdot", "*").replace("\\left", "").replace("\\right", "")
    t = re.sub(r"\\(?:operatorname|text|mathrm)\{(\w+)\}", r"\1", t)
    for _ in range(3):
        t = re.sub(r"\\d?frac\{([^{}]*)\}\{([^{}]*)\}", r"(\1)/(\2)", t)
    t = re.sub(r"\bexp\s*\(", "e^(", t.replace("\\", "").replace("**", "^"))
    for a, b in SIMBOLOS.items():
        t = t.replace(a, b)
    for a, b in (("sin", "sen"), ("sqrt", "raiz"), ("arctan", "arctg"), ("atan", "arctg"), ("tan", "tg"), ("abs", "")):
        t = t.replace(a, b)
    return t


def fue_escrito(expresion, mensaje):
    """Indica si la expresión figura en el mensaje del estudiante, sin cambios de signos ni de números."""
    quitar = r"[\s*()|$]"
    e = re.sub(quitar, "", _simple(expresion))
    e = re.sub(r"\+[kc]$", "", e)
    if not e:
        return False
    medio = quitar + "*"
    patron = medio.join(re.escape(c) for c in e)
    m = _simple(mensaje)
    for h in re.finditer(patron, m):
        previo = re.sub(quitar, "", m[:h.start()])[-1:]
        pegado = m[h.start() - 1:h.start()]
        resto = re.sub(r"^" + medio, "", m[h.end():])
        constante = re.match(r"\+" + medio + r"[kc]\b", resto)
        if previo in tuple("+-/^") or (pegado and pegado.isalnum()) or (resto[:1] in tuple("+-/^") and not constante):
            continue
        if m[h.end():h.end() + 1].isalnum():
            continue
        return True
    return False


def usa_sus_valores(expresion, mensaje):
    """Para fracciones simples: los valores de A, B, C del mensaje tienen que estar en la expresión."""
    valores = [sp.Rational(v.replace(" ", "")) for v in re.findall(
        r"\b[A-D]\s*(?:=|es|me da|da)\s*(-?\s*\d+(?:\s*/\s*\d+)?)", mensaje.replace("−", "-"))]
    if not valores:
        return False
    try:
        coeficientes = []
        for termino in sp.Add.make_args(leer(expresion)):
            n, d = sp.fraction(sp.together(termino))
            coeficientes += [c / sp.Poly(d, x).LC() for c in sp.Poly(n, x).all_coeffs()]
    except Exception:
        return False
    return all(v in coeficientes for v in valores)
