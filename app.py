#!/usr/bin/env python3
from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import random
import urllib.request

from flask import Flask, jsonify, render_template, request

TODAY = dt.date.today().isoformat()
app = Flask(__name__)


def get_json(url: str, timeout: float = 6):
    req = urllib.request.Request(url, headers={"User-Agent": "VibeMeter/2.0"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode())


# Описания параметров хранятся в программе, поэтому для запуска приложения
# не требуется отдельный файл parameters.txt.
PARAMS = {
    1: [
        "температура", "влажность", "скорость ветра", "атм давление",
        "осадки", "уф индекс", "магнитная активность", "облачность",
        "индекс пробок средний",
    ],
    2: [
        "курс рубля", "курс доллара", "индекс мосбиржи", "ключевая ставка",
        "цена за баррель нефти", "цена золота", "цена биткоина/1000",
        "объем торгов", "недельная инфляция росстатата",
    ],
    3: [
        "Индекс газированной ностальгии", "Коэффициент фастфудной доступности",
        "Константа золотого сечения вайба", "Экспонента естественного равновесия",
        "Случайный квант недельной удачи", "Частота энтомологического энтузиазма",
        "Калиевый резерв фруктовой устойчивости", "Микромасса коллективной организованности",
        "Приматический индекс смекалки",
    ],
}


def load_m1():
    fallback = [3.0, 78.0, 3.2, 756.0, 0.4, 0.5, 3.0, 91.0, 6.0]
    try:
        url = ("https://api.open-meteo.com/v1/forecast?latitude=59.9386&longitude=30.3141"
               "&current=temperature_2m,relative_humidity_2m,wind_speed_10m,surface_pressure,"
               "precipitation,uv_index,cloud_cover&timezone=Europe%2FMoscow")
        c = get_json(url)["current"]
        return [c.get("temperature_2m", 0), c.get("relative_humidity_2m", 0), c.get("wind_speed_10m", 0),
                c.get("surface_pressure", 0), c.get("precipitation", 0), c.get("uv_index", 0),
                3.0, c.get("cloud_cover", 0), 6.0], "Open-Meteo · Санкт-Петербург · сейчас"
    except Exception:
        return fallback, "резервный срез · погодный сервис недоступен"


def load_m2():
    values = [0.0, 0.0, 2800.0, 16.5, 75.0, 2850.0, 92.0, 125.0, 0.2]
    sources = []
    try:
        cbr = get_json("https://www.cbr-xml-daily.ru/daily_json.js")["Valute"]
        values[0], values[1] = 1 / float(cbr["USD"]["Value"]), float(cbr["USD"]["Value"])
        sources.append("ЦБ РФ")
    except Exception:
        pass
    try:
        data = get_json("https://iss.moex.com/iss/engines/stock/markets/index/boards/RTSI/securities.json?iss.meta=off")
        columns, rows = data["marketdata"]["columns"], data["marketdata"]["data"]
        row = next((row for row in rows if row[columns.index("SECID")] == "IMOEX"), rows[0])
        values[2] = float(row[columns.index("LAST")])
        sources.append("MOEX ISS")
    except Exception:
        pass
    return values, " · ".join(sources) or "резервный срез · биржевые API недоступны"


def matrix3():
    rng = random.Random(int(hashlib.sha256(TODAY.encode()).hexdigest()[:12], 16))
    return [129.0, 179.0, 67.0, math.e, rng.randint(1, 52), 600.0, 2.8, 0.003, 55.0]


def normalize(value):
    return math.tanh(value / (abs(value) + 10.0))


def calculate(a, b, c):
    m1, source1 = load_m1(); m2, source2 = load_m2(); m3 = matrix3()
    x, y, z = ([normalize(v) for v in matrix] for matrix in (m1, m2, m3))
    determinant = math.prod(1 + value for value in x)
    weather = sum(i * (a * x[i - 1] + b * x[i - 1]) for i in range(1, 10))
    market = sum(i * c * y[i - 1] for i in range(1, 10))
    regularizer = sum(math.sin(i * z[i - 1]) / i for i in range(1, 10))
    raw = (determinant * (weather + market) + math.exp(regularizer / 9) * (a + b + c)) / 10000
    score = 50 + 50 * math.tanh(raw)
    # TeX is rendered in the browser by MathJax; values are deliberately substituted.
    formula = (rf"V = 50 + 50\tanh\!\left(\frac{{\det\!\left(I + \operatorname{{diag}}(x_1,\ldots,x_9)\right)"
               rf"\left[\displaystyle\sum_{{i=1}}^9 i\,({a:g}x_i + {b:g}x_i) + "
               rf"\displaystyle\sum_{{i=1}}^9 i\,{c:g}y_i\right] + "
               rf"e^{{\frac{{1}}{{9}}\sum_{{i=1}}^9\frac{{\sin(i z_i)}}{{i}}}}({a:g}+{b:g}+{c:g})}}{{10000}}\right)"
               rf"\quad\substack{{x_i=\tanh\!\left(\frac{{M^{{(1)}}_i}}{{|M^{{(1)}}_i|+10}}\right),\\"
               rf"y_i=\tanh\!\left(\frac{{M^{{(2)}}_i}}{{|M^{{(2)}}_i|+10}}\right),\ z_i=\tanh\!\left(\frac{{M^{{(3)}}_i}}{{|M^{{(3)}}_i|+10}}\right)}}")
    return {"score": round(score, 6), "date": TODAY, "formula": formula,
            "matrices": [
                {"number": 1, "names": PARAMS[1], "values": m1, "source": source1},
                {"number": 2, "names": PARAMS[2], "values": m2, "source": source2},
                {"number": 3, "names": PARAMS[3], "values": m3, "source": "детерминировано для текущей даты"},
            ], "coefficients": {"A": a, "B": b, "C": c}}


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/calculate")
def api_calculate():
    try:
        values = {key: float(request.json[key]) for key in ("a", "b", "c")}
        if not (1 <= values["a"] <= 7 and 1 <= values["b"] <= 10 and 1 <= values["c"] <= 17):
            raise ValueError
        return jsonify(calculate(**values))
    except (KeyError, TypeError, ValueError):
        return jsonify(error="Проверьте диапазоны коэффициентов A, B и C"), 400


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8000, debug=False)
