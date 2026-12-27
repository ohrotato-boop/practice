import math
import pandas as pd

a = pd.read_csv("data/raw/assumptions.csv", encoding="utf-8-sig")
one = a[a["city"].isna()].set_index("name")["value"]              

def by_city(name):
    return a[a["name"] == name].set_index("city")["value"].to_dict()

YEARS = int(one["years"])
BASE = one["rate_base"]
RATES = [one["rate_low"], BASE, one["rate_high"]]
INSTALL, SERVICE, SERVICE_PELLET = one["install"], one["service"], one["service_pellet"]
GAS_CONNECT, GAS_CONNECT_BIG = one["gas_connect"], one["gas_connect_big"]
WELL_W_PER_M, GAS_KWH_M3 = one["well_w_per_m"], one["gas_kwh_m3"]
N_COLLECTORS = int(one["collectors_per_10mwh"])
T_SUPPLY = int(one["t_supply"])
EL, EL_ORG = one["el_population"], one["el_org"]
ORG = ["school", "kindergarten"]
GAS = {c: v for c, v in by_city("gas_price").items()}
DRILL, T_CALC = by_city("drill_price"), by_city("t_calc")

eq = pd.read_csv("data/raw/equipment_prices.csv", encoding="utf-8-sig")
def price(model):
    return float(eq.loc[eq["model"].str.contains(model, regex=False), "price"].iloc[0])

bio = pd.read_csv("data/raw/biomass.csv").set_index("item")["value"].astype(float)
pellet_rub_kwh = bio["pellet_price"] / (bio["pellet_heat_value"] * 4.1868 / 3600 * 1000)

heat = pd.read_csv("data/processed/heat_demand.csv")
scop = pd.read_csv("data/processed/scop.csv").query("t_supply == @T_SUPPLY").set_index(["city", "pump"])["scop"]
w = pd.read_csv("data/processed/weather_hourly.csv", parse_dates=["time"])
w["city"] = w["city"].str.lower()
w = w[(w["time"] >= "2016-01-01") & (w["time"] < "2026-01-01")].copy()
dt = T_SUPPLY - w["t_out"]
w["sol"] = (0.791 * w["ghi"] - 2.41 * dt - 0.049 * dt**2).clip(lower=0).fillna(0) * 2.35 / 1000     # кВт·ч с одного коллектора
day = w.groupby(["city", w["time"].dt.date]).agg(t=("t_out", "mean"), sol=("sol", "sum"))
day = day[day["t"] <= 8]

rows = []
for h in heat.to_dict("records"):
    city = h["city"]
    el = EL_ORG if h["type"] in ORG else EL
    q = h["heat_mwh"] * 1000                                 
    peak = h["q"] * h["volume_m3"] * (20 - T_CALC[city]) / 1000 
    d = day.loc[city]
    n_col = max(N_COLLECTORS, round(N_COLLECTORS * q / 10_000))
    demand = (20 - d["t"]) / (20 - d["t"]).sum() * q * 10       
    solar = (d["sol"] * n_col).clip(upper=demand).sum() / 10            
    n_gas, n_pel = math.ceil(peak / 15), math.ceil(peak / 15)
    n_air, n_gnd = math.ceil(peak / 12.1), math.ceil(peak / 12.0)
    gas_p, air_p, gnd_p = price("Kiturami") * n_gas, price("TCL") * n_air, price("GEOCOM") * n_gnd
    pel_p = bio["boiler_price"] * n_pel
    col_p = price("auroTHERM") * n_col
    well_m = peak * (1 - 1 / scop[city, "ground"]) * 1000 / WELL_W_PER_M
    el_air = q / scop[city, "air"]
    options = {
        "газовый котёл": (gas_p * (1 + INSTALL) + GAS_CONNECT,
                          q / 0.91 / GAS_KWH_M3 * GAS[city], gas_p * SERVICE),
        "воздушный ТН": (air_p * (1 + INSTALL), el_air * el, air_p * SERVICE),
        "грунтовый ТН": (gnd_p * (1 + INSTALL) + well_m * DRILL[city],
                         q / scop[city, "ground"] * el, gnd_p * SERVICE),
        "пеллетный котёл": (pel_p * (1 + INSTALL),
                            q / (bio["boiler_efficiency"] / 100) * pellet_rub_kwh,
                            pel_p * SERVICE_PELLET),
        "ТН + коллекторы": ((air_p + col_p) * (1 + INSTALL),
                            (q - solar) / scop[city, "air"] * el, (air_p + col_p) * SERVICE),
    }
    for name, (capex, fuel, service) in options.items():
        for r in RATES:
            annuity = r / (1 - (1 + r) ** -YEARS)   
            rows.append({"city": city, "type": h["type"], "option": name, "rate": r, "capex": capex,
                         "fuel_year": fuel, "lcoh": (capex * annuity + fuel + service) / q})
res = pd.DataFrame(rows)
res.to_csv("data/processed/lcoh_all.csv", index=False)
table = res[res["rate"] == BASE].pivot_table(index=["city", "type"], columns="option", values="lcoh")
print("LCOH, руб./кВт·ч (ставка 10 %)")
print(table.round(1).to_string())
print("\nСамый дешёвый вариант:")
print(table.idxmin(axis=1).to_string())


print("\nПороговая цена газа, руб./м3 (школа и детсад, ставка 10 %)")
ann = BASE / (1 - (1 + BASE) ** -YEARS)
limits = []
base = res[(res["rate"] == BASE) & res["type"].isin(ORG)]
q_by = {(r["city"], r["type"]): r["heat_mwh"] * 1000 for r in heat.to_dict("records")}
for (city, kind), g in base.groupby(["city", "type"]):
    g = g.set_index("option")
    q = q_by[(city, kind)]
    gas, pel = g.loc["газовый котёл"], g.loc["пеллетный котёл"]
    for connect in [GAS_CONNECT, GAS_CONNECT_BIG]:
        other = gas["lcoh"] - gas["fuel_year"] / q + (connect - GAS_CONNECT) * ann / q
        limit = (pel["lcoh"] - other) * 0.91 * GAS_KWH_M3
        print(f"{city:10s} {kind:13s} подключение {connect / 1e6:.1f} млн: {limit:.0f}")
        limits.append({"city": city, "type": kind, "connect_rub": connect, "gas_limit_rub_m3": round(limit, 1)})

excel = dict(sep=";", decimal=",", encoding="utf-8-sig")
table.round(2).to_csv("data/processed/lcoh_table.csv", **excel)
pd.DataFrame(limits).to_csv("data/processed/gas_limit.csv", index=False, **excel)
