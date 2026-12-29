"""Interfaz: componentes."""
import numpy as np
import pandas as pd
import re
import streamlit as st
import unicodedata

from src.config import (
    PALETA,
)
from src.ui.umbrales import (
    UMBRALES,
    _cumple_umbral,
    _texto_umbral,
)


def _md_moneda(texto):
    """Escapa los $ del texto para que Streamlit no lo lea como fórmula."""
    return texto.replace("$", "\\$")


def _delta(actual, previo):
    """Diferencia absoluta entre periodos; None si no hay base de comparación."""
    if actual is None or previo is None or pd.isna(actual) or pd.isna(previo):
        return None
    return actual - previo


def _delta_texto(delta, fmt="{:,.0f}", suffix=""):
    """Formatea el delta con signo, moneda, porcentaje o unidad según el KPI."""
    if delta is None or pd.isna(delta):
        return None
    signo = "+" if delta > 0 else ("-" if delta < 0 else "")
    return _md_moneda(f"{signo}{fmt.format(abs(delta))}{suffix}")


def _clave_kpi(label):
    """Genera una key única y estable para el contenedor de un KPI."""
    st.session_state["_kpi_n"] += 1
    base = unicodedata.normalize("NFKD", label).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", base.lower()).strip("-")
    return f"kpi-{st.session_state['_kpi_n']:02d}-{slug}"


def kpi_card(col, label, value, delta=None, fmt="{:,.0f}", suffix="",
             help_text=None, clave_umbral=None, delta_inverso=False):
    """Dibuja una tarjeta de KPI, marca en rojo los umbrales incumplidos
    y añade el umbral vigente al texto de ayuda.

    ``delta_inverso`` invierte el color del delta: en métricas donde subir es
    malo (devoluciones, CAC, días de caja) un aumento se pinta en rojo.
    """
    numerico = isinstance(value, (int, float, np.integer, np.floating))
    if numerico and pd.isna(value):
        texto, delta = "Sin datos", None
    elif numerico:
        texto = _md_moneda((fmt.format(value) + suffix).replace("$-", "-$"))
    else:
        texto = str(value)
    delta_texto = _delta_texto(delta, fmt, " pp" if suffix == "%" else suffix)
    ayuda = help_text
    if clave_umbral in UMBRALES:
        ayuda = f"{help_text or ''}\n\n**{_texto_umbral(clave_umbral)}**".strip()
        if not _cumple_umbral(value, clave_umbral):
            texto = f":red[{texto}]"
    with col:
        with st.container(key=_clave_kpi(label)):
            st.metric(
                label,
                texto,
                delta=delta_texto,
                delta_color="inverse" if delta_inverso else "normal",
                help=ayuda,
            )


def _layout(fig, titulo=None, alto=400):
    """Aplica un estilo coherente a las figuras Plotly con fondo transparente."""
    texto = titulo or (fig.layout.title.text if fig.layout.title else None)
    # Popover unificado solo en gráficos de líneas; barras usan el por defecto.
    solo_lineas = bool(fig.data) and all(t.type == "scatter" and "lines" in (t.mode or "") for t in fig.data)
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#E6EDF5", family="IBM Plex Sans, sans-serif"),
        height=alto,
        margin=dict(l=10, r=10, t=120, b=60),
        colorway=PALETA,
        hovermode="x unified" if solo_lineas else "closest",
        title=dict(
            text=texto or "",
            font=dict(size=18, color="#E6EDF5"),
            x=0,
            xanchor="left",
            y=0.97,
            yanchor="top",
            yref="container",
            pad=dict(t=10, b=16),
        ),
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.15,
            x=0,
            xanchor="left",
            font=dict(size=11),
        ),
    )
    if any(t.x is not None and len(t.x) and isinstance(t.x[0], str) and t.x[0].startswith("20")
           for t in fig.data):
        fig.update_xaxes(type="category")
    return fig


def _grafico(fig, clave):
    """Muestra un gráfico Plotly con key única y tema None (fondo transparente)."""
    with st.container(key=f"kpi-grafico-{clave}"):
        st.plotly_chart(fig, width="stretch", theme=None, key=clave)
