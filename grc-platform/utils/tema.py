"""Sistema de desenho da aplicação.

A página pública e o produto têm de parecer o mesmo produto: uma
demonstração que muda de linguagem visual a meio parece outra coisa
qualquer. Este módulo injeta a mesma paleta grafite dessaturada e os
mesmos componentes (cartões, mosaicos de indicador, distintivos) usados
em public_site/index.html.
"""

import streamlit as st

PALETA = {
    "sup_0": "#0E1418", "sup_1": "#141C21", "sup_2": "#1B252B",
    "linha": "#2B3941", "linha_forte": "#3A4B55",
    "txt": "#DCE5E9", "txt_2": "#93A6B0", "txt_3": "#6A7C86",
    "normal": "#4A8F72", "atencao": "#C98A2B", "critico": "#C4453F", "info": "#4E93A8",
}

CSS = """
<style>
  .stApp { background: %(sup_0)s; }
  section[data-testid="stSidebar"] { background: %(sup_1)s; border-right: 1px solid %(linha)s; }
  h1, h2, h3 { letter-spacing: -0.01em; }

  /* Barra superior da página */
  .cabecalho { border-bottom: 1px solid %(linha)s; padding-bottom: 14px; margin-bottom: 22px; }
  .cabecalho .chapa { font-size: 10px; letter-spacing: .16em; text-transform: uppercase;
    color: %(txt_3)s; font-weight: 600; display: block; margin-bottom: 6px; }
  .cabecalho h1 { font-size: 30px; margin: 0; color: %(txt)s; }
  .cabecalho p { color: %(txt_2)s; margin: 6px 0 0; font-size: 15px; }

  /* Mosaico de indicador */
  .mosaico { background: %(sup_1)s; border: 1px solid %(linha)s; border-radius: 3px;
    padding: 16px 18px; height: 100%%; position: relative; overflow: hidden; }
  .mosaico::before { content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 3px; }
  .mosaico.ok::before     { background: %(normal)s; }
  .mosaico.aviso::before  { background: %(atencao)s; }
  .mosaico.mau::before    { background: %(critico)s; }
  .mosaico.neutro::before { background: %(linha_forte)s; }
  .mosaico .rot { font-size: 11px; letter-spacing: .1em; text-transform: uppercase;
    color: %(txt_3)s; font-weight: 600; }
  .mosaico .val { font-size: 30px; font-weight: 600; color: %(txt)s; line-height: 1.15;
    margin-top: 6px; font-variant-numeric: tabular-nums; }
  .mosaico .sub { font-size: 12.5px; color: %(txt_2)s; margin-top: 4px; }

  /* Cartão de módulo */
  .cartao { background: %(sup_1)s; border: 1px solid %(linha)s; border-radius: 3px;
    padding: 16px 18px; height: 100%%; }
  .cartao b { color: %(txt)s; font-size: 15px; display: block; margin-bottom: 4px; }
  .cartao span { color: %(txt_2)s; font-size: 13px; line-height: 1.5; display: block; }
  .cartao .est { font-size: 12px; color: %(txt_3)s; margin-top: 8px; display: block;
    font-variant-numeric: tabular-nums; }

  /* Distintivos de estado */
  .dist { display: inline-block; padding: 2px 9px; border-radius: 2px; font-size: 11.5px;
    font-weight: 600; letter-spacing: .03em; }
  .dist.ok    { background: rgba(74,143,114,.16);  color: %(normal)s; }
  .dist.aviso { background: rgba(201,138,43,.16);  color: %(atencao)s; }
  .dist.mau   { background: rgba(196,69,63,.16);   color: %(critico)s; }
  .dist.info  { background: rgba(78,147,168,.16);  color: %(info)s; }

  /* Linha de tarefa / alerta accionável */
  .tarefa { display: flex; gap: 12px; align-items: flex-start; padding: 11px 14px;
    border: 1px solid %(linha)s; border-left: 3px solid %(linha_forte)s;
    border-radius: 2px; margin-bottom: 8px; background: %(sup_1)s; }
  .tarefa.mau   { border-left-color: %(critico)s; }
  .tarefa.aviso { border-left-color: %(atencao)s; }
  .tarefa.info  { border-left-color: %(info)s; }
  .tarefa .txt { color: %(txt_2)s; font-size: 14px; }
  .tarefa .txt b { color: %(txt)s; font-weight: 600; }

  /* Grelha de botões da barra lateral, mais compacta */
  section[data-testid="stSidebar"] .stButton button { text-align: left; font-size: 14px; }
  div[data-testid="stMetricValue"] { font-variant-numeric: tabular-nums; }
</style>
""" % PALETA


def aplicar():
    st.markdown(CSS, unsafe_allow_html=True)


def cabecalho(titulo: str, chapa: str = "", descricao: str = ""):
    partes = ['<div class="cabecalho">']
    if chapa:
        partes.append(f'<span class="chapa">{chapa}</span>')
    partes.append(f"<h1>{titulo}</h1>")
    if descricao:
        partes.append(f"<p>{descricao}</p>")
    partes.append("</div>")
    st.markdown("".join(partes), unsafe_allow_html=True)


def mosaico(rotulo: str, valor, subtexto: str = "", tom: str = "neutro"):
    """tom ∈ {ok, aviso, mau, neutro} — a cor só aparece quando significa algo."""
    st.markdown(
        f'<div class="mosaico {tom}"><div class="rot">{rotulo}</div>'
        f'<div class="val">{valor}</div>'
        f'<div class="sub">{subtexto}</div></div>',
        unsafe_allow_html=True,
    )


def cartao(titulo: str, descricao: str, estado: str = ""):
    st.markdown(
        f'<div class="cartao"><b>{titulo}</b><span>{descricao}</span>'
        f'<span class="est">{estado}</span></div>',
        unsafe_allow_html=True,
    )


def distintivo(texto: str, tom: str = "info") -> str:
    return f'<span class="dist {tom}">{texto}</span>'


def tarefa(texto: str, tom: str = "info"):
    st.markdown(f'<div class="tarefa {tom}"><div class="txt">{texto}</div></div>',
                unsafe_allow_html=True)
