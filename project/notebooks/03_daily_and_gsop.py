
import pandas as pd

# ---------- ДОПУЩЕНИЯ ----------
T_IN = 20         
T_THRESHOLD = 8.0  
# -----------------------------------------------------

df = pd.read_csv("data/processed/weather_hourly.csv", parse_dates=["time", "time_utc"])
df["city"] = df["city"].str.lower()
df = df[(df["time"] >= "2016-01-01 00:00") & (df["time"] < "2026-01-01 00:00")]
df["date"] = df["time"].dt.normalize()
n_per_day = df.groupby(["city", "date"])["t_out"].transform("size")
bad_days = df.loc[n_per_day != 24].groupby("city")["date"].nunique()
print("Неполных суток исключено (по городам):", bad_days.to_dict() or 0)
df = df[n_per_day == 24]
daily = (df.groupby(["city", "date"])
           .agg(t_mean=("t_out", "mean"),       
                t_min=("t_out", "min"),
                t_max=("t_out", "max"),
                ghi_kwh=("ghi", lambda s: s.sum() / 1000.0)) 
           .reset_index())
daily["year"] = daily["date"].dt.year
daily["heating"] = (daily["t_mean"] <= T_THRESHOLD).astype(int)
daily.to_csv("data/processed/weather_daily.csv", index=False)

all_idx = daily.groupby(["city", "year"]).size().index
h = (daily[daily["heating"] == 1]
     .groupby(["city", "year"])
     .agg(z_ot=("t_mean", "size"),     
          t_ot=("t_mean", "mean"))      
     .reindex(all_idx))
h["z_ot"] = h["z_ot"].fillna(0).astype(int)
h["gsop"] = ((T_IN - h["t_ot"]) * h["z_ot"]).fillna(0.0)  
gsop = h.reset_index()
gsop.to_csv("data/processed/gsop_by_year.csv", index=False)

print("\nГСОП по годам:")
print(gsop.round(1).to_string(index=False))

mean10 = gsop.groupby("city")[["z_ot", "t_ot", "gsop"]].mean().round(1)
print("\nСреднее за 10 лет:")
print(mean10.to_string())

norms = pd.read_csv("data/raw/norms_sp131.csv", encoding="utf-8-sig")
ru = {"krasnodar": "Краснодар", "maykop": "Майкоп", "sochi": "Сочи"}
cmp_ = mean10.copy()
cmp_["city_ru"] = [ru.get(c, c) for c in cmp_.index]
cmp_ = cmp_.merge(norms[["city", "z_heating", "t_avg_heating"]],
                  left_on="city_ru", right_on="city", how="left")
cmp_["dz"] = (cmp_["z_ot"] - cmp_["z_heating"]).round(1)       
cmp_["dt"] = (cmp_["t_ot"] - cmp_["t_avg_heating"]).round(1)    
print("\nСверка с СП (расчёт минус СП):")
print(cmp_[["city_ru", "z_ot", "z_heating", "dz", "t_ot", "t_avg_heating", "dt"]]
      .to_string(index=False))

# ---------- Климатический способ (по среднему годовому ходу) ----------
rows = []
for city, g in daily.groupby("city"):
    s = g.set_index("date")["t_mean"]
    s = s[~((s.index.month == 2) & (s.index.day == 29))]  
    clim = s.groupby(s.index.strftime("%m-%d")).mean()     
    smooth = (pd.concat([clim] * 3).rolling(31, center=True)
                .mean().iloc[365:730])
    heat = smooth[smooth <= T_THRESHOLD]
    z, t = len(heat), heat.mean()
    rows.append({"city": city, "city_ru": ru.get(city, city),
                 "z_ot": z, "t_ot": t, "gsop": (T_IN - t) * z})

clim_res = pd.DataFrame(rows).merge(
    norms[["city", "z_heating", "t_avg_heating"]].rename(columns={"city": "city_ru"}),
    on="city_ru", how="left")
clim_res["gsop_sp"] = (T_IN - clim_res["t_avg_heating"]) * clim_res["z_heating"]
clim_res["diff_pct"] = (clim_res["gsop"] / clim_res["gsop_sp"] - 1) * 100
clim_res.to_csv("data/processed/gsop_climate.csv", index=False)
print("\nКлиматический способ и СП:")
print(clim_res.round(1).to_string(index=False))
