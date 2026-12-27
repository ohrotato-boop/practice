import os
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams["axes.prop_cycle"] = plt.cycler(color=["#0072BC", "#7FC3EC", "#003F6B"])

os.makedirs("outputs/figures", exist_ok=True)
CITY = {"krasnodar": "Краснодар", "maykop": "Майкоп", "sochi": "Сочи"}
TYPE = {"house": "Частный дом", "mkd": "МКД", "kindergarten": "Детсад", "school": "Школа"}

def save(name, ylabel, title):
    plt.ylabel(ylabel)
    plt.title(title)
    plt.tight_layout()
    plt.savefig(f"outputs/figures/{name}.png", dpi=200)
    plt.close()

d = pd.read_csv("data/processed/weather_daily.csv", parse_dates=["date"])
d = d[~((d["date"].dt.month == 2) & (d["date"].dt.day == 29))]
clim = d.groupby([d["date"].dt.strftime("%m-%d"), "city"])["t_mean"].mean().unstack()
smooth = pd.concat([clim] * 3).rolling(31, center=True).mean().iloc[365:730]
plt.figure(figsize=(9, 5))
for c in smooth:
    plt.plot(range(1, 366), smooth[c], label=CITY[c])
plt.axhline(8, color="gray", linestyle="--", label="порог отопления 8 °C")
plt.xticks([1, 32, 60, 91, 121, 152, 182, 213, 244, 274, 305, 335],
           ["янв", "фев", "мар", "апр", "май", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"])
plt.legend()
save("temperature", "Среднесуточная температура, °C", "Годовой ход температуры, 2016–2025 гг.")

h = pd.read_csv("data/processed/heat_demand.csv")
t = h.pivot(index="type", columns="city", values="heat_kwh_m2").loc[list(TYPE)]
t.rename(index=TYPE, columns=CITY).plot.bar(figsize=(9, 5), rot=0)
plt.xlabel("")
plt.legend(title="")
save("heat_m2", "кВт·ч/м² за сезон", "Потребность в тепле на отопление")

r = pd.read_csv("data/processed/lcoh_all.csv")
r = r[(r["type"] == "house") & (r["rate"].round(2) == 0.10)]
t = r.pivot(index="option", columns="city", values="lcoh").sort_values("krasnodar")
t.rename(columns=CITY).plot.barh(figsize=(9, 5))
plt.gca().invert_yaxis()
plt.xlabel("LCOH, руб./кВт·ч")
plt.legend(title="")
save("lcoh", "", "Стоимость тепла, частный дом (ставка 10 %)")
print("Готово: outputs/figures")
