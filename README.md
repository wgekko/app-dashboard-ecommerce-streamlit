# Dashboard Financiero E-commerce

Aplicación web para analizar la salud financiera y comercial de una tienda online: ventas, rentabilidad, clientes, flujo de caja, proyecciones y análisis estadístico, adaptada al contexto impositivo argentino.

Desarrollada en Python con Streamlit, Pandas, Plotly, scikit-learn, statsmodels y ReportLab.

> **Proyecto de demostración.** Los datos incluidos son de ejemplo y los cálculos impositivos son estimaciones. No reemplaza la contabilidad ni el asesoramiento profesional.

## Contenido

1. [Funcionalidades](#funcionalidades)
2. [Instalación](#instalación)
3. [Datos de entrada](#datos-de-entrada)
4. [Uso](#uso)
5. [Criterios de cálculo](#criterios-de-cálculo)
6. [Modelos y métodos](#modelos-y-métodos)
7. [Estructura del proyecto](#estructura-del-proyecto)
8. [Pruebas](#pruebas)
9. [Limitaciones](#limitaciones)
10. [Solución de problemas](#solución-de-problemas)

## Funcionalidades

| Pestaña | Qué ofrece |
|---|---|
| Alertas | Problemas del periodo ordenados por impacto económico, con una acción sugerida |
| Ventas | Ventas brutas y netas, ticket promedio, órdenes, clientes y devoluciones |
| Rentabilidad | Costos, márgenes, impuestos y contribución por producto |
| Clientes y marketing | CAC, LTV, ROAS, MER y recompra |
| Flujo de caja | Inventario, rotación y ciclo de conversión de caja |
| Vista directiva | Resumen ejecutivo con diagnóstico automático |
| Proyecciones | Pronóstico de ventas y punto de equilibrio |
| Segmentos | Grupos de clientes por recencia, frecuencia y valor |
| Anomalías | Semanas y días con comportamiento atípico |
| Análisis avanzado | Simulador, cascada, precio-volumen-mezcla, retención y devoluciones |
| Gestión | Presupuesto contra real, detalle por orden y calidad de datos |

Además incluye filtros por periodo, categoría, ciudad y canal; vista en dólares o pesos argentinos; carga de CSV con validación; umbrales e impuestos configurables; informe ejecutivo en PDF y tema oscuro.

## Instalación

Requiere Python 3 (probado con 3.12) y conexión a internet para instalar las dependencias.

```bash
clone : https://github.com/wgekko/app-dashboard-ecommerce-streamlit
cd app-dashboard-ecommerce-streamlit
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

La aplicación se abre en `http://localhost:8501`.

## Datos de entrada

Los archivos CSV se leen de la carpeta `data/`. Para usar otra, definir la variable de entorno `DATA_DIR`.

| Archivo | Columnas |
|---|---|
| `cabecera-de-ordenes.csv` | order_id, fecha, customer_id, canal, metodo_pago, estado, costo_envio_usd, fee_pago_usd |
| `lineas-de-ordenes.csv` | order_id, sku, cantidad, precio_unitario_usd, descuento_usd, devolucion_usd |
| `maestro-productos.csv` | sku, nombre, categoria, precio_lista_usd, cogs_unitario_usd, fecha_alta, estado |
| `maestro-clientes.csv` | customer_id, nombre, ciudad, departamento, fecha_registro, total_ordenes, segmento |
| `maestro-canales.csv` | canal, tipo, comision_pct, costo_mkt_promedio_orden_usd |
| `costos-contables-marketing-fijos-inventario.csv` | tipo_registro, mes, canal, centro_costo, valor_usd |

Los importes de origen están en dólares. El modelo de datos se describe en `docs/modelo-er.md`. La carpeta `data/_obsoletos/` conserva duplicados que la aplicación no utiliza.

También se pueden subir archivos desde la barra lateral («Cargar datos»), con los mismos nombres. Se validan columnas, tipos, fechas, claves repetidas y referencias entre tablas. La carga dura solo la sesión y no modifica `data/`.

## Uso

- **Periodo:** por defecto muestra el último mes comparado con el anterior. Los atajos se cuentan desde la última venta cargada.
- **Moneda:** en pesos, cada orden usa el dólar oficial (venta) de su fecha y cada costo mensual el promedio del mes. El botón «Actualizar cotización oficial» descarga la serie de ArgentinaDatos.
- **Impuestos y umbrales:** se editan en la barra lateral y se guardan en `config_usuario.json`.
- **Presupuesto:** las metas se cargan en dólares en «Gestión» y se guardan en `data/presupuesto.csv`.
- **Exportación:** el informe PDF respeta los filtros activos; el detalle y los segmentos se descargan en CSV.

## Criterios de cálculo

| Indicador | Definición |
|---|---|
| Ventas netas | Ventas brutas − descuentos − devoluciones, sin IVA |
| Margen de contribución | Ventas netas − mercadería − envío − comisiones − publicidad − impuestos |
| CAC | Publicidad / clientes nuevos |
| LTV | Contribución antes de publicidad por cliente, en el periodo |
| Ciclo de caja | Días de inventario + 5 días de cobro − 30 días de pago |

- Las devoluciones vuelven al stock, por lo que su costo no se computa como mercadería vendida.
- Impuestos por defecto: IVA 21% incluido en los precios, Ingresos Brutos 2,5% (referencia Mendoza, venta por internet), débitos y créditos 1,2% y Ganancias 25% sobre resultados positivos.
- Los costos del archivo se consideran sin IVA.
- Los impactos de las alertas se superponen y no deben sumarse.

## Modelos y métodos

| Análisis | Método | Condición |
|---|---|---|
| Proyección | Compara modelo ingenuo, media móvil, Theil-Sen, Holt, Holt-Winters, Ridge, gradient boosting y red neuronal; elige por menor error (WAPE) en backtesting | Mínimo 12 periodos; los modelos complejos se habilitan con más historia |
| Segmentación | K-Means, de 2 a 6 grupos según silueta | Mínimo 30 clientes |
| Anomalías | Desvío robusto semanal; Isolation Forest diario | El diario requiere 180 días |
| Retención | Cohortes y Kaplan-Meier | Historial de compras |
| Devoluciones | Regresión logística con corrección de Holm y gráfico de control p | Devoluciones y periodos suficientes |
| Escenarios | Sensibilidad (tornado) y Monte Carlo | Elasticidades definidas por el usuario |

## Estructura del proyecto

```
dashboard-ecommerce/
├── app.py                 Arranque y armado de pestañas
├── data/                  CSV de entrada
├── docs/                  Modelo de datos
├── src/
│   ├── config.py          Rutas, constantes y estilos
│   ├── datos.py           Carga y transformación
│   ├── metricas.py        Indicadores
│   ├── entrada.py         Validación, preferencias, moneda y PDF
│   ├── modelos/           Proyección, segmentación y análisis avanzado
│   ├── vistas/            Pestañas
│   └── ui/                Componentes, filtros, umbrales y ayuda
├── tests/                 Pruebas automáticas
├── .streamlit/config.toml Tema visual
└── requirements.txt
```

## Pruebas

```bash
pip install pytest
python -m pytest
```

Las 7 pruebas cubren el arranque, los filtros, los cálculos principales, la validación, la conversión de moneda y la generación del PDF. No cubren el aspecto visual, la descarga de cotizaciones ni la subida de archivos desde la pantalla.

## Limitaciones

- No tiene control de acceso: no publicar con datos reales de clientes.
- La configuración guardada es común a todos los usuarios.
- El cálculo impositivo es simplificado: no liquida crédito fiscal de IVA ni Convenio Multilateral.
- Con alrededor de un año de historia, las proyecciones no pueden aprender la estacionalidad anual.
- Las asociaciones estadísticas no demuestran causalidad.

## Solución de problemas

| Síntoma | Solución |
|---|---|
| Aviso sobre `numexpr 2.14.1` | No afecta los resultados. Usar un entorno virtual o actualizar a 2.14.2 o posterior |
| No se puede mostrar en pesos | Pulsar «Actualizar cotización oficial»; requiere internet |
| Los datos no tienen el formato esperado | Revisar nombres de archivos y columnas |
| `ModuleNotFoundError` | Activar el entorno virtual y reinstalar `requirements.txt` |


video demo 




https://github.com/user-attachments/assets/3bf3006c-c262-4b7f-9542-16433549f426


