"""Simulador, cascada/PVM, retención y devoluciones."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import statsmodels.formula.api as smf
from statsmodels.stats.multitest import multipletests

VARS = ["Precio", "Costo de mercadería", "Gastos fijos", "Devoluciones", "Publicidad"]


def usd(v):
    return f"{'-' if v < 0 else ''}{st.session_state.get('moneda', 'USD')} {abs(v):,.0f}"


def base_simulacion(df, fijos):
    b = df[["ingresos_netos", "cogs", "envio", "fee", "marketing", "impuestos"]].sum().to_dict()
    vendido = df["ingresos_brutos"].sum() - df["descuento_usd"].sum()
    b.update(fijos=fijos, tasa=df["devolucion_usd"].sum() / vendido if vendido else 0)
    return b


def simular(b, p=0, c=0, g=0, r=0, a=0, ep=-1.0, ea=0.1):
    """Resultado antes de Ganancias. p, c, g, r, a son cambios relativos (0.1 = +10%)."""
    q = (1 + p) ** ep * (1 + a) ** ea
    queda = (1 - np.clip(b["tasa"] * (1 + r), 0, 1)) / max(1 - b["tasa"], 1e-9)
    netos = b["ingresos_netos"] * (1 + p) * q * queda
    impuestos = b["impuestos"] * netos / b["ingresos_netos"] if b["ingresos_netos"] else 0
    return (netos - b["cogs"] * (1 + c) * q * queda - b["envio"] * q - b["fee"] * (1 + p) * q
            - b["marketing"] * (1 + a) - impuestos - b["fijos"] * (1 + g))


def pvm(df, a, b):
    """Separa el cambio de ventas entre los meses a y b en volumen, mezcla y precio."""
    x = df.assign(u=df["cantidad"] * (1 - (df["devolucion_usd"] / (df["ingresos_brutos"] - df["descuento_usd"])
                                          .replace(0, np.nan)).clip(0, 1).fillna(0)))
    t = x[x["mes"].isin([a, b])].groupby(["sku", "mes"])[["u", "ingresos_netos"]].sum().unstack(fill_value=0)
    q0, q1 = t[("u", a)], t[("u", b)]
    v0, v1 = t[("ingresos_netos", a)], t[("ingresos_netos", b)]
    if q0.sum() == 0:
        return None
    p0 = (v0 / q0.replace(0, np.nan)).fillna(v1 / q1.replace(0, np.nan)).fillna(0)
    medio, ref = v0.sum() / q0.sum(), (q1 * p0).sum()
    return {"Volumen": (q1.sum() - q0.sum()) * medio, "Mezcla": ref - q1.sum() * medio,
            "Precio neto": v1.sum() - ref}


def kaplan_meier(t, evento):
    d = pd.DataFrame({"t": t, "e": evento}).groupby("t")["e"].agg(["sum", "size"])
    riesgo = d["size"][::-1].cumsum()[::-1]
    s = (1 - d["sum"] / riesgo).cumprod()
    var = (d["sum"] / (riesgo * (riesgo - d["sum"]).replace(0, np.nan))).fillna(0).cumsum()
    ee = s * np.sqrt(var)
    return pd.DataFrame({"recompra": 1 - s, "bajo": (1 - s - 1.96 * ee).clip(0, 1),
                         "alto": (1 - s + 1.96 * ee).clip(0, 1)}, index=d.index)


def ver_simulador(df, m, pintar):
    if df.empty:
        return
    b = base_simulacion(df, m["gastos_fijos"])
    cols = st.columns(5)
    cambios = [col.slider(f"{n} (%)", -80, 100, 0, 5) / 100 for col, n in zip(cols, VARS)]
    c1, c2, c3 = st.columns(3)
    ep = c1.number_input("Elasticidad precio (supuesto)", -5.0, 0.0, -1.0, 0.1)
    ea = c2.number_input("Elasticidad publicidad (supuesto)", 0.0, 1.0, 0.1, 0.05)
    amp = c3.slider("Variación para sensibilidad (%)", 5, 30, 10, 5) / 100
    st.caption("Las elasticidades no salen de tus datos. Pruébalas: cambian la conclusión sobre precio y publicidad.")
    esc = simular(b, *cambios, ep=ep, ea=ea)
    k1, k2, k3 = st.columns(3)
    k1.metric("Resultado actual", usd(simular(b)))
    k2.metric("Resultado del escenario", usd(esc))
    fijos = b["fijos"] * (1 + cambios[2])
    contrib = esc + fijos
    k3.metric("Recorte de fijos para no perder",
              "Ninguno" if esc >= 0 else ("No alcanza" if contrib < 0 else f"{(1 - contrib / fijos) * 100:.1f}%"))

    filas = []
    for i, n in enumerate(VARS):
        v = []
        for signo in (-1, 1):
            x = list(cambios)
            x[i] = (1 + x[i]) * (1 + signo * amp) - 1
            v.append(simular(b, *x, ep=ep, ea=ea) - esc)
        filas.append((n, *v))
    filas.sort(key=lambda f: abs(f[2] - f[1]))
    fig = go.Figure()
    for j, etiqueta, color in ((1, f"−{amp:.0%}", "#F59C40"), (2, f"+{amp:.0%}", "#4098F5")):
        fig.add_bar(y=[f[0] for f in filas], x=[f[j] for f in filas], orientation="h",
                    name=etiqueta, marker_color=color)
    fig.update_layout(barmode="relative", title="Tornado: cambio en el resultado ")
    pintar(fig, "tornado")

    inc = st.slider("Incertidumbre Monte Carlo (± %)", 5, 30, 10, 5) / 100
    rng = np.random.default_rng(0)
    xs = [(1 + c) * (1 + rng.triangular(-inc, 0, inc, 10000)) - 1 for c in cambios]
    res = simular(b, *xs, ep=ep * rng.uniform(.5, 1.5, 10000), ea=ea * rng.uniform(.5, 1.5, 10000))
    p10, p50, p90 = np.percentile(res, [10, 50, 90])
    for col, n, v in zip(st.columns(4), ["P10", "Mediana", "P90", "Prob. de ganar"],
                         [usd(p10), usd(p50), usd(p90), f"{(res > 0).mean():.1%}"]):
        col.metric(n, v)
    n, bordes = np.histogram(res, 40)
    fig = go.Figure(go.Bar(x=(bordes[:-1] + bordes[1:]) / 2, y=n))
    fig.update_layout(title="10.000 escenarios (variables independientes)")
    pintar(fig, "montecarlo")


def ver_cascada(df, datos, m, pintar):
    if df.empty:
        return
    brutos, desc, dev, netos = (df[c].sum() for c in
                                ["ingresos_brutos", "descuento_usd", "devolucion_usd", "ingresos_netos"])
    pasos = [("Ventas brutas", brutos), ("Descuentos", -desc), ("Devoluciones", -dev),
             ("IVA", -(brutos - desc - dev - netos))]
    pasos += [(n, -df[c].sum()) for n, c in [("Mercadería", "cogs"), ("Envío", "envio"),
              ("Comisiones", "fee"), ("IIBB y déb/créd", "impuestos"), ("Publicidad", "marketing")]]
    pasos.append(("Gastos fijos", -m["gastos_fijos"]))
    fig = go.Figure(go.Waterfall(x=[p[0] for p in pasos] + ["Resultado"], y=[p[1] for p in pasos] + [0],
                                 measure=["absolute"] + ["relative"] * (len(pasos) - 1) + ["total"]))
    fig.update_layout(title="De la venta bruta al resultado ")
    pintar(fig, "cascada")

    st.markdown("#### Precio, volumen y mezcla")
    meses = sorted(datos["mes"].unique())
    if len(meses) < 2:
        st.info("Se necesitan dos meses.")
        return
    c1, c2 = st.columns(2)
    a = c1.selectbox("Mes base", meses, index=len(meses) - 2)
    b = c2.selectbox("Mes a comparar", meses, index=len(meses) - 1)
    r = pvm(datos, a, b)
    if r is None:
        st.info("El mes base no tiene ventas.")
        return
    fig = go.Figure(go.Waterfall(x=list(r) + ["Cambio total"], y=list(r.values()) + [0],
                                 measure=["relative"] * 3 + ["total"]))
    pintar(fig, "pvm")
    st.caption("Ventas netas sin IVA, con los filtros de categoría, ciudad y canal. "
               "El precio neto incluye los cambios en descuentos.")


def ver_retencion(df, m, fin, pintar):
    if df.empty:
        return
    x = df.assign(n=df["fecha"].dt.year * 12 + df["fecha"].dt.month,
                  contrib=df["ingresos_netos"] - df["cogs"] - df["envio"] - df["fee"] - df["impuestos"])
    x["cohorte"] = x.groupby("customer_id")["n"].transform("min")
    x["edad"] = x["n"] - x["cohorte"]
    ult = fin.year * 12 + fin.month
    tam = x.groupby("cohorte")["customer_id"].nunique()
    edades = range(ult - tam.index.min() + 1)

    def tabla(s):
        t = s.unstack().reindex(index=tam.index, columns=edades).fillna(0)
        return t.where(np.add.outer(tam.index.to_numpy(), np.array(edades)) <= ult).div(tam, axis=0)

    ret = tabla(x.groupby(["cohorte", "edad"])["customer_id"].nunique()) * 100
    etiquetas = [f"{(c - 1) // 12}-{(c - 1) % 12 + 1:02d} (n={tam[c]})" for c in tam.index]
    fig = go.Figure(go.Heatmap(z=ret.iloc[:, 1:].values, x=list(edades)[1:], y=etiquetas,
                               colorscale="Blues", colorbar=dict(title="%")))
    fig.update_layout(title="Cohortes: % que compra N meses después")
    fig.update_yaxes(autorange="reversed")
    pintar(fig, "cohortes")

    f = x[["customer_id", "fecha"]].drop_duplicates().sort_values(["customer_id", "fecha"])
    primera = f.groupby("customer_id")["fecha"].first()
    segunda = f[f.groupby("customer_id").cumcount() == 1].set_index("customer_id")["fecha"]
    t = (segunda.reindex(primera.index).fillna(fin) - primera).dt.days
    km = kaplan_meier(t.values, primera.index.isin(segunda.index).astype(int))
    fig = go.Figure()
    for col, nombre in [("recompra", "Probabilidad de recompra"), ("bajo", "IC 95% inferior"),
                        ("alto", "IC 95% superior")]:
        fig.add_scatter(x=km.index, y=km[col] * 100, name=nombre, mode="lines",
                        line=dict(shape="hv", dash="solid" if col == "recompra" else "dot"))
    fig.update_layout(title="Kaplan-Meier: % que ya volvió a comprar, por días")
    pintar(fig, "km")

    contrib = tabla(x.groupby(["cohorte", "edad"])["contrib"].sum())
    ltv = contrib.mean().mul(1).copy()
    ltv[:] = [np.average(contrib[k].dropna(), weights=tam[contrib[k].notna()]) for k in edades]
    ltv = ltv.cumsum()
    cols = st.columns(4)
    for col, k in zip(cols, [3, 6, len(ltv)]):
        if k <= len(ltv):
            col.metric(f"LTV observado a {k} meses", usd(ltv.iloc[k - 1]))
    cols[3].metric("CAC del periodo filtrado", "Sin datos" if pd.isna(m["cac"]) else usd(m['cac']))
    st.caption("Contribución antes de publicidad. Los meses más lejanos se apoyan en pocas cohortes.")


def modelo_devoluciones(df):
    x = df.assign(devuelta=(df["devolucion_usd"] > 0).astype(int),
                  desc10=df["descuento_usd"] / df["ingresos_brutos"].replace(0, np.nan) * 10).dropna(subset=["desc10"])
    terminos, k = ["desc10"], 2
    for col in ["canal", "nombre_producto", "ciudad"]:
        if x[col].nunique() > 1:
            terminos.append(f"C({col}, Treatment({x[col].mode()[0]!r}))")
            k += x[col].nunique() - 1
    if min(x["devuelta"].sum(), (1 - x["devuelta"]).sum()) < 10 * k:
        return None
    return smf.logit("devuelta ~ " + " + ".join(terminos), x).fit(disp=0, maxiter=100)


def ver_devoluciones(df, ini, fin, pintar):
    if df.empty:
        return
    try:
        r = modelo_devoluciones(df)
    except Exception as e:  # separación perfecta o matriz singular
        st.warning(f"No se pudo ajustar la regresión: {e}")
        r = None
    else:
        if r is None:
            st.info("Hay pocas devoluciones para estimar tantos factores. Amplía los filtros.")
    if r is not None and not r.mle_retvals["converged"]:
        st.warning("La regresión no convergió; no se muestran resultados.")
    elif r is not None:
        ic = np.exp(r.conf_int()).drop("Intercept")
        t = pd.DataFrame({"odds ratio": np.exp(r.params.drop("Intercept")), "IC bajo": ic[0], "IC alto": ic[1]})
        t["p ajustado (Holm)"] = multipletests(r.pvalues.drop("Intercept"), method="holm")[1]
        t.index = [i.split("[T.")[-1].rstrip("]") if "[T." in i else "Descuento (+10 puntos)" for i in t.index]
        claros = t[t["p ajustado (Holm)"] < 0.05]
        if claros.empty:
            st.info("Ningún factor se asocia claramente con las devoluciones.")
        else:
            st.success("Factores con asociación clara: " + ", ".join(claros.index))
        st.dataframe(t.round(3), width="stretch")
        st.caption("Odds ratio mayor que 1: más devoluciones que la categoría de referencia (la más frecuente). "
                   "Asociación no prueba causa.")

    o = df.groupby("order_id").agg(fecha=("fecha", "first"), dev=("devolucion_usd", "sum"))
    semanal = len(o) / max((fin - ini).days / 7, 1) >= 30
    g = (o["dev"] > 0).groupby(o["fecha"].dt.to_period("W" if semanal else "M")).agg(["mean", "size"])
    g = g[(g.index.start_time >= ini) & (g.index.end_time.normalize() <= fin)]
    if len(g) < 8:
        st.info("Se necesitan al menos 8 periodos completos para el gráfico de control.")
        return
    p = (g["mean"] * g["size"]).sum() / g["size"].sum()
    s = 3 * np.sqrt(p * (1 - p) / g["size"])
    lado = np.sign(g["mean"] - p)
    racha = lado.groupby((lado != lado.shift()).cumsum()).transform("size") >= 8
    senal = (g["mean"] > p + s) | (g["mean"] < p - s) | racha
    f = g.index.end_time.normalize()
    fig = go.Figure()
    for y, n in [(g["mean"], "% de órdenes devueltas"), (p + s, "Límite superior"), ((p - s).clip(0), "Límite inferior")]:
        fig.add_scatter(x=f, y=y * 100, name=n, mode="lines")
    fig.add_scatter(x=f[senal], y=g["mean"][senal] * 100, mode="markers", name="Señal",
                    marker=dict(size=12, color="#F53F4C"))
    fig.add_hline(y=p * 100, line_dash="dash")
    fig.update_layout(title=f"Gráfico de control p ({'semanal' if semanal else 'mensual'})")
    pintar(fig, "control")
    st.caption(f"{int(senal.sum())} señales: fuera de 3 sigmas o 8 periodos seguidos del mismo lado.")


def mostrar(df, filtrado, m, ini, fin, pintar):
    st.subheader(":material/science: Análisis avanzado")
    v = st.radio("Herramienta", ["Simulador", "Cascada y PVM", "Retención", "Devoluciones"], horizontal=True, key="herramienta")
    if v == "Simulador":
        ver_simulador(df, m, pintar)
    elif v == "Cascada y PVM":
        ver_cascada(df, filtrado, m, pintar)
    elif v == "Retención":
        ver_retencion(filtrado, m, fin, pintar)
    else:
        ver_devoluciones(filtrado, ini, fin, pintar)
