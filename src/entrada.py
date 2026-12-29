"""Carga con validación, preferencias, tipo de cambio e informe."""
import io
import json
import os
import urllib.request

import pandas as pd
import streamlit as st
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table

from src.config import BASE_DIR, DATA_DIR
from src.datos import load_csv

ARCHIVOS = {
    "clientes": "maestro-clientes.csv", "productos": "maestro-productos.csv",
    "canales": "maestro-canales.csv", "cabecera": "cabecera-de-ordenes.csv",
    "lineas": "lineas-de-ordenes.csv",
    "costos": "costos-contables-marketing-fijos-inventario.csv",
}
PREFS = os.path.join(BASE_DIR, "config_usuario.json")
TC = os.path.join(DATA_DIR, "tipo-de-cambio.csv")
URL_TC = "https://api.argentinadatos.com/v1/cotizaciones/dolares"
DINERO = ["ingresos_brutos", "descuento_usd", "devolucion_usd", "ingresos_netos", "cogs", "envio",
          "fee", "marketing", "iva", "impuestos"]


def validar(nuevas, ref):
    """Compara las tablas cargadas con las de referencia. Devuelve una lista de errores."""
    errores = []
    for k, df in nuevas.items():
        nombre = ARCHIVOS[k]
        faltan = sorted(set(ref[k].columns) - set(df.columns))
        if faltan:
            errores.append(f"{nombre}: faltan las columnas {', '.join(faltan)}")
            continue
        for col in ref[k].columns:
            if pd.api.types.is_numeric_dtype(ref[k][col]):
                v = pd.to_numeric(df[col], errors="coerce")
                if v.isna().sum() > ref[k][col].isna().sum() or (v < 0).any():
                    errores.append(f"{nombre}: {col} tiene vacíos, texto o negativos")
            elif col.startswith("fecha") and pd.to_datetime(df[col], errors="coerce", format="mixed").isna().any():
                errores.append(f"{nombre}: {col} tiene fechas inválidas")
    if errores:
        return errores
    t = {**ref, **nuevas}
    for k, col in [("cabecera", "order_id"), ("clientes", "customer_id"), ("productos", "sku")]:
        if t[k][col].duplicated().any():
            errores.append(f"{ARCHIVOS[k]}: {col} repetido")
    for hija, col, madre in [("lineas", "order_id", "cabecera"), ("lineas", "sku", "productos"),
                             ("cabecera", "customer_id", "clientes"), ("cabecera", "canal", "canales")]:
        n = (~t[hija][col].isin(t[madre][col])).sum()
        if n:
            errores.append(f"{ARCHIVOS[hija]}: {n} filas con {col} que no existe en {ARCHIVOS[madre]}")
    return errores


def cargar_tablas():
    ref = {k: load_csv(v) for k, v in ARCHIVOS.items()}
    with st.sidebar.expander(":material/upload_file: Cargar datos"):
        subidos = st.file_uploader("CSV con los mismos nombres que en data/", type="csv",
                                   accept_multiple_files=True)
        nuevas, errores = {}, []
        por_nombre = {v: k for k, v in ARCHIVOS.items()}
        for f in subidos or []:
            if f.name not in por_nombre:
                errores.append(f"{f.name}: nombre no reconocido")
                continue
            try:
                nuevas[por_nombre[f.name]] = pd.read_csv(f)
            except Exception as e:
                errores.append(f"{f.name}: no se pudo leer ({e})")
        errores += validar(nuevas, ref)
        if errores:
            st.error("No se cargaron los archivos:\n\n- " + "\n- ".join(errores))
        elif nuevas:
            st.success(f"{len(nuevas)} archivo(s) en uso durante esta sesión.")
            ref.update(nuevas)
        st.caption("Archivos esperados: " + ", ".join(ARCHIVOS.values()))
    return ref


def iniciar_preferencias():
    if "_prefs" in st.session_state:
        return
    st.session_state["_prefs"] = True
    try:
        with open(PREFS, encoding="utf-8") as f:
            p = json.load(f)
    except (OSError, ValueError):
        return
    st.session_state.update(p.get("impuestos", {}))
    st.session_state["umbrales_guardados"] = p.get("umbrales", {})


def guardar_preferencias():
    p = {"impuestos": {k: st.session_state[k] for k in ("iva", "incluido", "iibb", "idc", "gan")},
         "umbrales": st.session_state.get("umbrales_guardados", {})}
    with open(PREFS, "w", encoding="utf-8") as f:
        json.dump(p, f, indent=2)


def descargar_tc():
    pedido = urllib.request.Request(URL_TC, headers={"User-Agent": "dashboard-demo"})
    with urllib.request.urlopen(pedido, timeout=20) as r:
        t = pd.DataFrame(json.load(r))
    t.loc[t["casa"] == "oficial", ["fecha", "venta"]].to_csv(TC, index=False)


def convertir(datos, costos, tc):
    """Pasa a pesos: cada orden al cambio de su fecha, cada costo al promedio de su mes."""
    ini, fin = datos["fecha"].min(), datos["fecha"].max()
    s = tc.assign(fecha=pd.to_datetime(tc["fecha"])).set_index("fecha")["venta"].sort_index()
    margen = pd.Timedelta(days=7)
    if s.empty or s.index[0] > ini + margen or s.index[-1] < fin - margen:
        raise ValueError(f"El tipo de cambio no cubre del {ini:%d/%m/%Y} al {fin:%d/%m/%Y}.")
    diario = s.reindex(s.index.union(pd.date_range(ini, fin))).ffill().bfill()
    datos, costos = datos.copy(), costos.copy()
    f = datos["fecha"].map(diario)
    for c in DINERO:
        datos[c] = datos[c] * f
    mensual = diario.groupby(diario.index.strftime("%Y-%m")).mean()
    costos["valor_usd"] = costos["valor_usd"] * costos["mes"].astype(str).str[:7].map(mensual)
    return datos, costos


def informe_pdf(titulo, kpis, alertas, notas):
    est, buf = getSampleStyleSheet(), io.BytesIO()
    estilo = [("GRID", (0, 0), (-1, -1), 0.4, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP")]
    h = [Paragraph("Informe ejecutivo", est["Title"]), Paragraph(titulo, est["Normal"]), Spacer(1, 12),
         Table(kpis, colWidths=[260, 180], style=estilo), Spacer(1, 12),
         Paragraph("Alertas por impacto (no se suman entre sí)", est["Heading2"])]
    filas = [[Paragraph(str(a), est["BodyText"]), b] for a, b in alertas] or [["Sin alertas", ""]]
    h += [Table(filas, colWidths=[330, 110], style=estilo), Spacer(1, 12), Paragraph(notas, est["Italic"])]
    SimpleDocTemplate(buf).build(h)
    return buf.getvalue()
