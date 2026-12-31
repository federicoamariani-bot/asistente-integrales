"""Conversación con Gemini: arma el pedido, usa el verificador y devuelve solo el mensaje final."""
from pathlib import Path

from google import genai
from google.genai import errors, types

from analisis import MUESTRA
from ejemplos import CATALOGO, DISPONIBLE, TODAVIA_NO, entregar, habilitado
from verificador import comparar, con_signo_integral, fue_escrito, usa_sus_valores, verificar

INSTRUCCIONES = Path(__file__).with_name("instrucciones.txt").read_text(encoding="utf-8") + """

FORMATO Y HERRAMIENTA DE ESTA PÁGINA
- Escribí toda fórmula en LaTeX entre signos $, por ejemplo $\\int x^2\\,dx$. Usá \\operatorname{sen} para el seno. También las cortas: $u$, $dv$, $x^2$, $2I$. Nunca escribas x^2, e^(2x), sqrt() ni * fuera de los signos $.
- Cuando el estudiante muestre un resultado final, usá la función verificar_resultado antes de opinar. Si hay una foto, primero esperá que confirme la transcripción.
- Escribí un solo signo de pregunta por mensaje. Si tenés dos preguntas, elegí la más útil.
- Antes de decir que un paso intermedio está bien, comprobalo con los valores exactos que escribió el estudiante, aunque creas que están mal:
  - factorización: comparar_paso con el denominador original y el factorizado;
  - valores de A, B, C: comparar_paso con la fracción original y la suma de fracciones armada con SUS números. Si A = 3 y B = -2, se escribe 3/(x-2) + (-2)/(x+1);
  - du: comparar_paso con la derivada de u y lo que escribió; v: verificar_resultado con dv como integrando y v como resultado (si solo falta la constante, está bien).
  - fórmula de partes o de sustitución ya reemplazada, con una integral que queda: verificar_resultado con la integral que está resolviendo y el paso completo, incluida la parte "∫ ... dx".
- Si el estudiante escribe un resultado, no digas que es correcto sin una respuesta "correcto" o "paso_correcto" de la función en este mismo turno.
- Nunca le pases a una función un valor corregido por vos. Si un paso da incorrecto, decí qué parte revisar sin dar el valor correcto. No avances al paso siguiente.
- Confiá en lo que devuelva la función. No la menciones ni copies sus datos. Si no pudo leer o comprobar la expresión, reescribila una vez; si sigue fallando, revisá vos y avisá que no pudiste comprobarlo del todo.
- Si la función trae "ubicacion_del_error", es confiable: usala para decir qué tipo de error es y dónde mirar, con tus palabras y sin dar la corrección.
- Ante un error está prohibido mandar a derivar: no escribas "derivá", "si derivás tu resultado" ni "¿qué obtenés al derivar?". En su lugar, preguntá por la regla, la propiedad, el signo o el paso donde está el error. Ejemplo con función interna: "Usaste la regla de la potencia como si adentro hubiera solo x. ¿Qué podés hacer con ese cuadrado antes de integrar?". Ejemplo con coeficiente: "Falta tener en cuenta el número que acompaña a la x. ¿Cómo es la integral de sen(ax)?"
"""

REGLA_FOTO = """

EL ÚLTIMO MENSAJE TRAE UNA FOTO
Respondé únicamente con la transcripción de lo que se ve y una pregunta para confirmarla: "¿Es esta la integral?" o, si hay una resolución, "¿Lo leí bien?". No digas si está bien o mal, no des pistas y no pidas derivar.
"""

HERRAMIENTA = types.Tool(function_declarations=[types.FunctionDeclaration(
    name="verificar_resultado",
    description="Deriva el resultado que escribió el estudiante e informa si coincide con el integrando.",
    parameters_json_schema={
        "type": "object",
        "properties": {
            "integrando": {"type": "string", "description": "Solo la función a integrar, sin el signo integral ni dx. Ejemplo: x^2*cos(x)"},
            "resultado": {"type": "string", "description": "El resultado tal como lo escribió el estudiante, sin corregirlo. Ejemplo: -cos(3*x)+k. Si queda una integral sin resolver, incluila con el signo ∫ y dx: x*sen(x) - ∫ sen(x) dx"},
        },
        "required": ["integrando", "resultado"],
    },
), types.FunctionDeclaration(
    name="comparar_paso",
    description="Informa si dos expresiones en x son iguales. Sirve para comprobar un paso intermedio del estudiante: factorización, fracciones simples con sus valores de A y B, o du.",
    parameters_json_schema={
        "type": "object",
        "properties": {
            "original": {"type": "string", "description": "La expresión de partida. Ejemplo: (5*x-1)/(x^2-x-2)"},
            "escrito_por_estudiante": {"type": "string", "description": "Lo que escribió el estudiante, con sus números exactos y sin corregir. Ejemplo: 3/(x-2)+(-2)/(x+1)"},
        },
        "required": ["original", "escrito_por_estudiante"],
    },
)])


VERIFICADORES = ["verificar_resultado", "comparar_paso"]
HERRAMIENTA_CON_EJEMPLOS = types.Tool(function_declarations=[*HERRAMIENTA.function_declarations, types.FunctionDeclaration(
    name="entregar_ejemplo",
    description="Le da al estudiante un PDF con un ejercicio parecido ya resuelto. Usar solo si lo pidió o aceptó el ofrecimiento.",
    parameters_json_schema={
        "type": "object",
        "properties": {"codigo": {"type": "string", "enum": list(CATALOGO), "description": "El ejemplo más parecido a la integral del estudiante."}},
        "required": ["codigo"],
    },
)])


def ejecutar(nombre, datos, mensaje=None):
    """Hace la comprobación. Si se indica el mensaje, exige que lo comprobado sea lo que escribió el estudiante."""
    if nombre == "verificar_resultado":
        a, b, funcion = datos.get("integrando", ""), datos.get("resultado", ""), verificar
    elif nombre == "comparar_paso":
        a, b, funcion = datos.get("original", ""), datos.get("escrito_por_estudiante", ""), comparar
    else:
        return {"estado": "función desconocida"}
    b = con_signo_integral(str(b))
    if funcion is comparar and "∫" in b:  # un paso con una integral pendiente se comprueba derivando
        if "∫" in con_signo_integral(str(a)):
            return {"estado": "no_se_pudo_leer", "detalle": "Usá verificar_resultado, con la integral original y el paso completo del estudiante."}
        funcion = verificar
    if mensaje is not None and not fue_escrito(str(b), mensaje) and not (
            nombre == "comparar_paso" and usa_sus_valores(str(b), mensaje)):
        return {"estado": "no_coincide_con_lo_escrito", "detalle": "Eso no es lo que escribió el estudiante. "
                "Copiá su expresión del último mensaje con los mismos signos y números, aunque esté mal. Si no hay una fórmula completa, "
                "no digas que está bien: pedile que la escriba entera."}
    return {**funcion(str(a), str(b)), "se_comprobo": str(b)[:300]}


def crear_cliente(clave):
    return genai.Client(api_key=clave, http_options=types.HttpOptions(timeout=25_000))


def mensaje_usuario(texto, foto=None):
    partes = []
    if foto:
        partes.append(types.Part.from_bytes(data=foto, mime_type="image/jpeg"))
    partes.append(types.Part.from_text(text=texto or "Te mando la foto de una integral."))
    return types.Content(role="user", parts=partes)


def responder(cliente, modelo, razonamiento, historial):
    """Entrega el texto de a poco y agrega al historial lo que respondió el modelo."""
    con_foto = any(p.inline_data for p in historial[-1].parts)
    escrito = " ".join(p.text or "" for p in historial[-1].parts)
    if any(p.inline_data for c in historial[-3:-1] for p in c.parts):
        escrito = None  # está confirmando una foto: la fórmula no figura en su mensaje
    ejemplos = habilitado(historial)
    textos = [p.text for c in historial for p in c.parts if p.text and not p.thought]
    config = types.GenerateContentConfig(
        system_instruction=INSTRUCCIONES + (REGLA_FOTO if con_foto else DISPONIBLE if ejemplos else TODAVIA_NO),
        tools=None if con_foto else [HERRAMIENTA_CON_EJEMPLOS if ejemplos else HERRAMIENTA],  # sin verificador hasta que confirme la foto
        thinking_config=types.ThinkingConfig(thinking_level=razonamiento, include_thoughts=False),
        max_output_tokens=4000,
    )
    # Si muestra un resultado, la primera vuelta tiene que ser una comprobación: no puede opinar sin ella.
    hubo_integral = any("∫" in (p.text or "") or "\\int" in (p.text or "") for c in historial for p in c.parts)
    obligar = bool(escrito) and not con_foto and hubo_integral and MUESTRA.search(escrito) and "x" in escrito.lower()
    for vuelta in range(4):
        config.tool_config = types.ToolConfig(function_calling_config=types.FunctionCallingConfig(mode="ANY", allowed_function_names=VERIFICADORES)) if obligar and vuelta == 0 else None
        partes = []
        for trozo in cliente.models.generate_content_stream(model=modelo, contents=historial, config=config):
            contenido = trozo.candidates[0].content if trozo.candidates else None
            for parte in (contenido.parts if contenido and contenido.parts else []):
                partes.append(parte)
                if parte.text and not parte.thought:  # el razonamiento nunca se muestra
                    yield parte.text
        if not partes:
            return
        historial.append(types.Content(role="model", parts=partes))
        llamadas = [p.function_call for p in partes if p.function_call]
        if not llamadas:
            return
        historial.append(types.Content(role="user", parts=[
            types.Part(function_response=types.FunctionResponse(
                id=c.id, name=c.name,
                response=entregar((c.args or {}).get("codigo", ""), textos) if c.name == "entregar_ejemplo" and ejemplos else ejecutar(c.name, c.args or {}, escrito)))
            for c in llamadas]))


def responder_con_respaldo(cliente, modelos, razonamiento, historial, usado=None):
    """Prueba los modelos en orden: pasa al siguiente si uno está saturado o llegó a su límite."""
    for i, modelo in enumerate(modelos):
        copia, escribio = list(historial), False
        try:
            for trozo in responder(cliente, modelo, razonamiento, copia):
                escribio = True
                yield trozo
        except Exception as error:
            tardo = "Timeout" in type(error).__name__
            saturado = isinstance(error, errors.APIError) and error.code in (404, 429, 500, 503, 504)
            if escribio or i == len(modelos) - 1 or not (tardo or saturado):
                raise
            continue
        historial[:] = copia
        if usado is not None:
            usado.append(modelo)
        return
