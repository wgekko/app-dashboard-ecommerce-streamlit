"""Proyección de series: los modelos habilitados dependen del volumen de historia."""
import warnings
import numpy as np
import pandas as pd
from scipy.stats import kendalltau, theilslopes
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from statsmodels.tsa.holtwinters import ExponentialSmoothing

FRECUENCIAS = {"D": ("diaria", 7), "W-SUN": ("semanal", 52), "MS": ("mensual", 12)}


def preparar_serie(df, ini, fin):
    """Elige la frecuencia según el volumen y descarta periodos incompletos.
    ini/fin son los límites de TODOS los datos, no del filtro."""
    dias = (fin - ini).days + 1
    if dias >= 1095:
        f = "MS"
    elif dias >= 112 and df["order_id"].nunique() / dias < 30:
        f = "W-SUN"
    else:
        f = "D"
    diaria = df.groupby("fecha")["ingresos_netos"].sum().reindex(
        pd.date_range(ini, fin), fill_value=0.0)
    s = diaria.resample(f).sum()
    if f == "W-SUN":
        s = s[(s.index - pd.Timedelta(days=6) >= ini) & (s.index <= fin)]
    elif f == "MS":
        s = s[(s.index >= ini) & (s.index + pd.offsets.MonthEnd(0) <= fin)]
    return s, f


def _regresion(modelo, y, h, p):
    X = np.array([y[i - p:i] for i in range(p, len(y))])
    esc = np.std(y) or 1.0
    mu = np.mean(y)
    modelo.fit((X - mu) / esc, (y[p:] - mu) / esc)
    hist = list((y - mu) / esc)
    for _ in range(h):
        hist.append(modelo.predict(np.array([hist[-p:]]))[0])
    return np.array(hist[-h:]) * esc + mu


def candidatos(n, m):
    c = {
        "Ingenuo (último valor)": lambda y, h: np.repeat(y[-1], h),
        "Media móvil (4)": lambda y, h: np.repeat(y[-4:].mean(), h),
    }

    def tendencia(y, h):
        s, b, *_ = theilslopes(y, np.arange(len(y)))
        return b + s * np.arange(len(y), len(y) + h)

    c["Tendencia robusta (Theil-Sen)"] = tendencia
    if n >= 20:
        c["Holt amortiguado"] = lambda y, h: ExponentialSmoothing(
            y, trend="add", damped_trend=True).fit().forecast(h)
    if n >= 2 * m + 8:
        c["Holt-Winters estacional"] = lambda y, h: ExponentialSmoothing(
            y, trend="add", damped_trend=True, seasonal="add",
            seasonal_periods=m).fit().forecast(h)
    p = 7 if m == 7 else 6
    if n >= 30:
        c["Regresión Ridge (ML)"] = lambda y, h: _regresion(Ridge(alpha=3.0), y, h, p)
    if n >= 150:
        c["Gradient boosting (ML)"] = lambda y, h: _regresion(
            HistGradientBoostingRegressor(max_depth=3, random_state=0), y, h, p)
    if n >= 200:
        c["Red neuronal (MLP)"] = lambda y, h: _regresion(make_pipeline(
            StandardScaler(), MLPRegressor((16,), alpha=0.1, max_iter=1500,
                                           random_state=0)), y, h, p)
    return c


def proyectar(serie, freq, h):
    """Backtesting de origen móvil, elige el menor error y proyecta h periodos.
    Devuelve None si no hay historia suficiente."""
    y = serie.to_numpy(float)
    if len(y) < 12 or np.abs(y).sum() == 0:
        return None
    h = min(h, len(y) // 4)
    cortes = list(range(len(y) - h, max(8, int(len(y) * 0.65)) - 1, -max(1, h // 2)))[:6]
    modelos = candidatos(min(cortes), FRECUENCIAS[freq][1])
    errores = {}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for nombre, f in modelos.items():
            errores[nombre] = np.concatenate([y[c:c + h] - f(y[:c], h) for c in cortes])
        real = sum(np.abs(y[c:c + h]).sum() for c in cortes)
        tabla = pd.Series({k: np.abs(e).sum() / real * 100 if real else np.nan
                           for k, e in errores.items()}).sort_values()
        mejor = tabla.index[0]
        pred = np.clip(modelos[mejor](y, h), 0, None)
    banda = np.quantile(np.abs(errores[mejor]), 0.8)
    fechas = pd.date_range(serie.index[-1], periods=h + 1, freq=freq)[1:]
    res = pd.DataFrame({"fecha": fechas, "pred": pred,
                        "bajo": np.clip(pred - banda, 0, None), "alto": pred + banda})
    pendiente = theilslopes(y, np.arange(len(y)))[0]
    return {"tabla": tabla, "mejor": mejor, "pred": res, "pendiente": pendiente,
            "p_valor": kendalltau(np.arange(len(y)), y).pvalue}
