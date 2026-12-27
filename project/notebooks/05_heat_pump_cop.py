import pandas as pd

T_IN = 20         
T_THRESHOLD = 8    
T_GROUND = 0       
T_SUPPLY = [35, 55]  
PUMPS = {"air": (5.00, 7, 35),     
         "ground": (4.37, 0, 35)}  

def cop_model(kind, t_source, t_supply):
    """СОР = доля eta от идеального цикла Карно; eta берём из паспортной точки."""
    cop0, src0, sup0 = PUMPS[kind]
    eta = cop0 * (sup0 - src0) / (sup0 + 273.15)
    return eta * (t_supply + 273.15) / (t_supply - t_source)

df = pd.read_csv("data/processed/weather_hourly.csv", parse_dates=["time"])
df["city"] = df["city"].str.lower()
df = df[(df["time"] >= "2016-01-01") & (df["time"] < "2026-01-01")].copy()
df["date"] = df["time"].dt.normalize()
day = df.groupby(["city", "date"])["t_out"]
df = df[(day.transform("size") == 24) & (day.transform("mean") <= T_THRESHOLD)].copy()
df["load"] = (T_IN - df["t_out"]).clip(lower=0)

rows = []
for city, g in df.groupby("city"):
    for t_supply in T_SUPPLY:
        for kind in PUMPS:
            t_source = g["t_out"] if kind == "air" else T_GROUND
            electricity = (g["load"] / cop_model(kind, t_source, t_supply)).sum()
            rows.append({"city": city, "t_supply": t_supply, "pump": kind,
                         "scop": g["load"].sum() / electricity})
scop = pd.DataFrame(rows)
scop.to_csv("data/processed/scop.csv", index=False)
print(scop.pivot(index=["city", "t_supply"], columns="pump", values="scop").round(2))

heat = pd.read_csv("data/processed/heat_demand.csv")
res = heat[["city", "type", "heat_mwh"]].merge(scop, on="city")
res["el_mwh"] = res["heat_mwh"] / res["scop"]
res.to_csv("data/processed/electricity_demand.csv", index=False)
