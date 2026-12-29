"""Cálculo de indicadores."""
import numpy as np
import pandas as pd

from src.config import (
    DPO,
    DSO,
)


def _pct(a, b):
    return float(a / b * 100) if b else 0.0


def _div(a, b):
    return float(a / b) if b else np.nan


def gastos_fijos_periodo(costos, inicio, fin):
    """Gastos fijos mensuales prorrateados por los días del periodo."""
    fijos = costos[costos["tipo_registro"] == "GASTO_FIJO"]
    total = 0.0
    for mes, valor in fijos.groupby("mes")["valor_usd"].sum().items():
        p = pd.Period(mes, freq="M")
        ini_m, fin_m = p.start_time, p.end_time.normalize()
        solape = (min(fin_m, fin) - max(ini_m, inicio)).days + 1
        if solape > 0:
            total += valor * solape / p.days_in_month
    return total


def calcular_metricas(df, costos, inicio, fin, share=1.0):
    """Calcula todos los KPI y tablas de apoyo del periodo. None si no hay datos.

    ``share`` es la participación del filtro activo dentro del total del
    periodo; escala los costos que no están a nivel de línea (gastos fijos
    e inventario).
    """
    if df.empty:
        return None

    brutos = df["ingresos_brutos"].sum()
    netos = df["ingresos_netos"].sum()
    devol = df["devolucion_usd"].sum()
    cogs = df["cogs"].sum()
    envio, fee, mkt = df["envio"].sum(), df["fee"].sum(), df["marketing"].sum()

    impuestos = df["impuestos"].sum()
    contribucion = netos - cogs - envio - fee - mkt - impuestos
    fijos = gastos_fijos_periodo(costos, inicio, fin) * share
    utilidad = contribucion - fijos

    ordenes = df["order_id"].nunique()
    clientes_u = df["customer_id"].nunique()
    nuevos = df.loc[
        (df["primera_compra"] >= inicio) & (df["primera_compra"] <= fin), "customer_id"
    ].nunique()
    margen_bruto_pct = _pct(netos - cogs, netos)
    cac = _div(mkt, nuevos)
    ltv = _div(contribucion + mkt, clientes_u)

    pagos = df[df["tipo"] == "Pago"]
    ordenes_por_cliente = df.groupby("customer_id")["order_id"].nunique()

    # Inventario promedio de los meses del periodo (escalado por el filtro).
    meses = [str(p) for p in pd.period_range(inicio, fin, freq="M")]
    inv = (
        costos[(costos["tipo_registro"] == "INVENTARIO") & costos["mes"].isin(meses)]
        .groupby("mes")["valor_usd"].sum()
    )
    inventario_prom = float(inv.mean() * share) if not inv.empty else 0.0
    dias = (fin - inicio).days + 1
    rotacion = _div(cogs * 365 / dias, inventario_prom)  # anualizada
    dio = _div(365, rotacion)

    # --- Por mes ---
    por_mes = df.groupby("mes").agg(
        bruto=("ingresos_brutos", "sum"),
        neto=("ingresos_netos", "sum"),
        devol=("devolucion_usd", "sum"),
        cogs=("cogs", "sum"),
        ordenes=("order_id", "nunique"),
    ).reset_index()
    por_mes["aov"] = por_mes["neto"] / por_mes["ordenes"]
    por_mes["tasa_devolucion"] = np.where(por_mes["bruto"] > 0,
                                          por_mes["devol"] / por_mes["bruto"] * 100, 0.0)
    inv_mes = (
        costos[costos["tipo_registro"] == "INVENTARIO"]
        .groupby("mes", as_index=False)["valor_usd"].sum()
        .rename(columns={"valor_usd": "inventario"})
    )
    inv_mes["inventario"] *= share
    por_mes = por_mes.merge(inv_mes, on="mes", how="left")
    inv_ok = por_mes["inventario"].fillna(0) > 0
    por_mes["rotacion"] = np.where(inv_ok, por_mes["cogs"] * 12 / por_mes["inventario"].where(inv_ok), 0.0)
    por_mes["dio"] = np.where(por_mes["rotacion"] > 0, 365 / por_mes["rotacion"].where(por_mes["rotacion"] > 0), 0.0)

    # --- Por canal ---
    por_canal = df.groupby("canal").agg(
        ingresos_netos=("ingresos_netos", "sum"), cogs=("cogs", "sum"),
        envio=("envio", "sum"), fee=("fee", "sum"), marketing=("marketing", "sum"), impuestos=("impuestos", "sum"),
    ).reset_index()
    por_canal["roas"] = np.where(por_canal["marketing"] > 0,
                                 por_canal["ingresos_netos"] / por_canal["marketing"].where(por_canal["marketing"] > 0), 0.0)
    por_canal["contribucion"] = (por_canal["ingresos_netos"] - por_canal["cogs"]
                                 - por_canal["envio"] - por_canal["fee"] - por_canal["marketing"] - por_canal["impuestos"])
    por_canal["margen_contrib_pct"] = np.where(por_canal["ingresos_netos"] > 0,
                                               por_canal["contribucion"] / por_canal["ingresos_netos"] * 100, 0.0)

    # --- Por SKU ---
    por_sku = df.groupby(["sku", "nombre_producto", "categoria"]).agg(
        ingresos_netos=("ingresos_netos", "sum"), cogs=("cogs", "sum"),
        envio=("envio", "sum"), fee=("fee", "sum"), marketing=("marketing", "sum"), impuestos=("impuestos", "sum"),
        unidades=("cantidad", "sum"),
    ).reset_index()
    por_sku["contribucion"] = (por_sku["ingresos_netos"] - por_sku["cogs"]
                               - por_sku["envio"] - por_sku["fee"] - por_sku["marketing"] - por_sku["impuestos"])
    por_sku["margen_contrib_pct"] = np.where(por_sku["ingresos_netos"] > 0,
                                             por_sku["contribucion"] / por_sku["ingresos_netos"] * 100, 0.0)

    return {
        "ingresos_brutos": float(brutos),
        "ingresos_netos": float(netos),
        "devoluciones": float(devol),
        "cogs": float(cogs),
        "impuestos": float(impuestos),
        "iva": float(df["iva"].sum()),
        "marketing": float(mkt),
        "gastos_fijos": float(fijos),
        "utilidad_neta": float(utilidad),
        "margen_bruto_pct": margen_bruto_pct,
        "margen_contrib_pct": _pct(contribucion, netos),
        "margen_neto_pct": _pct(utilidad, netos),
        "aov": _div(netos, ordenes),
        "roas": _div(pagos["ingresos_netos"].sum(), pagos["marketing"].sum()),
        "mer": _div(netos, mkt),
        "pct_publicidad": _pct(mkt, netos),
        "cac": cac,
        "ltv": ltv,
        "ltv_cac": _div(ltv, cac),
        "tasa_devolucion": _pct(devol, brutos),
        "nuevos_clientes": int(nuevos),
        "num_ordenes": int(ordenes),
        "num_clientes": int(clientes_u),
        "tasa_recompra": float((ordenes_por_cliente > 1).mean() * 100),
        "rotacion": rotacion,
        "dio": dio,
        "ccc": dio + DSO - DPO,
        "inventario_prom": inventario_prom,
        "por_canal": por_canal,
        "canales_pago": set(pagos["canal"]),
        "por_sku": por_sku,
        "por_mes": por_mes,
        "ordenes": df.drop_duplicates("order_id")[
            ["order_id", "customer_id", "mes", "mes_primera_compra"]
        ],
    }


def calcular_periodo(datos, costos, inicio, fin, categorias, ciudades, canal):
    """Aplica los filtros al rango de fechas y devuelve (df, métricas)."""
    base = datos[(datos["fecha"] >= inicio) & (datos["fecha"] <= fin)]
    mascara = base["categoria"].isin(categorias) & base["ciudad"].isin(ciudades)
    if canal:
        mascara &= base["canal"] == canal
    df = base[mascara]
    total = base["ingresos_brutos"].sum()
    share = float(df["ingresos_brutos"].sum() / total) if total else 0.0
    return df, calcular_metricas(df, costos, inicio, fin, share)
