from streamlit.testing.v1 import AppTest


def _correr(canal=None):
    at = AppTest.from_file("../app.py", default_timeout=120).run()
    at.selectbox(key="atajo").set_value("Todo").run()
    if canal:
        at.selectbox(key="canal").set_value(canal).run()
    assert not at.exception, at.exception
    return {m.label: m.value for m in at.metric}


def test_total():
    assert _correr()["Ingresos netos"] == "\\$114,395"


def test_canal_no_pagado_sin_falso_roas():
    assert _correr("Email")["ROAS"] == "Sin datos"


def test_todos_los_canales():
    for c in ["Meta Ads", "Mercado Libre", "Organico", "Paid Search"]:
        _correr(c)


def test_analisis_avanzado():
    for v in ["Simulador", "Cascada y PVM", "Retención", "Devoluciones"]:
        at = AppTest.from_file("../app.py", default_timeout=120).run()
        at.selectbox(key="atajo").set_value("Todo").run()
        at.radio(key="herramienta").set_value(v).run()
        assert not at.exception, (v, at.exception)


def test_calculos():
    from src import datos, metricas
    from src.modelos import avanzado
    nombres = ["maestro-clientes", "maestro-productos", "maestro-canales", "cabecera-de-ordenes",
               "lineas-de-ordenes", "costos-contables-marketing-fijos-inventario"]
    t = [datos.load_csv(n + ".csv") for n in nombres]
    d = datos.procesar_datos(*t)
    _, m = metricas.calcular_periodo(d, t[5], d.fecha.min(), d.fecha.max(), list(d.categoria.unique()),
                                list(d.ciudad.unique()), None)
    b = avanzado.base_simulacion(d, m["gastos_fijos"])
    assert abs(avanzado.simular(b) - m["utilidad_neta"]) < 0.01
    cambio = d[d.mes == "2026-10"].ingresos_netos.sum() - d[d.mes == "2026-09"].ingresos_netos.sum()
    assert abs(sum(avanzado.pvm(d, "2026-09", "2026-10").values()) - cambio) < 0.01
    assert list(avanzado.kaplan_meier([1, 2, 3, 4], [1, 0, 1, 0]).recompra.round(3)) == [0.25, 0.25, 0.625, 0.625]


def test_gestion_y_periodos():
    at = AppTest.from_file("../app.py", default_timeout=120).run()
    assert not at.exception, at.exception
    assert any(m.delta for m in at.metric)  # el último mes se compara con el anterior
    for v in ["Detalle", "Calidad de datos", "Presupuesto"]:
        at.radio(key="gestion").set_value(v).run()
        assert not at.exception, (v, at.exception)


def test_validacion_pesos_y_pdf():
    import pandas as pd
    from src import datos, entrada
    t = {k: datos.load_csv(v) for k, v in entrada.ARCHIVOS.items()}
    assert entrada.validar({}, t) == []
    assert "faltan" in entrada.validar({"lineas": t["lineas"].drop(columns="sku")}, t)[0]
    d = datos.procesar_datos(*t.values())
    tc = pd.DataFrame({"fecha": pd.date_range(d.fecha.min(), d.fecha.max()), "venta": 1000.0})
    p, c = entrada.convertir(d, t["costos"], tc)
    assert abs(p.ingresos_netos.sum() - d.ingresos_netos.sum() * 1000) < 1
    assert abs(c.valor_usd.sum() - t["costos"].valor_usd.sum() * 1000) < 1
    assert entrada.informe_pdf("x", [["a", "1"]], [], "n").startswith(b"%PDF")
