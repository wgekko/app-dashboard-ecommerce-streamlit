"""Rutas, constantes y estilos."""
import os


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# Carpeta de los CSV; se puede cambiar con la variable de entorno DATA_DIR.
DATA_DIR = os.environ.get("DATA_DIR", os.path.join(BASE_DIR, "data"))


DSO = 5


DPO = 30


PALETA = ["#4098F5", "#1EC06A", "#F59C40", "#F53F4C", "#9D7BFF", "#2DD4BF", "#E6EDF5"]


CSS = """
<style>
div[class*='st-key-kpi'] {
    background-color: #172233;
    border: 1px solid #2A3A52;
    border-radius: 10px;
    padding: 1rem;
    }
[data-testid="stMetricValue"] { font-variant-numeric: tabular-nums; }
</style>
"""


UMBRALES_BASE = {
    "margen_bruto_pct": {"valor": 35, "direccion": "min", "formato": "{:.1f}", "sufijo": "%"},
    "margen_contrib_pct": {"valor": 25, "direccion": "min", "formato": "{:.1f}", "sufijo": "%"},
    "margen_neto_pct": {"valor": 15, "direccion": "min", "formato": "{:.1f}", "sufijo": "%"},
    "ltv_cac": {"valor": 3, "direccion": "min", "formato": "{:.2f}", "sufijo": "x"},
    "roas": {"valor": 3, "direccion": "min", "formato": "{:.2f}", "sufijo": "x"},
    "mer": {"valor": 3, "direccion": "min", "formato": "{:.2f}", "sufijo": "x"},
    "pct_publicidad": {"valor": 15, "direccion": "max", "formato": "{:.1f}", "sufijo": "%"},
    "tasa_devolucion": {"valor": 5, "direccion": "max", "formato": "{:.1f}", "sufijo": "%"},
    "tasa_recompra": {"valor": 20, "direccion": "min", "formato": "{:.1f}", "sufijo": "%"},
    "rotacion": {"valor": 2, "direccion": "min", "formato": "{:.2f}", "sufijo": "x"},
    "dio": {"valor": 60, "direccion": "max", "formato": "{:.1f}", "sufijo": " días"},
    "ccc": {"valor": 90, "direccion": "max", "formato": "{:.1f}", "sufijo": " días"},
}


ETIQUETAS_UMBRAL = {
    "margen_bruto_pct": "Margen bruto % (mín.)",
    "margen_contrib_pct": "Margen contribución % (mín.)",
    "margen_neto_pct": "Margen neto % (mín.)",
    "ltv_cac": "LTV : CAC (mín.)",
    "roas": "ROAS (mín.)",
    "mer": "MER (mín.)",
    "pct_publicidad": "% ingresos en publicidad (máx.)",
    "tasa_devolucion": "Tasa de devolución % (máx.)",
    "tasa_recompra": "Tasa de recompra % (mín.)",
    "rotacion": "Rotación de inventario (mín.)",
    "dio": "DIO en días (máx.)",
    "ccc": "CCC en días (máx.)",
}


ICONOS_SECCION = {
    "Ventas e ingresos": ":material/payments:",
    "Rentabilidad": ":material/trending_up:",
    "Clientes y marketing": ":material/group:",
    "Flujo de caja e inventario": ":material/inventory_2:",
}
