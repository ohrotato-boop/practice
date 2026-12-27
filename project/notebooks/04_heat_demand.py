import numpy as np
import pandas as pd

HEIGHT = {"house": 3.0, "mkd": 3.0, "kindergarten": 3.3, "school": 3.3}

def q_norm(kind, floors, area):
    """Нормируемая характеристика q, Вт/(м3*°C): таблицы 14 и 15."""
    if kind == "house":
        areas = [100, 150, 250]
        table = {1: [0.517, 0.455, 0.414], 2: [0.558, 0.496, 0.434]}
        if not 100 <= area <= 250:
            raise ValueError("Площадь дома вне заложенного диапазона 100-250 м2")
        return float(np.interp(area, areas, table[floors]))
    table = {("mkd", 5): 0.359, ("mkd", 12): 0.290,
             ("kindergarten", 2): 0.521,
             ("school", 2): 0.440, ("school", 3): 0.417}
    return table[(kind, floors)]

b = pd.read_csv("data/raw/buildings.csv")
gsop = pd.read_csv("data/processed/gsop_climate.csv")[["city", "gsop"]]
gsop["city"] = gsop["city"].str.lower()
b = b.merge(gsop, on="city", how="left", validate="many_to_one")

b["q"] = [q_norm(r.type, r.floors, r.area_m2) for r in b.itertuples()]
b["volume_m3"] = b["area_m2"] * b["type"].map(HEIGHT)
b["heat_mwh"] = 0.024 * b["gsop"] * b["volume_m3"] * b["q"] / 1000   # формула (Б.12)
b["heat_kwh_m2"] = b["heat_mwh"] * 1000 / b["area_m2"]

b.to_csv("data/processed/heat_demand.csv", index=False)
print(b.round({"gsop": 0, "q": 3, "heat_mwh": 1, "heat_kwh_m2": 1}).to_string(index=False))
