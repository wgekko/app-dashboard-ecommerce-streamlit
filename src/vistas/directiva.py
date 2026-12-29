"""Interfaz: directiva."""
import streamlit as st

from src.config import (
    DPO,
    DSO,
)
from src.ui.componentes import (
    _delta,
    _md_moneda,
    kpi_card,
)
from src.ui.umbrales import (
    UMBRALES,
)


def tab_directiva(m, m_prev):
    """Vista Directiva: solo lo esencial para un directivo."""
    st.subheader(":material/monitoring: Vista Directiva")
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    kpi_card(c1, "Ingresos netos", m["ingresos_netos"],
             _delta(m["ingresos_netos"], m_prev["ingresos_netos"]),
             "${:,.0f}", help_text="Ingresos brutos − descuentos − devoluciones, sin IVA.")
    kpi_card(c2, "Margen bruto %", m["margen_bruto_pct"],
             _delta(m["margen_bruto_pct"], m_prev["margen_bruto_pct"]),
             "{:.1f}", "%", help_text="(Ingresos netos − COGS) / Ingresos netos.",
             clave_umbral="margen_bruto_pct")
    kpi_card(c3, "Margen contribución %", m["margen_contrib_pct"],
             _delta(m["margen_contrib_pct"], m_prev["margen_contrib_pct"]),
             "{:.1f}", "%",
             help_text="Neto − COGS − envío − fee − marketing − impuestos.",
             clave_umbral="margen_contrib_pct")
    kpi_card(c4, "Margen neto %", m["margen_neto_pct"],
             _delta(m["margen_neto_pct"], m_prev["margen_neto_pct"]),
             "{:.1f}", "%",
             help_text="Utilidad neta / Ingresos netos.",
             clave_umbral="margen_neto_pct")
    kpi_card(c5, "AOV", m["aov"],
             _delta(m["aov"], m_prev["aov"]),
             "${:,.0f}", help_text="Ingresos netos / número de órdenes.")
    kpi_card(c6, "ROAS", m["roas"],
             _delta(m["roas"], m_prev["roas"]),
             "{:.2f}", "x",
             help_text="Ingresos netos de canales de pago / gasto en esos canales.",
             clave_umbral="roas")

    resumen_directivo(m, m_prev)


def resumen_directivo(m, m_prev):
    """Cruza varias métricas y redacta un diagnóstico para el directivo:
    qué está mal, qué significa y qué podría hacerse.

    Los textos llevan "$" sin escapar; se escapan una sola vez al mostrarlos.
    """
    criticos, avisos, fortalezas = [], [], []

    # 1) Cadena de márgenes: bruto -> contribución -> neto.
    fallas = []
    if m["margen_bruto_pct"] < UMBRALES["margen_bruto_pct"]["valor"]:
        fallas.append(f"margen bruto {m['margen_bruto_pct']:.1f}%")
    if m["margen_contrib_pct"] < UMBRALES["margen_contrib_pct"]["valor"]:
        fallas.append(f"margen de contribución {m['margen_contrib_pct']:.1f}%")
    if m["margen_neto_pct"] < UMBRALES["margen_neto_pct"]["valor"]:
        fallas.append(f"margen neto {m['margen_neto_pct']:.1f}%")
    if fallas:
        destino = criticos if len(fallas) >= 2 or m["utilidad_neta"] < 0 else avisos
        destino.append((
            "La rentabilidad no llega al umbral",
            "Los indicadores muestran " + ", ".join(fallas)
            + f", con una utilidad neta de {'-' if m['utilidad_neta'] < 0 else ''}${abs(m['utilidad_neta']):,.0f}. "
            "El negocio vende, pero retiene poco de cada venta.",
            "Revisar primero el margen de contribución: precio, costo de "
            "mercancía y peso de la publicidad. Los gastos fijos se atacan "
            "después, porque recortarlos no arregla un margen variable débil.",
        ))
    else:
        fortalezas.append((
            "Los tres márgenes están dentro de lo esperado",
            f"Bruto {m['margen_bruto_pct']:.1f}%, contribución "
            f"{m['margen_contrib_pct']:.1f}% y neto {m['margen_neto_pct']:.1f}%. "
            "La estructura de costos deja espacio para crecer sin perder dinero.",
            "Usar ese espacio para invertir en los canales y SKU con mejor "
            "retorno, en lugar de recortar costos.",
        ))

    # 2) Eficiencia de marketing y economía del cliente.
    if m["ltv_cac"] < UMBRALES["ltv_cac"]["valor"]:
        criticos.append((
            "Captar clientes cuesta más de lo que devuelven",
            f"El LTV : CAC es {m['ltv_cac']:.2f}x frente a un umbral de "
            f"{UMBRALES['ltv_cac']['valor']:.2f}x. Cada cliente deja "
            f"${m['ltv']:,.0f} de margen y cuesta ${m['cac']:,.0f} conseguirlo, "
            "así que el crecimiento se está financiando con caja del negocio.",
            "Subir la recompra y el ticket promedio antes de aumentar la "
            "inversión publicitaria; si no, cada campaña nueva empeora la caja.",
        ))
    if m["pct_publicidad"] > UMBRALES["pct_publicidad"]["valor"]:
        criticos.append((
            "El marketing se está comiendo el margen",
            f"La publicidad representa {m['pct_publicidad']:.1f}% de los ingresos "
            f"netos, por encima del {UMBRALES['pct_publicidad']['valor']:.1f}% "
            f"definido. El ROAS es {m['roas']:.2f}x y el MER {m['mer']:.2f}x.",
            "Pausar las campañas con peor retorno y reasignar ese presupuesto "
            "al canal con mejor ROAS; medir el efecto en el margen, no solo en ventas.",
        ))
    if (m["pct_publicidad"] <= UMBRALES["pct_publicidad"]["valor"]
            and m["ltv_cac"] >= UMBRALES["ltv_cac"]["valor"]):
        fortalezas.append((
            "La inversión en marketing es eficiente",
            f"Cada dólar de marketing genera {m['mer']:.2f} de ingreso neto y "
            f"publicidad consume solo {m['pct_publicidad']:.1f}% de las ventas.",
            "Sostener el presupuesto y vigilar el costo de adquisición mes a mes.",
        ))

    # 3) Devoluciones: erosionan margen y caja.
    if m["tasa_devolucion"] > UMBRALES["tasa_devolucion"]["valor"]:
        avisos.append((
            "Las devoluciones están por encima del límite",
            f"Se devuelve {m['tasa_devolucion']:.1f}% de lo facturado "
            f"(${m['devoluciones']:,.0f}), cuando el umbral es "
            f"{UMBRALES['tasa_devolucion']['valor']:.1f}%. Cada devolución "
            "cuesta logística inversa y, muchas veces, mercancía que no se recupera.",
            "Identificar los SKU y canales con más devoluciones y revisar "
            "tallas, descripciones y expectativas de entrega.",
        ))

    # 4) Caja e inventario.
    if m["ccc"] > UMBRALES["ccc"]["valor"]:
        avisos.append((
            "El dinero queda atrapado demasiado tiempo",
            f"El ciclo de caja es de {m['ccc']:.1f} días: la mercancía tarda "
            f"{m['dio']:.1f} días en venderse y el ciclo suma {DSO} días "
            f"de cobro menos {DPO} de pago. Hay "
            f"${m['inventario_prom']:,.0f} inmovilizados en inventario promedio.",
            "Priorizar la liquidación de inventario de baja rotación y negociar "
            "plazos de pago más largos con proveedores para liberar caja.",
        ))

    # 5) Recompra: dependencia de clientes nuevos.
    if m["tasa_recompra"] < UMBRALES["tasa_recompra"]["valor"]:
        avisos.append((
            "El negocio depende demasiado de conseguir clientes nuevos",
            f"Solo {m['tasa_recompra']:.1f}% de los compradores vuelve a comprar, "
            f"por debajo del {UMBRALES['tasa_recompra']['valor']:.1f}% esperado. "
            "Sin recompra, cada venta empieza de cero y el CAC nunca baja.",
            "Lanzar acciones de recompra sobre quienes ya compraron y medir su "
            "efecto en el LTV antes de ampliar la inversión en adquisición.",
        ))

    # 6) Fortaleza concreta: canal con mejor retorno.
    pc = m["por_canal"]
    pc = pc[pc["canal"].isin(m["canales_pago"]) & (pc["roas"] > 0)]
    if not pc.empty:
        mejor = pc.sort_values("roas", ascending=False).iloc[0]
        fortalezas.append((
            f"El canal pagado con mejor retorno es {mejor['canal']}",
            f"Genera {mejor['roas']:.2f} de ingreso neto por cada dólar de "
            f"marketing y deja un margen de contribución de "
            f"{mejor['margen_contrib_pct']:.1f}%.",
            "Concentrar ahí la siguiente ronda de inversión y usarlo como "
            "referencia para exigir más retorno en los demás canales.",
        ))

    # 7) Fortaleza concreta: SKU que más aporta.
    sku = m["por_sku"]
    if not sku.empty:
        top = sku.sort_values("contribucion", ascending=False).iloc[0]
        fortalezas.append((
            f"El producto que más aporta es {top['nombre_producto']}",
            f"Deja ${top['contribucion']:,.0f} de contribución con un margen de "
            f"{top['margen_contrib_pct']:.1f}% y {top['unidades']:,.0f} unidades.",
            "Asegurar su disponibilidad y usarlo como ancla en campañas, sin "
            "descuidar los SKU que están por debajo del umbral de margen.",
        ))

    principales = criticos + avisos
    seleccion = []
    for i, hallazgo in enumerate(principales[:4]):
        nivel = "critico" if i < len(criticos) else "atencion"
        seleccion.append((nivel,) + hallazgo)
    if not seleccion:
        seleccion = [(
            "sin_alerta",
            "Todos los umbrales principales se cumplen",
            "No hay alertas críticas de margen, marketing, caja ni recompra "
            "en el periodo seleccionado.",
            "Mantener el monitoreo y revisar si alguna métrica se acerca al "
            "límite antes de que se convierta en problema.",
        )]
    if fortalezas:
        seleccion.append(("fortaleza",) + fortalezas[0])

    # --- Tarjeta con el diagnóstico ---
    with st.container(key="kpi-directiva-resumen"):
        st.markdown("#### :material/insights: Lectura ejecutiva del periodo")
        texto = (
            f"Se vendieron **${m['ingresos_netos']:,.0f}** netos en "
            f"**{m['num_ordenes']:,}** órdenes, con un margen neto de "
            f"**{m['margen_neto_pct']:.1f}%**."
        )
        previo = m_prev["ingresos_netos"]
        if previo:
            variacion = (m["ingresos_netos"] / previo - 1) * 100
            sentido = "crecen" if variacion >= 0 else "caen"
            texto += (
                f" Los ingresos {sentido} **{abs(variacion):.1f}%** frente al "
                "periodo anterior de igual duración."
            )
        st.markdown(_md_moneda(texto))

        etiquetas = {
            "critico": ":red[**Crítico**]",
            "atencion": ":orange[**Atención**]",
            "sin_alerta": ":green[**Sin alertas**]",
            "fortaleza": ":green[**Fortaleza**]",
        }
        for nivel, titulo, detalle, accion in seleccion:
            st.markdown(_md_moneda(
                f"{etiquetas[nivel]} · **{titulo}.** {detalle} "
                f"*Qué hacer:* {accion}"
            ))
