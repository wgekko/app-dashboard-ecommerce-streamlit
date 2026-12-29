"""Carga y transformación de los CSV."""
import numpy as np
import os
import pandas as pd
import streamlit as st

from src.config import (
    DATA_DIR,
)


def _ruta(nombre_principal, nombre_alterno=None):
    """Devuelve la ruta de un CSV aceptando el nombre principal o el alterno."""
    carpetas = [DATA_DIR]
    for nombre in (nombre_principal, nombre_alterno):
        if not nombre:
            continue
        for carpeta in carpetas:
            ruta = os.path.join(carpeta, nombre)
            if os.path.exists(ruta):
                return ruta
    raise FileNotFoundError(
        f"No se encontró {nombre_principal!r}"
        + (f" ni {nombre_alterno!r}" if nombre_alterno else "")
        + f" en {DATA_DIR}"
    )


@st.cache_data(show_spinner=False)
def _leer_csv(ruta, modificado):
    """Carga un CSV y devuelve un DataFrame."""
    return pd.read_csv(ruta)


def load_csv(nombre_principal, nombre_alterno=None):
    """Recarga el CSV si el archivo cambió en disco."""
    ruta = _ruta(nombre_principal, nombre_alterno)
    return _leer_csv(ruta, os.path.getmtime(ruta))


@st.cache_data(show_spinner=False)
def procesar_datos(clientes, productos, canales, cabecera, lineas, costos, imp=(21.0, True, 2.5, 1.2)):
    """Une todas las tablas a nivel línea de orden y calcula importes por línea.

    Los costos de la orden (envío, fee) y el marketing mensual por canal se
    reparten entre las líneas proporcionalmente a su ingreso bruto, de modo
    que cualquier filtro (categoría, ciudad, canal, fechas) mantiene las
    cuentas cuadradas.
    """
    # Los tres maestros comparten nombres de columna con otras tablas.
    clientes = clientes.rename(columns={"nombre": "nombre_cliente"})
    productos = productos.rename(
        columns={"nombre": "nombre_producto", "estado": "estado_producto"}
    )

    cabecera = cabecera.copy()
    cabecera["fecha"] = pd.to_datetime(cabecera["fecha"])
    cabecera["mes"] = cabecera["fecha"].dt.strftime("%Y-%m")
    primera = cabecera.groupby("customer_id")["fecha"].transform("min")
    cabecera["primera_compra"] = primera
    cabecera["mes_primera_compra"] = primera.dt.strftime("%Y-%m")

    j = cabecera.merge(lineas, on="order_id", how="inner")
    j = j.merge(productos, on="sku", how="left")
    j = j.merge(clientes, on="customer_id", how="left")
    j = j.merge(canales, on="canal", how="left")

    j["ingresos_brutos"] = j["cantidad"] * j["precio_unitario_usd"]
    j["ingresos_netos"] = j["ingresos_brutos"] - j["descuento_usd"] - j["devolucion_usd"]
    j["cogs"] = j["cantidad"] * j["cogs_unitario_usd"]

    # Las devoluciones vuelven al stock: su costo no es COGS.
    vendido = (j["ingresos_brutos"] - j["descuento_usd"]).replace(0, np.nan)
    j["cogs"] *= 1 - (j["devolucion_usd"] / vendido).clip(0, 1).fillna(0)

    # Impuestos de Argentina.
    iva, incluido, iibb, idc = imp
    cobrado = j["ingresos_netos"] * (1 if incluido else 1 + iva / 100)
    j["ingresos_netos"] = cobrado / (1 + iva / 100)
    j["iva"] = cobrado - j["ingresos_netos"]
    j["impuestos"] = j["ingresos_netos"] * iibb / 100 + cobrado * idc / 100

    # Envío y fee de pago: por orden -> repartidos entre sus líneas.
    base_orden = j.groupby("order_id")["ingresos_brutos"].transform("sum")
    peso = (j["ingresos_brutos"] / base_orden.where(base_orden > 0)).fillna(0)
    j["envio"] = j["costo_envio_usd"] * peso
    j["fee"] = j["fee_pago_usd"] * peso

    # Marketing: por mes y canal -> repartido entre las líneas de ese mes/canal.
    mkt = (
        costos[costos["tipo_registro"] == "MARKETING"]
        .groupby(["mes", "canal"], as_index=False)["valor_usd"].sum()
        .rename(columns={"valor_usd": "mkt_mes_canal"})
    )
    j = j.merge(mkt, on=["mes", "canal"], how="left")
    base_mc = j.groupby(["mes", "canal"])["ingresos_brutos"].transform("sum")
    j["marketing"] = (
        j["mkt_mes_canal"].fillna(0) * j["ingresos_brutos"] / base_mc.where(base_mc > 0)
    ).fillna(0)
    return j.drop(columns=["mkt_mes_canal"])
