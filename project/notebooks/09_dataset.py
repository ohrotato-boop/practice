import pandas as pd

T_IN = 20  

d = pd.read_csv("data/processed/weather_daily.csv")
d["degree_days"] = (T_IN - d["t_mean"]) * d["heating"]
d.to_csv("data/processed/dataset.csv", index=False)
print(f"Сохранено: {len(d)} строк")
print(d.head())