import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import (RandomForestClassifier, ExtraTreesClassifier,
                              GradientBoostingClassifier, VotingClassifier)
from sklearn.metrics import balanced_accuracy_score, f1_score, roc_auc_score
from sklearn.inspection import permutation_importance

N = 6000
rng = np.random.default_rng(42)

a = pd.read_csv("data/raw/assumptions.csv", encoding="utf-8-sig")
one = a[a["city"].isna()].set_index("name")["value"]
drill = a[a["name"] == "drill_price"].set_index("city")["value"]
t_calc = a[a["name"] == "t_calc"].set_index("city")["value"]
eq = pd.read_csv("data/raw/equipment_prices.csv", encoding="utf-8-sig")
def price(model):
    return float(eq.loc[eq["model"].str.contains(model, regex=False), "price"].iloc[0])

gsop = pd.read_csv("data/processed/gsop_climate.csv").set_index("city")["gsop"]
gsop.index = gsop.index.str.lower()
scop = pd.read_csv("data/processed/scop.csv").query("t_supply == 35").set_index(["city", "pump"])["scop"]

s = pd.DataFrame({
    "city": rng.choice(["krasnodar", "maykop", "sochi"], N),
    "area": rng.uniform(100, 250, N),
    "heat_loss": rng.uniform(1.0, 2.0, N),
    "gas_price": rng.uniform(8, 40, N),
    "el_price": rng.uniform(3, 18, N),
    "hp_price_factor": rng.uniform(0.3, 1.2, N),
    "gas_connect": rng.uniform(0, 2_000_000, N),
    "rate": rng.uniform(0.03, 0.20, N),
    "scop_factor": rng.uniform(0.8, 1.1, N),
})
s["gsop"] = s["city"].map(gsop)

q_norm = np.interp(s["area"], [100, 150, 250], [0.558, 0.496, 0.434]) * s["heat_loss"]
volume = s["area"] * 3.0
heat = 0.024 * s["gsop"] * volume * q_norm
peak = q_norm * volume * (20 - s["city"].map(t_calc)) / 1000
ann = s["rate"] / (1 - (1 + s["rate"]) ** -one["years"])

def lcoh(capex, fuel, equipment):
    return (capex * ann + fuel + equipment * one["service"]) / heat

n_gas, n_air, n_gnd = np.ceil(peak / 15), np.ceil(peak / 12.1), np.ceil(peak / 12.0)
gas_eq = price("Kiturami") * n_gas
gas = lcoh(gas_eq * (1 + one["install"]) + s["gas_connect"],
           heat / 0.91 / one["gas_kwh_m3"] * s["gas_price"], gas_eq)

air_eq = price("TCL") * n_air * s["hp_price_factor"]
air_scop = s["city"].map(scop.xs("air", level="pump")) * s["scop_factor"]
air = lcoh(air_eq * (1 + one["install"]), heat / air_scop * s["el_price"], air_eq)

gnd_eq = price("GEOCOM") * n_gnd * s["hp_price_factor"]
gnd_scop = s["city"].map(scop.xs("ground", level="pump")) * s["scop_factor"]
well = peak * (1 - 1 / gnd_scop) * 1000 / one["well_w_per_m"]
gnd = lcoh(gnd_eq * (1 + one["install"]) + well * s["city"].map(drill),
           heat / gnd_scop * s["el_price"], gnd_eq)

s["hp_wins"] = (np.minimum(air, gnd) < gas).astype(int)
os.makedirs("data/processed", exist_ok=True)
s.to_csv("data/processed/scenarios.csv", index=False)

features = ["gsop", "area", "heat_loss", "gas_price", "el_price",
            "hp_price_factor", "gas_connect", "rate", "scop_factor"]
X_tr, X_te, y_tr, y_te = train_test_split(
    s[features], s["hp_wins"], test_size=0.25, stratify=s["hp_wins"], random_state=42)

logit = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
forest = RandomForestClassifier(n_estimators=300, random_state=42)
boost = GradientBoostingClassifier(random_state=42)
models = {
    "Всегда «газ дешевле»": DummyClassifier(strategy="most_frequent"),
    "Логистическая регрессия": logit,
    "k ближайших соседей": make_pipeline(StandardScaler(), KNeighborsClassifier(25)),
    "Дерево решений": DecisionTreeClassifier(max_depth=6, random_state=42),
    "Случайный лес": forest,
    "Сверхслучайные деревья": ExtraTreesClassifier(n_estimators=300, random_state=42),
    "Градиентный бустинг": boost,
    "Голосование (ансамбль)": VotingClassifier(
        [("logit", logit), ("forest", forest), ("boost", boost)], voting="soft"),
}
rows = []
for name, m in models.items():
    m.fit(X_tr, y_tr)
    pred, proba = m.predict(X_te), m.predict_proba(X_te)[:, 1]
    rows.append({"model": name, "balanced_accuracy": balanced_accuracy_score(y_te, pred),
                 "F1": f1_score(y_te, pred, zero_division=0), "ROC_AUC": roc_auc_score(y_te, proba)})
res = pd.DataFrame(rows).sort_values("balanced_accuracy", ascending=False)
res.to_csv("data/processed/classifier_metrics.csv", index=False, encoding="utf-8-sig")

best = next(n for n in res["model"])
imp = permutation_importance(models[best], X_te, y_te, n_repeats=10,
                             scoring="balanced_accuracy", random_state=42)
imp = pd.Series(imp.importances_mean, index=features).sort_values()
imp.to_csv("data/processed/factor_importance.csv", header=["importance"])

print(f"Насос дешевле газа в {s['hp_wins'].mean():.1%} сценариев")
print(s.groupby("city")["hp_wins"].mean().round(3).to_string())
print(res.round(3).to_string(index=False))
print("\nВажность факторов, модель:", best)
print(imp[::-1].round(3).to_string())

os.makedirs("outputs/figures", exist_ok=True)
names = {"gsop": "Климат (ГСОП)", "area": "Площадь", "heat_loss": "Теплопотери",
         "gas_price": "Цена газа", "el_price": "Цена электричества",
         "hp_price_factor": "Цена насоса", "gas_connect": "Подключение газа",
         "rate": "Ставка", "scop_factor": "СОР"}
plt.figure(figsize=(8, 5))
plt.barh([names[i] for i in imp.index], imp.values, color="#0072BC")
plt.xlabel("Падение сбалансированной точности при перемешивании фактора")
plt.title("Что решает, дешевле ли тепловой насос газа")
plt.tight_layout()
plt.savefig("outputs/figures/factor_importance.png", dpi=200)
