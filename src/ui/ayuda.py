"""Interfaz: ayuda."""
import streamlit as st

from src.config import (
    DPO,
    DSO,
    ICONOS_SECCION,
)
from src.ui.umbrales import (
    UMBRALES,
    _umbral_corto,
)


def boton_ayuda():
    """Botón superior que abre el modal de ayuda."""
    col_izq, col_der = st.columns([9, 1])
    with col_der:
        if st.button(":material/help: Ayuda", width="stretch"):
            mostrar_ayuda()
    return col_izq


@st.dialog(":material/help: Guía de indicadores", width="large")
def mostrar_ayuda():
    """Modal con el significado de cada indicador, su fórmula y su umbral."""
    st.markdown(
        "Cada indicador responde una pregunta concreta del negocio. Aquí tienes "
        "qué significa en palabras simples, cómo se calcula y el umbral con el "
        "que el tablero lo marca en rojo. Los umbrales se pueden cambiar en el "
        "botón **Configurar umbrales** de la barra lateral."
    )

    secciones = [
        ("Ventas e ingresos", [
            ("Ingresos brutos",
             "Todo lo que facturamos antes de descuentos y devoluciones. Es el "
             "tamaño de la venta, no el dinero que finalmente entra.",
             r"$\sum \text{cantidad} \times \text{precio unitario}$", None),
            ("Ingresos netos",
             "El dinero que realmente ingresa por ventas: ya descontados los "
             "descuentos que dimos y lo que devolvieron los clientes.",
             r"$\text{Brutos} - \text{descuentos} - \text{devoluciones} - \text{IVA}$", None),
            ("AOV",
             "Ticket promedio. Cuánto gasta en promedio cada compra. Si sube "
             "sin caer el número de órdenes, el negocio está vendiendo mejor.",
             r"$\frac{\text{Ingresos netos}}{\text{N.º de órdenes}}$", None),
            ("Tasa de devolución",
             "Qué parte de lo facturado termina devuelto. Cada devolución "
             "cuesta logística, reposición y a veces mercancía perdida.",
             r"$\frac{\text{Devoluciones}}{\text{Ingresos brutos}} \times 100$", "tasa_devolucion"),
            ("Órdenes",
             "Cuántas compras distintas se hicieron en el periodo.",
             r"$\text{Conteo de } \texttt{order\_id} \text{ únicos}$", None),
            ("Clientes únicos",
             "Cuántas personas distintas compraron al menos una vez.",
             r"$\text{Conteo de } \texttt{customer\_id} \text{ únicos}$", None),
        ]),
        ("Rentabilidad", [
            ("COGS",
             "El costo directo de la mercancía vendida: lo que nos cuesta "
             "comprar o producir lo que salió del almacén. No incluye "
             "publicidad ni gastos del negocio.",
             r"$\sum \text{cantidad} \times \text{costo unitario}$", None),
            ("Margen bruto %",
             "De cada 100 dólares vendidos, cuántos quedan después de pagar la "
             "mercancía. Es el primer filtro: si es bajo, poco queda para "
             "operar y crecer.",
             r"$\frac{\text{Ingresos netos} - \text{COGS}}{\text{Ingresos netos}} \times 100$",
             "margen_bruto_pct"),
            ("Margen de contribución %",
             "De cada 100 dólares vendidos, cuántos quedan después de la "
             "mercancía y de los costos variables de vender (envío, comisión "
             "de pago y publicidad). Es lo que aporta cada venta al negocio.",
             r"$\frac{\text{Netos} - \text{COGS} - \text{envío} - \text{fee} - \text{marketing} - \text{impuestos}}{\text{Netos}} \times 100$",
             "margen_contrib_pct"),
            ("Margen neto %",
             "La ganancia final: de cada 100 dólares vendidos, cuántos quedan "
             "después de absolutamente todos los costos, incluidos los gastos "
             "fijos. Es la rentabilidad real del negocio.",
             r"$\frac{\text{Utilidad neta}}{\text{Ingresos netos}} \times 100$", "margen_neto_pct"),
            ("Utilidad neta",
             "El dinero que gana el negocio en el periodo, en dólares. Es lo que "
             "queda para reinvertir, pagar deuda o repartir.",
             r"$\text{Contribución} - \text{gastos fijos}$", None),
            ("Gastos fijos",
             "Costos que se pagan aunque no se venda: arriendo, sueldos "
             "administrativos, servicios. Presionan la rentabilidad cuando "
             "las ventas bajan.",
             r"$\sum \texttt{GASTO\_FIJO} \text{ prorrateado por días}$", None),
            ("SKU",
             "Código único de cada producto. Sirve para comparar qué "
             "referencias aportan más dinero y cuáles destruyen margen.",
             "Identificador del maestro de productos", None),
        ]),
        ("Clientes y marketing", [
            ("Clientes nuevos",
             "Personas que compraron por primera vez en el periodo. Es el "
             "motor del crecimiento, pero también el que más dinero cuesta.",
             "Clientes cuya primera compra cae dentro del periodo", None),
            ("CAC",
             "Costo de adquisición de cliente: cuánto dinero de marketing hay "
             "que gastar, en promedio, para conseguir un cliente nuevo. Si "
             "sube mucho, crecer se vuelve caro.",
             r"$\frac{\text{Marketing total}}{\text{Clientes nuevos}}$", None),
            ("LTV",
             "Valor de vida del cliente: cuánto margen deja un cliente, en "
             "promedio, durante su relación con el negocio. Es lo que podemos "
             "permitirnos gastar para conseguirlo.",
             r"$\frac{\text{Netos} - \text{COGS} - \text{envío} - \text{fee} - \text{impuestos}}{\text{Clientes}}$", None),
            ("LTV : CAC",
             "Cuántas veces el valor del cliente supera lo que costó "
             "conseguirlo. Por debajo de 3 el crecimiento se paga con caja "
             "del negocio y no se sostiene en el tiempo.",
             r"$\frac{\text{LTV}}{\text{CAC}}$", "ltv_cac"),
            ("ROAS",
             "Retorno de la publicidad: cuántos dólares de ingreso neto genera "
             "cada peso invertido en anuncios. Un ROAS de 3 significa que "
             "cada peso invertido devuelve tres en ventas.",
             r"$\frac{\text{Ingresos netos (canales de pago)}}{\text{Gasto en esos canales}}$", "roas"),
            ("MER",
             "Eficiencia global de marketing: igual que el ROAS, pero mira "
             "todo el gasto de marketing, no solo el de anuncios. Es la "
             "medida más honesta de cuánto rinde el área.",
             r"$\frac{\text{Ingresos netos}}{\text{Marketing total}}$", "mer"),
            ("% ingresos en publicidad",
             "Qué parte de lo que vendemos se consume en marketing. Si crece "
             "más rápido que las ventas, la rentabilidad se deteriora.",
             r"$\frac{\text{Marketing total}}{\text{Ingresos netos}} \times 100$", "pct_publicidad"),
            ("Tasa de recompra",
             "Qué porcentaje de los compradores vuelve a comprar. Una tasa "
             "alta significa que el negocio no depende solo de conseguir "
             "clientes nuevos.",
             r"$\frac{\text{Clientes con} > 1 \text{ orden}}{\text{Clientes con} \geq 1 \text{ orden}} \times 100$",
             "tasa_recompra"),
        ]),
        ("Flujo de caja e inventario", [
            ("Rotación de inventario",
             "Cuántas veces al año el inventario se vende y se repone. Más "
             "rotación significa menos dinero dormido en bodega.",
             r"$\frac{\text{COGS anualizado}}{\text{Inventario promedio}}$", "rotacion"),
            ("DIO",
             "Días de inventario: cuántos días tarda en venderse lo que está "
             "en bodega. Mientras más alto, más caja inmovilizada.",
             r"$\frac{365}{\text{Rotación}}$", "dio"),
            ("DSO",
             "Días de cobro: cuánto tarda el negocio en recibir el dinero de "
             "una venta. En e-commerce suele ser bajo porque el pago es "
             "inmediato; aquí es un supuesto declarado.",
             "Días promedio entre la venta y el cobro", None),
            ("DPO",
             "Días de pago: cuánto tarda el negocio en pagar a sus "
             "proveedores. Financiarse con el proveedor alivia la caja.",
             "Días promedio entre la compra y el pago", None),
            ("CCC",
             "Ciclo de conversión de caja: los días que el dinero queda "
             "atrapado entre que se paga la mercancía y se cobra la venta. "
             "Mientras más corto, más sano el flujo de caja.",
             r"$\text{DIO} + \text{DSO} - \text{DPO}$", "ccc"),
            ("Inventario promedio",
             "Valor medio del inventario disponible en el periodo. Es caja "
             "convertida en producto esperando venderse.",
             "Promedio del valor de inventario del periodo", None),
        ]),
    ]

    for titulo, filas in secciones:
        st.markdown(f"### {ICONOS_SECCION.get(titulo, '')} {titulo}")
        lineas = [
            "| Indicador | Qué significa | Cómo se calcula | Umbral |",
            "|---|---|---|---|",
        ]
        for nombre, significado, formula, clave in filas:
            umbral = _umbral_corto(clave) if clave in UMBRALES else "Sin umbral"
            lineas.append(f"| **{nombre}** | {significado} | {formula} | {umbral} |")
        st.markdown("\n".join(lineas))

    st.caption(
        f"Supuestos del CCC: DSO = {DSO} días y DPO = {DPO} días "
        "(declarados en el código). Los umbrales mostrados son los vigentes en "
        "esta sesión y se editan en la barra lateral."
    )
