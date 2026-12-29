"""Interfaz: financieras."""
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.config import (
    DPO,
    DSO,
    PALETA,
)
from src.ui.componentes import (
    _delta,
    _grafico,
    _layout,
    kpi_card,
)
from src.ui.umbrales import (
    UMBRALES,
)


def tab_ventas(m, m_prev):
    """Ventas e ingresos."""
    st.subheader(":material/payments: Ventas e ingresos")
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    kpi_card(c1, "Ingresos brutos", m["ingresos_brutos"],
             _delta(m["ingresos_brutos"], m_prev["ingresos_brutos"]), "${:,.0f}",
             help_text="Σ (cantidad × precio unitario).")
    kpi_card(c2, "Ingresos netos", m["ingresos_netos"],
             _delta(m["ingresos_netos"], m_prev["ingresos_netos"]), "${:,.0f}",
             help_text="Brutos − descuentos − devoluciones, sin IVA.")
    kpi_card(c3, "AOV", m["aov"], _delta(m["aov"], m_prev["aov"]),
             "${:,.0f}", help_text="Ingresos netos / órdenes.")
    kpi_card(c4, "Tasa devolución", m["tasa_devolucion"],
             _delta(m["tasa_devolucion"], m_prev["tasa_devolucion"]), "{:.1f}", "%",
             help_text="Devoluciones / Ingresos brutos.",
             clave_umbral="tasa_devolucion", delta_inverso=True)
    kpi_card(c5, "Órdenes", m["num_ordenes"],
             _delta(m["num_ordenes"], m_prev["num_ordenes"]), "{:,.0f}",
             help_text="Número de órdenes únicas.")
    kpi_card(c6, "Clientes únicos", m["num_clientes"],
             _delta(m["num_clientes"], m_prev["num_clientes"]), "{:,.0f}",
             help_text="Clientes distintos que compraron.")

    pm = m["por_mes"]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=pm["mes"], y=pm["bruto"], name="Brutos",
                             mode="lines+markers", line=dict(color=PALETA[1])))
    fig.add_trace(go.Scatter(x=pm["mes"], y=pm["neto"], name="Netos",
                             mode="lines+markers", line=dict(color=PALETA[0])))
    _grafico(_layout(fig, "Ingresos brutos vs netos por mes"), "ventas-brutos-netos")

    g1, g2 = st.columns(2)
    with g1:
        fig = px.line(pm, x="mes", y="aov", markers=True,
                      title="AOV por mes", color_discrete_sequence=[PALETA[2]])
        _grafico(_layout(fig), "ventas-aov")
    with g2:
        fig = px.line(pm, x="mes", y="tasa_devolucion", markers=True,
                      title="Tasa de devolución por mes (%)",
                      color_discrete_sequence=[PALETA[3]])
        _grafico(_layout(fig), "ventas-devolucion")


def tab_rentabilidad(m, m_prev):
    """Rentabilidad y márgenes."""
    st.subheader(":material/trending_up: Rentabilidad")

    c1, c2, c3, c4, c5 = st.columns(5)
    kpi_card(c1, "Margen bruto %", m["margen_bruto_pct"],
             _delta(m["margen_bruto_pct"], m_prev["margen_bruto_pct"]),
             "{:.1f}", "%",
             help_text="(Ingresos netos − COGS) / Ingresos netos.",
             clave_umbral="margen_bruto_pct")
    kpi_card(c2, "Margen contribución %", m["margen_contrib_pct"],
             _delta(m["margen_contrib_pct"], m_prev["margen_contrib_pct"]),
             "{:.1f}", "%",
             help_text="Neto − COGS − envío − fee − marketing − impuestos.",
             clave_umbral="margen_contrib_pct")
    kpi_card(c3, "Margen neto %", m["margen_neto_pct"],
             _delta(m["margen_neto_pct"], m_prev["margen_neto_pct"]),
             "{:.1f}", "%",
             help_text="Utilidad neta / Ingresos netos.",
             clave_umbral="margen_neto_pct")
    kpi_card(c4, "Utilidad neta", m["utilidad_neta"],
             _delta(m["utilidad_neta"], m_prev["utilidad_neta"]),
             "${:,.0f}", help_text="Contribución − gastos fijos del periodo.")
    kpi_card(c5, "ROAS", m["roas"],
             _delta(m["roas"], m_prev["roas"]),
             "{:.2f}", "x",
             help_text="Ingresos netos de canales de pago / gasto en esos canales.",
             clave_umbral="roas")

    d1, d2, _, _, _ = st.columns(5)
    kpi_card(d1, "COGS", m["cogs"], _delta(m["cogs"], m_prev["cogs"]), "${:,.0f}",
             help_text="Σ (cantidad × costo unitario) de lo vendido, sin lo devuelto al stock.", delta_inverso=True)
    kpi_card(d2, "Gastos fijos", m["gastos_fijos"],
             _delta(m["gastos_fijos"], m_prev["gastos_fijos"]), "${:,.0f}",
             help_text="Gastos fijos del periodo, prorrateados por días.",
             delta_inverso=True)

    i1, i2, i3 = st.columns(3)
    kpi_card(i1, "IIBB + débitos y créditos", m["impuestos"], None, "${:,.0f}")
    kpi_card(i2, "IVA débito fiscal", m["iva"], None, "${:,.0f}",
             help_text="No incluye el crédito fiscal de compras: no es el saldo a pagar.")
    ganancias = max(m["utilidad_neta"], 0) * st.session_state.get("gan", 25.0) / 100
    kpi_card(i3, "Utilidad después de Ganancias", m["utilidad_neta"] - ganancias, None, "${:,.0f}",
             help_text="Estimación sobre el periodo; no reemplaza la liquidación anual.")

    # Hallazgos automáticos
    pc = m["por_canal"]
    pagos = pc[pc["canal"].isin(m["canales_pago"]) & (pc["roas"] > 0)]
    if not pagos.empty:
        mejor = pagos.sort_values("roas", ascending=False).iloc[0]
        st.success(f"Canal pagado con mejor ROAS: **{mejor['canal']}** ({mejor['roas']:.2f}x).",
                   icon=":material/campaign:")
    sku = m["por_sku"]
    top = sku.sort_values("margen_contrib_pct", ascending=False).iloc[0]
    peor = sku.sort_values("margen_contrib_pct").iloc[0]
    st.success(f"SKU con mejor margen de contribución: **{top['nombre_producto']}** "
               f"({top['margen_contrib_pct']:.1f}%).", icon=":material/workspace_premium:")
    if peor["margen_contrib_pct"] < UMBRALES["margen_contrib_pct"]["valor"]:
        st.warning(f"SKU con peor margen: **{peor['nombre_producto']}** "
                   f"({peor['margen_contrib_pct']:.1f}%).", icon=":material/warning:")

    g1, g2 = st.columns(2)
    with g1:
        fig = px.bar(pc.sort_values("margen_contrib_pct", ascending=False),
                     x="canal", y="margen_contrib_pct",
                     title="Margen de contribución % por canal",
                     color_discrete_sequence=[PALETA[0]])
        _grafico(_layout(fig), "rent-canal-margen")
    with g2:
        fig = px.bar(pc.sort_values("roas", ascending=False), x="canal", y="roas",
                     title="ROAS por canal", color_discrete_sequence=[PALETA[1]])
        _grafico(_layout(fig), "rent-canal-roas")

    top10 = sku.nlargest(10, "contribucion")
    fig = px.bar(top10, x="contribucion", y="nombre_producto", orientation="h",
                 color="margen_contrib_pct",
                 color_continuous_scale=[PALETA[3], PALETA[2], PALETA[1]],
                 labels={"margen_contrib_pct": "Margen contrib. %",
                         "contribucion": "Contribución"},
                 title="Top 10 SKU por contribución")
    fig.update_yaxes(categoryorder="total ascending", title=None)
    fig.update_layout(coloraxis_colorbar=dict(title="Margen %", ticksuffix="%"))
    _grafico(_layout(fig, alto=450), "rent-top-sku")

    fig = px.scatter(sku, x="unidades", y="margen_contrib_pct", size="ingresos_netos",
                     color="categoria", hover_name="nombre_producto",
                     labels={"unidades": "Unidades vendidas",
                             "margen_contrib_pct": "Margen contrib. %",
                             "ingresos_netos": "Ingresos netos",
                             "categoria": "Categoría"},
                     title="Margen de contribución % vs unidades vendidas por SKU")
    fig.add_hline(y=UMBRALES["margen_contrib_pct"]["valor"], line_dash="dash",
                  line_color=PALETA[3],
                  annotation_text="Umbral de margen", annotation_position="top left")
    fig.update_yaxes(ticksuffix="%")
    _grafico(_layout(fig, alto=500), "rent-scatter-sku")


def tab_clientes(m, m_prev):
    """Clientes y marketing."""
    st.subheader(":material/group: Clientes y marketing")
    c1, c2, c3, c4 = st.columns(4)
    kpi_card(c1, "Clientes nuevos", m["nuevos_clientes"],
             _delta(m["nuevos_clientes"], m_prev["nuevos_clientes"]), "{:,.0f}",
             help_text="Clientes cuya primera compra cae dentro del periodo.")
    kpi_card(c2, "CAC", m["cac"], _delta(m["cac"], m_prev["cac"]), "${:,.2f}",
             help_text="Marketing / clientes nuevos.", delta_inverso=True)
    kpi_card(c3, "LTV", m["ltv"], _delta(m["ltv"], m_prev["ltv"]), "${:,.0f}",
             help_text="Contribución antes de marketing por cliente, en el periodo.")
    kpi_card(c4, "LTV : CAC", m["ltv_cac"], _delta(m["ltv_cac"], m_prev["ltv_cac"]),
             "{:.2f}", "x",
             help_text="Saludable ≈ 3x o más.",
             clave_umbral="ltv_cac")
    c5, c6, c7, c8 = st.columns(4)
    kpi_card(c5, "ROAS", m["roas"], _delta(m["roas"], m_prev["roas"]), "{:.2f}", "x",
             help_text="Ingresos netos de canales de pago / gasto en esos canales.",
             clave_umbral="roas")
    kpi_card(c6, "MER", m["mer"], _delta(m["mer"], m_prev["mer"]), "{:.2f}", "x",
             help_text="Ingresos netos totales / marketing total.", clave_umbral="mer")
    kpi_card(c7, "% ingresos en publicidad", m["pct_publicidad"],
             _delta(m["pct_publicidad"], m_prev["pct_publicidad"]), "{:.1f}", "%",
             help_text="Gasto total en marketing / ingresos netos.",
             clave_umbral="pct_publicidad", delta_inverso=True)
    kpi_card(c8, "Tasa de recompra", m["tasa_recompra"],
             _delta(m["tasa_recompra"], m_prev["tasa_recompra"]), "{:.1f}", "%",
             help_text="Clientes con más de 1 orden / clientes con al menos 1 orden.",
             clave_umbral="tasa_recompra")

    ordenes = m["ordenes"].copy()
    ordenes["tipo_cliente"] = np.where(
        ordenes["mes"] == ordenes["mes_primera_compra"], "Nuevo", "Recurrente"
    )
    por_mes_seg = (
        ordenes.groupby(["mes", "tipo_cliente"])["customer_id"]
        .nunique().reset_index(name="clientes")
    )
    fig = px.bar(por_mes_seg, x="mes", y="clientes", color="tipo_cliente",
                 barmode="stack", title="Clientes activos por mes: nuevos vs recurrentes",
                 color_discrete_map={"Nuevo": PALETA[0], "Recurrente": PALETA[1]})
    _grafico(_layout(fig), "clientes-nuevos-recurrentes")


def tab_flujo(m, m_prev):
    """Flujo de caja e inventario."""
    st.subheader(":material/inventory_2: Flujo de caja e inventario")
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    kpi_card(c1, "Rotación inventario", m["rotacion"],
             _delta(m["rotacion"], m_prev["rotacion"]), "{:.2f}", "x",
             help_text="COGS anualizado del periodo / inventario promedio.",
             clave_umbral="rotacion")
    kpi_card(c2, "DIO", m["dio"], _delta(m["dio"], m_prev["dio"]), "{:.1f}", " días",
             help_text="365 / rotación. Días que el inventario permanece.",
             clave_umbral="dio", delta_inverso=True)
    kpi_card(c3, "CCC", m["ccc"], _delta(m["ccc"], m_prev["ccc"]), "{:.1f}", " días",
             help_text=f"DIO + DSO ({DSO}) − DPO ({DPO}). Menor es mejor.",
             clave_umbral="ccc", delta_inverso=True)
    kpi_card(c4, "Inventario promedio", m["inventario_prom"],
             _delta(m["inventario_prom"], m_prev["inventario_prom"]), "${:,.0f}",
             help_text="Promedio del valor de inventario del periodo.", delta_inverso=True)

    kpi_card(c5, "DSO", DSO, None, "{:,.0f}", " días",
             help_text="Días de cobro. Supuesto declarado en el código.")
    kpi_card(c6, "DPO", DPO, None, "{:,.0f}", " días",
             help_text="Días de pago a proveedores. Supuesto declarado en el código.")

    pm = m["por_mes"]
    g1, g2 = st.columns(2)
    with g1:
        fig = px.bar(pm, x="mes", y="inventario", title="Valor de inventario por mes",
                     color_discrete_sequence=[PALETA[4]])
        _grafico(_layout(fig), "flujo-inventario")
    with g2:
        fig = px.line(pm, x="mes", y="dio", markers=True, title="DIO por mes (días)",
                      color_discrete_sequence=[PALETA[2]])
        _grafico(_layout(fig), "flujo-dio")
