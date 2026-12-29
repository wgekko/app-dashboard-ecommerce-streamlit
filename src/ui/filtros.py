"""Interfaz: filtros."""
import pandas as pd
import streamlit as st

from src.entrada import guardar_preferencias

from src.ui.umbrales import (
    sidebar_umbrales,
)


def sidebar_filtros(tabla):
    """Dibuja la barra lateral y devuelve los filtros elegidos."""
    st.sidebar.header(":material/search: Filtros globales")

    fecha_min = tabla["fecha"].min().date()
    fecha_max = tabla["fecha"].max().date()

    atajo = st.sidebar.selectbox(
        "Periodo", ["Último mes", "Últimos 3 meses", "Año en curso", "Todo", "Personalizado"],
        key="atajo", help="Los atajos se cuentan desde la última venta cargada.")
    if atajo == "Personalizado":
        rango = st.sidebar.date_input(
            "Rango de fechas",
            value=(fecha_min, fecha_max),
            min_value=fecha_min,
            max_value=fecha_max,
            help="Selecciona el periodo a analizar. Afecta a todos los tableros.",
        )
        if isinstance(rango, (tuple, list)):
            if len(rango) == 2:
                inicio, fin = rango
            elif len(rango) == 1:  # el usuario aún está eligiendo la fecha final
                inicio = fin = rango[0]
            else:
                inicio, fin = fecha_min, fecha_max
        else:
            inicio = fin = rango

    else:
        ult = pd.Timestamp(fecha_max)
        desde = {"Último mes": ult.replace(day=1),
                 "Últimos 3 meses": ult.replace(day=1) - pd.DateOffset(months=2),
                 "Año en curso": ult.replace(month=1, day=1)}.get(atajo, pd.Timestamp(fecha_min))
        inicio, fin = max(desde.date(), fecha_min), fecha_max
        st.sidebar.caption(f"{inicio:%d/%m/%Y} a {fin:%d/%m/%Y}")

    categorias_disp = sorted(tabla["categoria"].dropna().unique())
    categorias = st.sidebar.multiselect(
        "Categorías de producto",
        options=categorias_disp,
        default=categorias_disp,
        help="Filtra por categoría de producto.",
    )

    ciudades_disp = sorted(tabla["ciudad"].dropna().unique())
    ciudades = st.sidebar.multiselect(
        "Ciudades",
        options=ciudades_disp,
        default=ciudades_disp,
        help="Filtra por ciudad.",
    )

    canales_disp = sorted(tabla["canal"].dropna().unique())
    canal = st.sidebar.selectbox(
        "Canal de venta", key="canal",
        options=[None] + canales_disp,
        format_func=lambda c: "Todos" if c is None else c,
        help="Opcional: enfoca un solo canal de venta.",
    )

    sidebar_umbrales()

    with st.sidebar.expander(":material/info: Acerca de este tablero"):
        st.markdown(
            "Este tablero analiza el desempeño financiero de un e-commerce "
            "a partir de un modelo estrella:\n\n"
            "- **Cabecera ↔ líneas** por `order_id`\n"
            "- **Líneas ↔ productos** por `sku`\n"
            "- **Cabecera ↔ clientes** por `customer_id`\n"
            "- **Cabecera ↔ canales** por `canal`\n"
            "- **Costos ↔ cabecera** por `mes + canal`\n\n"
            "Incluye ventas, márgenes, economía de cliente y flujo de caja."
        )

    return pd.Timestamp(inicio), pd.Timestamp(fin), categorias, ciudades, canal


def sidebar_impuestos():
    for k, v in (("iva", 21.0), ("incluido", True), ("iibb", 2.5), ("idc", 1.2), ("gan", 25.0)):
        st.session_state.setdefault(k, v)
    with st.sidebar.expander(":material/account_balance: Impuestos (Argentina)"):
        iva = st.number_input("IVA %", 0.0, 27.0, step=0.5, key="iva")
        incluido = st.checkbox("Los precios incluyen IVA", key="incluido")
        iibb = st.number_input("Ingresos Brutos %", 0.0, 10.0, step=0.5, key="iibb",
                               help="Mendoza 2026, venta por internet, escala reducida.")
        idc = st.number_input("Débitos y créditos %", 0.0, 3.0, step=0.1, key="idc")
        st.number_input("Ganancias %", 0.0, 35.0, step=5.0, key="gan")
        if st.button("Guardar impuestos y umbrales", icon=":material/save:"):
            guardar_preferencias()
            st.success("Guardado.")
    return iva, incluido, iibb, idc


def _filtrar(datos, categorias, ciudades, canal):
    mask = datos["categoria"].isin(categorias) & datos["ciudad"].isin(ciudades)
    return datos[mask & (datos["canal"] == canal)] if canal else datos[mask]
