"""Muestra como fórmulas lo que se escribe con símbolos: x^2, e^(3x), raiz(x), 1/2.

Solo cambia la presentación: no simplifica ni corrige lo que escribió el estudiante.
Si no puede leer una parte, la deja como estaba.
"""
import re

FUNCIONES = {"sen": r"\operatorname{sen}", "sin": r"\operatorname{sen}", "cos": r"\cos", "tg": r"\operatorname{tg}",
             "tan": r"\operatorname{tg}", "sec": r"\sec", "cosec": r"\operatorname{cosec}", "cotg": r"\operatorname{cotg}",
             "ln": r"\ln", "log": r"\log", "exp": r"\exp", "arctg": r"\operatorname{arctg}", "arctan": r"\operatorname{arctg}",
             "arcsen": r"\operatorname{arcsen}", "arccos": r"\arccos", "raiz": "raiz", "raíz": "raiz", "sqrt": "raiz", "abs": "abs"}
LETRAS = set("xuvtwzkcnABCDIFf")
DIFERENCIALES = {"dx", "du", "dv", "dt", "dw", "dz"}
CAMBIOS = {"−": "-", "–": "-", "·": "*", "×": "*", "÷": "/", "²": "^2", "³": "^3", "√": "raiz", 
           "π": "pi", "**": "^"}
PIEZA = re.compile(r"\s+|\d+(?:[.,]\d+)?|[^\W\d_]+|.", re.S)
PEGADAS = re.compile(r"^([xuvt])(sen|sin|cos|tg|tan|ln|log|raiz|arctg|e|d[xuvt])$")


MEDIOS = {"½": r"\frac{1}{2}", "¼": r"\frac{1}{4}", "¾": r"\frac{3}{4}"}


class NoEsFormula(ValueError):
    pass


class _Lector:
    def __init__(self, piezas):
        self.p, self.i = piezas, 0

    def ver(self):
        return self.p[self.i] if self.i < len(self.p) else None

    def tomar(self):
        v = self.ver()
        if v is None:
            raise NoEsFormula
        self.i += 1
        return v

    def igualdad(self):
        s = self.suma()
        while self.ver() == "=":
            self.tomar()
            s += " = " + self.suma()
        return s

    def suma(self):
        s = self.producto()
        while self.ver() in ("+", "-"):
            s += f" {self.tomar()} " + self.producto()
        return s

    def producto(self, en_barras=False):
        partes = [self.signo()]
        while True:
            v = self.ver()
            if v == "/":
                self.tomar()
                partes[-1] = r"\frac{%s}{%s}" % (_sin_parentesis(partes[-1]), _sin_parentesis(self.signo()))
            elif v == "*":
                self.tomar()
                b = self.signo()
                partes.append((r"\cdot " if re.match(r"[\d-]|\\frac\{\d", b) and re.search(r"[\d}]$", partes[-1]) else "") + b)
            elif v is None or v in ("+", "-", "=", ")") or (v == "|" and self.barras):
                return _unir(partes)
            else:
                partes.append(self.potencia())

    barras = 0

    def signo(self):
        if self.ver() in ("+", "-"):
            return self.tomar() + self.signo()
        return self.potencia()

    def exponente(self):
        self.tomar()
        return "^{%s}" % _sin_parentesis(self.signo())

    def potencia(self):
        s = self.atomo()
        if self.ver() == "^":
            s = ("{%s}" % s if s.startswith("\\frac") else s) + self.exponente()
        return s

    def atomo(self):
        v = self.tomar()
        if v == "(":
            antes, self.barras = self.barras, 0
            s = self.igualdad()
            self.barras = antes
            if self.tomar() != ")":
                raise NoEsFormula
            return r"\left(%s\right)" % s
        if v == "|":
            self.barras += 1
            s = self.suma()
            self.barras -= 1
            if self.tomar() != "|":
                raise NoEsFormula
            return r"\left|%s\right|" % s
        if v == "∫":
            return r"\int"
        if v in MEDIOS:
            return MEDIOS[v]
        if v in FUNCIONES:
            f = FUNCIONES[v]
            exp = self.exponente() if self.ver() == "^" else ""
            a = self.potencia() if self.ver() != "(" else self.atomo()
            if re.fullmatch(r"\\left\([a-z]\\right\)", a) and self.ver() != "^":
                a = _sin_parentesis(a)  # ln(x) se muestra como ln x
            if f == "raiz":
                return r"\sqrt{%s}" % _sin_parentesis(a) + exp
            if f == "abs":
                return r"\left|%s\right|" % _sin_parentesis(a) + exp
            return f + exp + ("" if a.startswith(r"\left") else " ") + a
        if v == "pi":
            return r"\pi"
        if v[0].isdigit():
            return v.replace(",", "{,}")
        if v in LETRAS or v == "e" or v in DIFERENCIALES:
            return v
        raise NoEsFormula


def _es_fraccion(s):
    """Indica si todo el texto es una sola fracción."""
    nivel, cierres = 0, 0
    for i, c in enumerate(s):
        nivel += {"{": 1, "}": -1}.get(c, 0)
        if c == "}" and nivel == 0:
            cierres += 1
            if cierres == 2:
                return s.startswith(r"\frac{") and i == len(s) - 1
    return False


def _unir(partes):
    """Escribe el producto como en el papel: 3x, x cos x, (1/2) x sin paréntesis de más."""
    partes = [_sin_parentesis(p) if _es_fraccion(_sin_parentesis(p)) else p for p in partes]
    s = partes[0]
    for previa, p in zip(partes, partes[1:]):
        s += ("" if re.fullmatch(r"-?[\d.{},]+", previa) and p[0].isalpha() else " " if previa == r"\int" else r"\,") + p
    return s


def _sin_parentesis(s):
    """Quita los paréntesis de afuera: en una fracción o un exponente no hacen falta."""
    if not (s.startswith(r"\left(") and s.endswith(r"\right)")):
        return s
    nivel = 0
    for h in re.finditer(r"\\left\(|\\right\)", s):
        nivel += 1 if h.group() == r"\left(" else -1
        if nivel == 0 and h.end() < len(s):
            return s
    return s[6:-7]


def _tramo(piezas):
    """Convierte una lista de piezas matemáticas; devuelve None si no es una fórmula clara."""
    utiles = [p for p in piezas if not p.isspace()]
    seguro = any(p in ("^", "=", "/", "*", "∫") or p in FUNCIONES or p in MEDIOS for p in utiles)
    seguro = seguro or any(a[0].isdigit() and b in LETRAS for a, b in zip(utiles, utiles[1:]))  # 2I, 3x
    resta = any(p in "+-" for p in utiles[1:]) and any(p in LETRAS for p in utiles)
    if len(utiles) < 2 or not (seguro or resta):
        return None
    lector = _Lector(utiles)
    try:
        s = lector.igualdad()
    except (NoEsFormula, RecursionError):
        return None
    return s if lector.i == len(utiles) else None


def _es_matematica(p, siguiente):
    if p == "e":
        return siguiente == "^"
    return p[0].isdigit() or p in LETRAS or p in FUNCIONES or p in DIFERENCIALES or p == "pi" or p in "+-*/^=()|∫" or p in MEDIOS


def _finales(piezas, i, j):
    """Posibles finales del tramo, del más largo al más corto: solo donde cierran todos los paréntesis."""
    nivel, finales = 0, []
    for n in range(i, j if not piezas[i].isspace() else i):
        nivel += {"(": 1, ")": -1}.get(piezas[n], 0)
        if nivel < 0 or nivel > 20:
            break
        if nivel == 0 and not piezas[n].isspace():
            finales.append(n + 1)
    return finales[:-13:-1]


def _convertir(texto, escapar):
    for a, b in CAMBIOS.items():
        texto = texto.replace(a, b)
    piezas = []
    for p in PIEZA.findall(texto):
        h = PEGADAS.match(p)
        piezas += list(h.groups()) if h else [p.lower() if p.lower() in FUNCIONES else p]
    salida, i, n = [], 0, len(piezas)
    while i < n:
        j = i
        while j < n and "\n" not in piezas[j] and (
                piezas[j].isspace() or _es_matematica(piezas[j], piezas[j + 1] if j + 1 < n else None)):
            j += 1
        # Prueba el tramo más largo y lo va acortando hasta que se pueda leer.
        for fin in _finales(piezas, i, min(j, i + 150)):
            s = _tramo(piezas[i:fin])
            if s:
                salida.append(f"${s}$")
                i = fin
                break
        else:
            salida.append(escapar(piezas[i]))
            i += 1
    return "".join(salida)


def _escapar(p):
    return re.sub(r"([\\`*_{}\[\]()<>#+\-.!|~$:&])", r"\\\1", p)


def mensaje_estudiante(texto):
    """Texto del estudiante: convierte las fórmulas y deja el resto literal, sin formato."""
    lineas = []
    for linea in texto[:1500].split("\n"):
        trozos = re.split(r"(\$[^$]+\$)", linea.strip())
        lineas.append("".join(t if k % 2 else _convertir(t, _escapar) for k, t in enumerate(trozos)))
    return "  \n".join(lineas)


def mensaje_asistente(texto, terminado=True):
    """Texto del asistente: respeta su LaTeX y convierte lo que haya quedado escrito con símbolos."""
    texto = re.sub(r"\\\((.+?)\\\)", r"$\1$", texto, flags=re.S)
    texto = re.sub(r"\\\[(.+?)\\\]", r"$$\1$$", texto, flags=re.S)
    trozos = re.split(r"(\$\$.+?\$\$|\$[^$]+\$)", texto, flags=re.S)
    if "$" in trozos[-1]:  # fórmula a medio escribir: se muestra cuando esté completa
        trozos[-1] = trozos[-1][:trozos[-1].index("$")] if not terminado else trozos[-1]
    salida = []
    for k, t in enumerate(trozos):
        if k % 2 or "$" in t or "\\" in t:
            salida.append(t)
        else:  # las negritas y viñetas de Markdown no se tocan
            salida.append("".join(b if re.fullmatch(r"\*\*|(?:^|\n)\s*[-*+] ", b) else _convertir(b, str)
                                  for b in re.split(r"(\*\*|(?:^|\n)\s*[-*+] )", t)))
    return "".join(salida)


def en_grande(texto):
    """Muestra las fracciones y las integrales en tamaño normal, no reducidas al alto del renglón."""
    return re.sub(r"(?<![\\$])\$(?!\$)([^$]+)\$", r"$\\displaystyle \1$", texto)
