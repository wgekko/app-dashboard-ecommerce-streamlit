"""Segmentación RFM de clientes y detección de anomalías."""
import pandas as pd
import numpy as np
from sklearn.cluster import KMeans, MiniBatchKMeans
from sklearn.ensemble import IsolationForest
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler


def segmentar(df, fin):
    """Agrupa clientes por recencia, frecuencia y valor. None si hay menos de 30."""
    g = df.groupby("customer_id")
    c = pd.DataFrame({
        "recencia": (fin - g["fecha"].max()).dt.days,
        "compras": df[df["ingresos_netos"] > 0.01].groupby("customer_id")["order_id"].nunique(),
        "valor": g["ingresos_netos"].sum(),
    }).fillna({"compras": 0})
    base = c[c["compras"] > 0]
    if len(base) < 30:
        return None
    X = StandardScaler().fit_transform(np.log1p(base))
    Modelo = MiniBatchKMeans if len(base) > 20000 else KMeans
    mejor = (-1, None)
    for k in range(2, 7):
        et = Modelo(k, n_init=10, random_state=0).fit_predict(X)
        if len(set(et)) < 2:
            continue
        s = silhouette_score(X, et, sample_size=min(3000, len(X)), random_state=0)
        if s > mejor[0]:
            mejor = (s, et)
    if mejor[1] is None:
        return None
    c["segmento"] = "Solo devoluciones"
    alto, usados = base["valor"].quantile(0.75), {}
    for et, grupo in base.groupby(mejor[1]):
        m = grupo.median()
        nombre = ("Activos" if m["recencia"] <= 90 else "En riesgo" if m["recencia"] <= 180 else "Inactivos")
        nombre += " recurrentes" if m["compras"] >= 2 else " de una compra"
        if m["valor"] >= alto:
            nombre += ", alto valor"
        usados[nombre] = usados.get(nombre, 0) + 1
        c.loc[grupo.index, "segmento"] = nombre + (f" ({usados[nombre]})" if usados[nombre] > 1 else "")
    return c, mejor[0]


def anomalias(df, ini, fin, umbral):
    """Semanas que se alejan de su mediana móvil y, con historia suficiente, días atípicos."""
    d = df.groupby("fecha").agg(ingresos=("ingresos_netos", "sum"), ordenes=("order_id", "nunique"),
                                bruto=("ingresos_brutos", "sum"), devol=("devolucion_usd", "sum"),
                                desc=("descuento_usd", "sum")).reindex(pd.date_range(ini, fin), fill_value=0)
    w = d.resample("W-SUN").sum()
    w = w[(w.index - pd.Timedelta(days=6) >= ini) & (w.index <= fin)]
    w["devolución %"] = (w["devol"] / w["bruto"].replace(0, np.nan) * 100).fillna(0)
    filas = []
    if len(w) >= 8:
        for col in ["ingresos", "ordenes", "devolución %"]:
            base = w[col].rolling(9, center=True, min_periods=4).median()
            r = w[col] - base
            escala = 1.4826 * (r - r.median()).abs().median()
            if escala > 0:
                z = r / escala
                for f in w.index[z.abs() > umbral]:
                    filas.append({"semana hasta": f.date(), "métrica": col, "valor": round(w[col][f], 1),
                                  "esperado": round(base[f], 1), "desvío (z)": round(z[f], 1)})
    dias = None
    if len(d) >= 180:
        X = pd.DataFrame({"ingresos": d["ingresos"], "ordenes": d["ordenes"],
                          "devolucion": d["devol"] / d["bruto"].replace(0, np.nan),
                          "descuento": d["desc"] / d["bruto"].replace(0, np.nan)}).fillna(0)
        marca = IsolationForest(contamination=0.03, random_state=0).fit_predict(X)
        dias = X[marca == -1].round(2)
    return w, pd.DataFrame(filas), dias
