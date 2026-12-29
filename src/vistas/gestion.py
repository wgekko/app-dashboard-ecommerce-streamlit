"""Alertas, presupuesto, detalle y calidad de datos."""
import os

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.config import DATA_DIR
from src.metricas import gastos_fijos_periodo
from src.ui.umbrales import UMBRALES

PRESUPUESTO = os.path.join(DATA_DIR, "presupuesto.csv")
METAS = ["Ventas netas", "Margen de contribución", "Publicidad", "Gastos fijos"]


def calcular_alertas(df, m):
    u = {k: UMBRALES[k]["valor"] for k in ("margen_contrib_pct", "tasa_devolucion", "pct_publicidad", "ccc")}
    netos, brutos = m["ingresos_netos"], df["ingresos_brutos"].sum()
    a = []

    def add(texto, impacto, tipo, accion):
        if impacto > 0:
            a.append({"Alerta": texto, "Impacto": float(impacto), "Tipo": tipo, "Qué hacer": accion})

    add("El periodo cierra con pérdida", -m["utilidad_neta"], "Pérdida", "Revisar gastos fijos y precios")
    add("Margen de contribución bajo el umbral", (u["margen_contrib_pct"] - m["margen_contrib_pct"]) / 100 * netos,
        "Margen", "Revisar precio y costo de mercadería")
    add("Devoluciones sobre el umbral", (m["tasa_devolucion"] - u["tasa_devolucion"]) / 100 * brutos,
        "Ventas perdidas", "Ver Detalle: Devoluciones")
    add("Publicidad sobre el umbral", (m["pct_publicidad"] - u["pct_publicidad"]) / 100 * netos,
        "Sobrecosto", "Recortar campañas pagas de menor retorno")
    for tabla, col in ((m["por_canal"], "canal"), (m["por_sku"], None)):
        for _, f in tabla[tabla["contribucion"] < 0].iterrows():
            nombre = f[col] if col else f.get("nombre_producto", f.iloc[0])
            add(f"{nombre} tiene contribución negativa", -f["contribucion"], "Pérdida", "Revisar precio o pausar")
    if m["ccc"] > u["ccc"] and m["dio"] > 0:
        add("Capital inmovilizado en inventario",
            m["inventario_prom"] * min((m["ccc"] - u["ccc"]) / m["dio"], 1), "Capital", "Liquidar baja rotación")
    return pd.DataFrame(sorted(a, key=lambda x: -x["Impacto"]))


def tab_alertas(alertas, moneda):
    st.subheader(":material/notifications_active: Qué atender primero")
    if alertas.empty:
        st.success("No hay alertas con impacto económico en este periodo.")
        return
    st.dataframe(alertas, hide_index=True, width="stretch", column_config={
        "Impacto": st.column_config.NumberColumn(f"Impacto ({moneda})", format="%,.0f")})
    st.caption("Los impactos se superponen: no los sumes.")


def _presupuesto(datos, costos):
    st.caption("Metas y resultados de toda la empresa, en USD. Las celdas vacías no se evalúan.")
    fin = datos["fecha"].max()
    meses = [str(p) for p in pd.period_range(datos["fecha"].min(), fin + pd.DateOffset(months=3), freq="M")]
    metas = pd.DataFrame(index=pd.Index(meses, name="mes"), columns=METAS, dtype=float)
    if os.path.exists(PRESUPUESTO):
        metas.update(pd.read_csv(PRESUPUESTO, index_col="mes"))
    metas = st.data_editor(metas, width="stretch", height=250)
    if st.button("Guardar presupuesto", icon=":material/save:"):
        metas.to_csv(PRESUPUESTO)
        st.success("Presupuesto guardado.")
    g = datos.groupby("mes")[["ingresos_netos", "cogs", "envio", "fee", "marketing", "impuestos"]].sum()
    real = pd.DataFrame({
        METAS[0]: g["ingresos_netos"],
        METAS[1]: g["ingresos_netos"] - g[["cogs", "envio", "fee", "marketing", "impuestos"]].sum(axis=1),
        METAS[2]: g["marketing"]})
    real[METAS[3]] = [gastos_fijos_periodo(costos, pd.Period(x).start_time, pd.Period(x).end_time.normalize())
                      for x in real.index]
    mes = st.selectbox("Mes a comparar", list(real.index), index=len(real) - 1, key="mes_presupuesto")
    t = pd.DataFrame({"Meta": metas.loc[mes], "Real": real.loc[mes]}).astype(float)
    t["Desvío"] = t["Real"] - t["Meta"]
    bien = [d >= 0 if i < 2 else d <= 0 for i, d in enumerate(t["Desvío"])]
    t["Estado"] = ["Sin meta" if pd.isna(x) else "Cumple" if ok else "No cumple" for x, ok in zip(t["Meta"], bien)]
    st.dataframe(t.round(0), width="stretch")
    fig = go.Figure([go.Bar(x=real.index, y=real[METAS[0]], name="Ventas reales"),
                     go.Scatter(x=metas.index, y=metas[METAS[0]], name="Meta", mode="lines+markers")])
    fig.update_xaxes(type="category")
    st.plotly_chart(fig, width="stretch")


def _detalle(df, costos, ini, fin, moneda):
    cifras = {"Ventas netas": "ingresos_netos", "Ventas brutas": "ingresos_brutos",
              "Descuentos": "descuento_usd", "Devoluciones": "devolucion_usd", "Mercadería (COGS)": "cogs",
              "Envío": "envio", "Comisiones": "fee", "Impuestos": "impuestos",
              "Publicidad asignada": "marketing", "Gastos fijos": None}
    nombre = st.selectbox("Cifra a explicar", list(cifras))
    col = cifras[nombre]
    if col is None:
        mes = costos["mes"].astype(str).str[:7]
        t = costos[(costos["tipo_registro"] != "MARKETING") & mes.between(f"{ini:%Y-%m}", f"{fin:%Y-%m}")]
        st.caption("Registros mensuales completos; el tablero prorratea por días y filtros. Inventario es saldo.")
    else:
        t = (df.groupby("order_id")
             .agg(fecha=("fecha", "first"), cliente=("customer_id", "first"), canal=("canal", "first"),
                  producto=("nombre_producto", "first"), estado=("estado", "first"), importe=(col, "sum"))
             .query("importe != 0").sort_values("importe", ascending=False).reset_index())
        st.metric(f"Total ({moneda})", f"{t['importe'].sum():,.0f}", f"{len(t)} órdenes", delta_color="off")
    st.dataframe(t, hide_index=True, width="stretch")
    st.download_button("Descargar detalle", t.to_csv(index=False).encode("utf-8-sig"), "detalle.csv")


def _calidad(datos, tablas):
    cab, cli = tablas["cabecera"], tablas["clientes"]
    ultima = datos["fecha"].max()
    atraso = (pd.Timestamp.today().normalize() - ultima).days
    (st.warning if atraso > 7 else st.success)(f"Última venta: {ultima:%d/%m/%Y}, hace {atraso} días.")
    primera = pd.to_datetime(cab["fecha"]).groupby(cab["customer_id"]).min()
    registro = pd.to_datetime(cli["fecha_registro"])
    dev = datos.groupby("order_id").agg(estado=("estado", "first"), devuelto=("devolucion_usd", "sum"))
    controles = {
        "Fecha de registro distinta de la primera compra":
            cli[cli["customer_id"].isin(primera.index) & (registro != cli["customer_id"].map(primera))],
        "Clientes sin compras": cli[~cli["customer_id"].isin(cab["customer_id"])],
        "Órdenes sin líneas": cab[~cab["order_id"].isin(tablas["lineas"]["order_id"])],
        "Estado Devuelta sin importe devuelto": dev[(dev["estado"] == "Devuelta") & (dev["devuelto"] == 0)].reset_index(),
        "Ventas anteriores al alta del producto":
            datos.merge(tablas["productos"][["sku", "fecha_alta"]].rename(columns={"fecha_alta": "alta"}), on="sku")
            .loc[lambda x: x["fecha"] < pd.to_datetime(x["alta"]), ["order_id", "sku", "fecha", "alta"]],
    }
    st.dataframe(pd.DataFrame({"Control": list(controles), "Casos": [len(v) for v in controles.values()]}),
                 hide_index=True, width="stretch")
    for n, v in controles.items():
        if len(v):
            with st.expander(f"{n} ({len(v)})"):
                st.dataframe(v, hide_index=True, width="stretch")


def tab_gestion(datos_usd, costos_usd, df, costos, datos, tablas, ini, fin, moneda):
    v = st.radio("Sección", ["Presupuesto", "Detalle", "Calidad de datos"], horizontal=True, key="gestion")
    if v == "Presupuesto":
        _presupuesto(datos_usd, costos_usd)
    elif v == "Detalle":
        _detalle(df, costos, ini, fin, moneda)
    else:
        _calidad(datos, tablas)
