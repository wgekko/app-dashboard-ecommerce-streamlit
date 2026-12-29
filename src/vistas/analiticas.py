"""Interfaz: analiticas."""
from src.modelos import analitica
from src.modelos import prediccion
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.config import (
    PALETA,
)
from src.ui.componentes import (
    _grafico,
    _layout,
    _md_moneda,
)


@st.cache_data(show_spinner="Evaluando modelos…")
def _proyeccion(serie, freq, h):
    return prediccion.proyectar(serie, freq, h)


def tab_proyecciones(datos, m, inicio, fin, categorias, ciudades, canal):
    st.subheader(":material/insights: Proyección de ingresos netos")
    mask = datos["categoria"].isin(categorias) & datos["ciudad"].isin(ciudades)
    if canal:
        mask &= datos["canal"] == canal
    st.caption("Usa toda la historia (no el rango de fechas), con los filtros de categoría, ciudad y canal.")
    serie, freq = prediccion.preparar_serie(datos[mask], datos["fecha"].min(), datos["fecha"].max())
    h = st.slider("Periodos a proyectar", 2, 16, 8)
    res = _proyeccion(serie, freq, h)
    if res is None:
        st.info("Se necesitan al menos 12 periodos completos para proyectar.")
    else:
        p, t = res["pred"], res["tabla"]
        naive = t["Ingenuo (último valor)"]
        c1, c2, c3 = st.columns(3)
        c1.metric(f"Total próximos {len(p)} periodos", _md_moneda(f"${p['pred'].sum():,.0f}"))
        c2.metric("Error en backtesting (WAPE)", f"{t.iloc[0]:.1f}%")
        sig = res["p_valor"] < 0.05
        c3.metric("Tendencia", ("Al alza" if res["pendiente"] > 0 else "A la baja") if sig else "No significativa",
                  help=f"Mann-Kendall p = {res['p_valor']:.3f}; frecuencia {prediccion.FRECUENCIAS[freq][0]}.")
        st.caption(f"Modelo elegido: **{res['mejor']}** entre {len(t)}, con {len(serie)} periodos. "
                   f"Error del método ingenuo: {naive:.1f}%.")
        fig = go.Figure()
        fig.add_scatter(x=serie.index, y=serie, name="Real", mode="lines")
        fig.add_scatter(x=p["fecha"], y=p["alto"], line=dict(width=0), showlegend=False, hoverinfo="skip")
        fig.add_scatter(x=p["fecha"], y=p["bajo"], fill="tonexty", line=dict(width=0),
                        fillcolor="rgba(245,156,64,.2)", name="Banda aprox. 80%")
        fig.add_scatter(x=p["fecha"], y=p["pred"], name="Proyección", line=dict(dash="dash", color=PALETA[2]))
        _layout(fig)
        fig.update_xaxes(type="date")
        _grafico(fig, "proy-ingresos")
        with st.expander("Comparación de modelos"):
            st.dataframe(t.round(1).rename("WAPE %"))
    st.markdown("#### Punto de equilibrio del periodo filtrado")
    meses = ((fin - inicio).days + 1) / 30.44
    mc = m["margen_contrib_pct"] / 100
    if mc <= 0:
        st.error("Con margen de contribución negativo o nulo no hay volumen que cubra los gastos fijos.")
    else:
        need, now = m["gastos_fijos"] / meses / mc, m["ingresos_netos"] / meses
        st.markdown(_md_moneda(f"Ventas netas necesarias: **${need:,.0f}/mes**. Actuales: **${now:,.0f}/mes**."))


@st.cache_data(show_spinner="Segmentando clientes…")
def _segmentos(df, fin):
    return analitica.segmentar(df, fin)


def tab_segmentos(df, fin):
    st.subheader(":material/group_work: Segmentos de clientes")
    res = _segmentos(df[["customer_id", "fecha", "order_id", "ingresos_netos"]], fin)
    if res is None:
        st.info("Se necesitan al menos 30 clientes con compras. Amplía los filtros.")
        return
    c, silueta = res
    t = c.groupby("segmento").agg(clientes=("valor", "size"), recencia_dias=("recencia", "median"),
                                  compras=("compras", "median"), valor_total=("valor", "sum"))
    t["% ingresos"] = t["valor_total"] / t["valor_total"].sum() * 100
    st.dataframe(t.sort_values("valor_total", ascending=False).round(1), width="stretch")
    st.caption(f"K-Means sobre toda la historia. Silueta {silueta:.2f} (1 = grupos muy separados).")
    fig = px.scatter(c, x="recencia", y="valor", color="segmento",
                     labels={"recencia": "Días desde la última compra", "valor": "Ingresos netos"})
    _grafico(_layout(fig, alto=450), "segmentos")
    st.download_button("Descargar clientes por segmento", c.to_csv().encode("utf-8"), "segmentos.csv")


def tab_anomalias(df, ini, fin):
    st.subheader(":material/troubleshoot: Anomalías")
    umbral = st.slider("Sensibilidad (menor valor = más alertas)", 2.0, 5.0, 3.0, 0.5)
    w, tabla, dias = analitica.anomalias(df, ini, fin, umbral)
    fig = go.Figure(go.Scatter(x=w.index, y=w["ingresos"], name="Ingresos semanales", mode="lines"))
    if not tabla.empty:
        x = pd.to_datetime(tabla.loc[tabla["métrica"] == "ingresos", "semana hasta"])
        fig.add_scatter(x=x, y=w.loc[x, "ingresos"], mode="markers", name="Anomalía",
                        marker=dict(size=12, color=PALETA[3]))
    _layout(fig)
    fig.update_xaxes(type="date")
    _grafico(fig, "anomalias")
    if tabla.empty:
        st.info("No hay semanas anómalas con esta sensibilidad.")
    else:
        st.dataframe(tabla, hide_index=True, width="stretch")
    if dias is not None:
        with st.expander("Días atípicos (Isolation Forest)"):
            st.caption("Marca siempre el 3% más raro: sirve para revisar, no prueba un problema.")
            st.dataframe(dias, width="stretch")
