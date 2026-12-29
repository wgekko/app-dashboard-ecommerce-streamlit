"""Interfaz: umbrales."""
from collections.abc import Mapping
import pandas as pd
import streamlit as st

from src.config import (
    ETIQUETAS_UMBRAL,
    UMBRALES_BASE,
)


class _Umbrales(Mapping):
    """Valores base más los editados en esta sesión (no se comparten entre usuarios)."""

    def __getitem__(self, clave):
        u = dict(UMBRALES_BASE[clave])
        guardado = _guardados().get(clave)
        if guardado is not None:
            u["valor"] = float(guardado)
        return u

    def __iter__(self):
        return iter(UMBRALES_BASE)

    def __len__(self):
        return len(UMBRALES_BASE)


UMBRALES = _Umbrales()


def _texto_umbral(clave):
    """Devuelve el umbral configurado como frase legible."""
    u = UMBRALES[clave]
    valor = u["formato"].format(u["valor"]) + u["sufijo"]
    sentido = "mínimo" if u["direccion"] == "min" else "máximo"
    return f"Umbral {sentido} configurado: {valor}."


def _umbral_corto(clave):
    """Devuelve el umbral en formato compacto (por ejemplo "≥ 35.0%")."""
    u = UMBRALES[clave]
    signo = "≥" if u["direccion"] == "min" else "≤"
    return f"{signo} {u['formato'].format(u['valor'])}{u['sufijo']}"


def _cumple_umbral(valor, clave):
    """Indica si un KPI cumple con el umbral configurado."""
    u = UMBRALES.get(clave)
    if u is None or valor is None or pd.isna(valor):
        return True
    return valor >= u["valor"] if u["direccion"] == "min" else valor <= u["valor"]


def _guardados():
    """Valores de umbral editados por el usuario (sobreviven al cerrar el popup)."""
    return st.session_state.setdefault("umbrales_guardados", {})


def _guardar_umbral(clave):
    """Callback: guarda el valor del widget del popup."""
    _guardados()[clave] = float(st.session_state[f"umbral-{clave}"])


def _restablecer_umbrales():
    """Callback: devuelve los umbrales a sus valores originales."""
    _guardados().clear()
    for clave in UMBRALES_BASE:
        st.session_state.pop(f"umbral-{clave}", None)


@st.dialog(":material/tune: Configurar umbrales", width="large")
def mostrar_umbrales():
    """Popup para editar los umbrales de los indicadores."""
    st.caption("Los indicadores que incumplan su umbral se marcan en rojo. "
               "Pulsa **Aplicar** para actualizar el tablero.")
    guardados = _guardados()
    izq, der = st.columns(2)
    for n, (clave, base) in enumerate(UMBRALES_BASE.items()):
        with (izq if n % 2 == 0 else der):
            st.number_input(
                ETIQUETAS_UMBRAL[clave],
                min_value=0.0,
                value=float(guardados.get(clave, base["valor"])),
                step=0.5,
                key=f"umbral-{clave}",
                on_change=_guardar_umbral,
                args=(clave,),
            )
    b1, b2 = st.columns(2)
    if b1.button("Restablecer valores", icon=":material/restart_alt:", width="stretch"):
        _restablecer_umbrales()
        st.rerun()
    if b2.button("Aplicar", type="primary", icon=":material/check:", width="stretch"):
        st.rerun()


def sidebar_umbrales():
    """Botón de la barra lateral que abre el popup de umbrales."""
    if st.sidebar.button(":material/tune: Configurar umbrales", width="stretch"):
        mostrar_umbrales()
