"""Dashboard financiero de e-commerce. Ejecutar: streamlit run app.py"""
from collections import defaultdict
from src.modelos import avanzado
import pandas as pd
import streamlit as st

from src.entrada import (
    TC,
    cargar_tablas,
    convertir,
    descargar_tc,
    informe_pdf,
    iniciar_preferencias,
)
from src.vistas.gestion import calcular_alertas, tab_alertas, tab_gestion

from src.config import (
    CSS,
)
from src.datos import (
    procesar_datos,
)
from src.metricas import (
    calcular_periodo,
)
from src.ui.ayuda import (
    boton_ayuda,
)
from src.ui.componentes import (
    _grafico,
    _layout,
)
from src.ui.filtros import (
    _filtrar,
    sidebar_filtros,
    sidebar_impuestos,
)
from src.vistas.analiticas import (
    tab_anomalias,
    tab_proyecciones,
    tab_segmentos,
)
from src.vistas.directiva import (
    tab_directiva,
)
from src.vistas.financieras import (
    tab_clientes,
    tab_flujo,
    tab_rentabilidad,
    tab_ventas,
)


def main():
    st.set_page_config(page_title="Dashboard Financiero E-commerce", layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)
    st.session_state["_kpi_n"] = 0
    iniciar_preferencias()

    with boton_ayuda():
        st.title(":material/storefront: Dashboard Financiero E-commerce")

    tablas = cargar_tablas()
    imp = sidebar_impuestos()
    moneda = st.sidebar.radio("Moneda", ["USD", "ARS"], horizontal=True, key="moneda")
    try:
        datos = procesar_datos(*tablas.values(), imp)
    except (KeyError, ValueError, TypeError) as e:
        st.error(f"Los datos no tienen el formato esperado: {e}")
        return
    costos = tablas["costos"]
    datos_usd, costos_usd = datos, costos
    if moneda == "ARS":
        if st.sidebar.button("Actualizar cotización oficial"):
            try:
                descargar_tc()
            except Exception as e:
                st.sidebar.error(f"No se pudo descargar: {e}")
        try:
            datos, costos = convertir(datos, costos, pd.read_csv(TC))
        except OSError:
            st.warning("No se puede mostrar en pesos todavía: falta descargar las cotizaciones. "
                       "Usa «Actualizar cotización oficial».")
            return
        except (ValueError, KeyError) as e:
            st.warning(f"No se puede mostrar en pesos. {e} Usa «Actualizar cotización oficial».")
            return

    # Umbrales y filtros
    inicio, fin, categorias, ciudades, canal = sidebar_filtros(datos)

    if inicio > fin:
        st.warning("La fecha inicial es posterior a la final.", icon=":material/event_busy:")
        return

    df, m = calcular_periodo(datos, costos, inicio, fin, categorias, ciudades, canal)
    if m is None:
        st.info("No hay datos para los filtros seleccionados. Ajusta el rango o los filtros.",
                icon=":material/filter_alt_off:")
        return

    # Periodo anterior de igual duración, solo si cabe completo en los datos.
    dias = (fin - inicio).days + 1
    fin_prev = inicio - pd.Timedelta(days=1)
    inicio_prev = fin_prev - pd.Timedelta(days=dias - 1)
    meses = {"Último mes": 1, "Últimos 3 meses": 3}.get(st.session_state["atajo"])
    if meses:
        inicio_prev = inicio - pd.DateOffset(months=meses)
    m_prev = None
    if inicio_prev >= datos["fecha"].min():
        _, m_prev = calcular_periodo(datos, costos, inicio_prev, fin_prev,
                                     categorias, ciudades, canal)
    if m_prev is None:
        m_prev = defaultdict(lambda: None)  # sin comparación: deltas vacíos

    alertas = calcular_alertas(df, m)
    kpis = [["Indicador", f"Valor ({moneda})"]] + [[n, f"{m[k]:,.1f}"] for n, k in [
        ("Ventas netas", "ingresos_netos"), ("Resultado antes de Ganancias", "utilidad_neta"),
        ("Margen de contribución %", "margen_contrib_pct"), ("Margen neto %", "margen_neto_pct"),
        ("Devoluciones %", "tasa_devolucion"), ("Gastos fijos", "gastos_fijos")]]
    notas = (f"IVA {imp[0]}% ({'incluido' if imp[1] else 'no incluido'} en precios), IIBB {imp[2]}%, "
             f"débitos y créditos {imp[3]}%. Demostración; validar impuestos con un contador.")
    titulo = (f"{inicio:%d/%m/%Y} a {fin:%d/%m/%Y}. Canal: {canal or 'todos'}. "
              f"Categorías: {', '.join(categorias)}. Ciudades: {', '.join(ciudades)}.")
    top = [] if alertas.empty else [(r.Alerta, f"{r.Impacto:,.0f}") for r in alertas.head(10).itertuples()]
    st.download_button("Informe ejecutivo (PDF)", informe_pdf(titulo, kpis, top, notas),
                       "informe-ejecutivo.pdf", "application/pdf", icon=":material/picture_as_pdf:")

    t_alertas, t_ventas, t_rent, t_clientes, t_flujo, t_dir, t_proy, t_seg, t_anom, t_av, t_gest = st.tabs([":material/notifications_active: Alertas",
        ":material/payments: Ventas", ":material/trending_up: Rentabilidad",
        ":material/group: Clientes y marketing",
        ":material/inventory_2: Flujo de caja", ":material/monitoring: Vista directiva",
        ":material/insights: Proyecciones",
        ":material/group_work: Segmentos", ":material/troubleshoot: Anomalías", ":material/science: Análisis avanzado", ":material/settings: Gestión",
    ])
    with t_alertas:
        tab_alertas(alertas, moneda)
    with t_ventas:
        tab_ventas(m, m_prev)
    with t_rent:
        tab_rentabilidad(m, m_prev)
    with t_clientes:
        tab_clientes(m, m_prev)
    with t_flujo:
        tab_flujo(m, m_prev)
    with t_dir:
        tab_directiva(m, m_prev)
    with t_proy:
        tab_proyecciones(datos, m, inicio, fin, categorias, ciudades, canal)
    filtrado = _filtrar(datos, categorias, ciudades, canal)
    with t_seg:
        tab_segmentos(filtrado, datos["fecha"].max())
    with t_anom:
        tab_anomalias(filtrado, datos["fecha"].min(), datos["fecha"].max())
    with t_av:
        avanzado.mostrar(df, filtrado, m, datos["fecha"].min(), datos["fecha"].max(),
                         lambda fig, clave: _grafico(_layout(fig), clave))
    with t_gest:
        tab_gestion(datos_usd, costos_usd, df, costos, datos, tablas, inicio, fin, moneda)


if __name__ == "__main__":
    main()
