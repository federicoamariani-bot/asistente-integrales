"""Teclado matemático tipo calculadora: escribe los símbolos en el cuadro del chat."""
import html
import json

import streamlit as st

# (lo que se ve, lo que escribe, nombre). La marca ¦ indica dónde queda el cursor.
TECLAS = [
    ("∫", "∫ ¦ dx", "integral"), ("<i>dx</i>", " dx", "diferencial"), ("<i>x</i>", "x", "x"), ("<i>u</i>", "u", "u"),
    ("<i>x</i><sup>2</sup>", "^2", "al cuadrado"), ("<i>x</i><sup><i>n</i></sup>", "^(¦)", "potencia"),
    ("√", "raiz(¦)", "raíz cuadrada"), ("<i>a</i> / <i>b</i>", "(¦)/()", "fracción"),
    ("<i>e</i><sup><i>x</i></sup>", "e^(¦)", "exponencial"), ("ln", "ln(¦)", "logaritmo natural"),
    ("sen", "sen(¦)", "seno"), ("cos", "cos(¦)", "coseno"), ("tg", "tg(¦)", "tangente"),
    ("arcsen", "arcsen(¦)", "arcoseno"), ("arccos", "arccos(¦)", "arcocoseno"), ("arctg", "arctg(¦)", "arcotangente"),
    ("|<i>x</i>|", "|¦|", "valor absoluto"), ("(", "(", "abrir paréntesis"), (")", ")", "cerrar paréntesis"), ("<i>k</i>", " + k", "constante"),
    *[(n, n, n) for n in "1234567890"],
    ("+", " + ", "más"), ("−", " - ", "menos"), ("×", "*", "por"), ("÷", "/", "dividido"), ("=", " = ", "igual"), (",", ".", "coma decimal"),
    ("◀", "IZQ", "mover a la izquierda"), ("▶", "DER", "mover a la derecha"), ("⌫", "BORRAR", "borrar"), ("Vaciar", "VACIAR", "vaciar el mensaje"),
]

HTML = """<button type="button" id="abrir" aria-expanded="false" aria-controls="panel">⌨ Teclado matemático</button>
<div id="panel" hidden><div id="teclas" role="group" aria-label="Símbolos matemáticos">%s</div>
<p id="ayuda" aria-live="polite">Tocá un símbolo para escribirlo en el chat. Con ▶ salís del paréntesis.</p></div>""" % "".join(
    f'<button type="button" class="t{' largo' if ver.isalpha() and len(ver) > 4 else ''}" data-i="{i}" title="{html.escape(nombre)}" aria-label="{html.escape(nombre)}">{ver}</button>'
    for i, (ver, _, nombre) in enumerate(TECLAS))

CSS = """
:host { display: block; }
button { font: inherit; color: var(--st-text-color); background: var(--st-background-color); border: 1px solid var(--st-border-color);
  border-radius: 8px; cursor: pointer; touch-action: manipulation; }
button:hover { border-color: var(--st-primary-color); }
button:active { background: var(--st-secondary-background-color); }
button:focus-visible { outline: 2px solid var(--st-primary-color); outline-offset: 1px; }
#abrir { font-size: 14px; padding: 6px 12px; min-height: 36px; }
#abrir[aria-expanded=true] { border-color: var(--st-primary-color); }
#teclas { display: grid; grid-template-columns: repeat(10, minmax(0, 1fr)); gap: 5px; margin-top: 8px; }
.t { min-height: 38px; padding: 2px; font-size: 15px; white-space: nowrap; }
.t i { font-family: Georgia, 'Times New Roman', serif; }
.t sup { font-size: 11px; line-height: 0; }
#ayuda { font-size: 13px; opacity: .75; margin: 7px 0 0; min-height: 18px; }
@media (max-width: 600px) { .t { font-size: 12.5px; min-height: 36px; } #teclas { gap: 4px; grid-template-columns: repeat(8, minmax(0, 1fr)); } .largo { font-size: 11px; letter-spacing: -.2px; } }
"""

JS = """
const TECLAS = %s;
export default function ({ parentElement: raiz }) {
  const q = s => raiz.querySelector(s), abrir = q('#abrir'), panel = q('#panel'), ayuda = q('#ayuda');
  const cuadro = () => document.querySelector('[data-testid="stChatInput"] textarea');
  const mostrar = si => { panel.hidden = !si; abrir.setAttribute('aria-expanded', si); window.__tecladoAbierto = si; };
  mostrar(!!window.__tecladoAbierto);
  abrir.onclick = () => mostrar(panel.hidden);

  function poner(c, valor, pos) {
    if (c.maxLength > 0 && valor.length > c.maxLength) return;
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set.call(c, valor);
    c.dispatchEvent(new Event('input', { bubbles: true }));
    const mover = () => c.setSelectionRange(pos, pos);
    mover(); requestAnimationFrame(mover);
  }

  panel.onpointerdown = e => { if (e.target.closest('.t')) e.preventDefault(); };  // el chat no pierde el cursor
  panel.onclick = e => {
    const b = e.target.closest('.t'), c = cuadro();
    if (!b || !c || c.disabled) return;
    const [texto, nombre] = TECLAS[b.dataset.i], v = c.value;
    let a = c.selectionStart, z = c.selectionEnd;
    if (matchMedia('(hover: hover)').matches) c.focus();  // en el celular no abre el otro teclado
    if (texto === 'IZQ' || texto === 'DER') {
      const p = texto === 'IZQ' ? Math.max(0, a - 1) : Math.min(v.length, z + 1);
      c.setSelectionRange(p, p); return;
    }
    if (texto === 'VACIAR') { poner(c, '', 0); return; }
    if (texto === 'BORRAR') {
      if (a === z) a = Math.max(0, a - 1);
      poner(c, v.slice(0, a) + v.slice(z), a); return;
    }
    // Si hay algo seleccionado, queda adentro: seleccionar x+1 y tocar √ escribe raiz(x+1).
    const [antes, despues] = texto.split('¦'), adentro = despues === undefined ? '' : v.slice(a, z);
    let pos = a + antes.length + adentro.length;
    if (adentro) pos += texto === '(¦)/()' ? 3 : despues.length;
    poner(c, v.slice(0, a) + antes + adentro + (despues || '') + v.slice(z), pos);
    if (texto.length > 1) ayuda.textContent = `${nombre[0].toUpperCase() + nombre.slice(1)}: también podés escribir ${(texto[0] === '^' ? 'x' : '') + texto.replace('¦', texto[0] === '^' ? '5' : 'x').replace('/()', '/(2)').trim()}`;
  };
}
""" % json.dumps([[t, n] for _, t, n in TECLAS], ensure_ascii=False)

_componente = st.components.v2.component("teclado_matematico", html=HTML, css=CSS, js=JS)


def teclado():
    _componente(key="teclado")
