"""
Synthetic NRW training dataset generator.

Honesty note (see README): this generates SIMULATED data for model training
and evaluation. It is explicitly not presented as real utility data anywhere
in this system. The ground-truth `is_leak` label exists ONLY for evaluating
model performance after training — it is never fed into the Isolation
Forest itself, since Isolation Forest is unsupervised by design. Using the
label at training time would be a form of leakage that invalidates the
entire evaluation.

Generation model, per synthetic zone, per day over a 180-day window:
- Normal zones: NRW% fluctuates around a realistic baseline (8-14%) with
  weekly seasonality (lower consumption/higher relative NRW on weekends)
  and Gaussian noise. Night flow stays low and stable relative to daytime
  flow (normal domestic/commercial usage drops overnight).
- Leak zones: at a random day within the window, a leak onset begins and
  persists (leaks don't self-resolve without intervention). From onset:
    * night_flow_ratio rises (leak flow continues 24/7, so night flow
      becomes a much larger fraction of daytime flow — this is the single
      most diagnostic real-world NRW signal, used deliberately here)
    * pressure drops gradually (uncontrolled outflow reduces system pressure)
    * NRW% climbs over the following days as the leak persists/worsens
  This models a *gradual-onset* leak, which is realistic and also harder to
  catch than an instant step-change — a fair test for the model.

Output: data/synthetic/nrw_dataset.csv
"""
import numpy as np
import pandas as pd
from pathlib import Path

RNG_SEED = 42
N_ZONES = 60
N_DAYS = 180
LEAK_ZONE_FRACTION = 0.15  # ~15% of zones develop a leak during the window

OUTPUT_PATH = Path(__file__).resolve().parents[2] / "data" / "synthetic" / "nrw_dataset.csv"


def generate_zone_timeseries(zone_id: int, rng: np.random.Generator, has_leak: bool) -> pd.DataFrame:
    days = np.arange(N_DAYS)
    weekday = days % 7  # 0-4 weekday, 5-6 weekend

    # Baseline daily input flow (L/min average) — varies per zone (different zone sizes)
    base_input_flow = rng.uniform(600, 1400)

    # Baseline NRW% for this zone — every real network has SOME loss even when healthy
    baseline_nrw_pct = rng.uniform(8.0, 14.0)

    # Baseline night flow ratio (night flow / daytime flow) when healthy — should be low,
    # since legitimate consumption drops overnight.
    baseline_night_ratio = rng.uniform(0.08, 0.18)

    baseline_pressure = rng.uniform(3.5, 5.0)  # bar

    leak_onset_day = rng.integers(40, N_DAYS - 30) if has_leak else None

    rows = []
    for d in days:
        is_weekend = weekday[d] >= 5
        weekly_factor = 0.92 if is_weekend else 1.0  # slightly lower legitimate consumption on weekends

        noise = rng.normal(0, 1)

        leak_active = has_leak and d >= leak_onset_day
        days_since_onset = (d - leak_onset_day) if leak_active else 0

        if leak_active:
            # Leak severity grows over time (uncontrolled, worsening) up to a cap
            severity = min(days_since_onset / 25.0, 1.0)  # ramps up over ~25 days, then plateaus
            nrw_pct = baseline_nrw_pct + severity * rng.uniform(12, 22) + noise
            night_ratio = baseline_night_ratio + severity * rng.uniform(0.35, 0.65) + rng.normal(0, 0.02)
            pressure = baseline_pressure - severity * rng.uniform(0.6, 1.4) + rng.normal(0, 0.05)
        else:
            nrw_pct = baseline_nrw_pct + noise * 1.5
            night_ratio = baseline_night_ratio + rng.normal(0, 0.015)
            pressure = baseline_pressure + rng.normal(0, 0.08)

        input_flow = base_input_flow * weekly_factor + rng.normal(0, 15)
        nrw_pct = max(nrw_pct, 0.5)  # floor — NRW% can't sensibly go negative in this model
        night_ratio = max(night_ratio, 0.02)

        rows.append({
            "zone_synth_id": zone_id,
            "day": d,
            "weekday": weekday[d],
            "input_flow_avg": round(input_flow, 2),
            "nrw_percentage": round(nrw_pct, 2),
            "night_flow_ratio": round(night_ratio, 4),
            "pressure_bar": round(max(pressure, 0.2), 2),
            "is_leak": int(leak_active),
        })

    df = pd.DataFrame(rows)

    # Rolling 7-day average NRW% and deviation from it — a leak shows up as a
    # departure from the zone's OWN recent history, which is a more robust
    # signal than an absolute threshold across different zones.
    #
    # IMPORTANT: this must exclude the CURRENT day's NRW% from its own
    # baseline, matching exactly how app/services/ai_service.py computes
    # this feature at inference time (it explicitly excludes the current
    # NRWRecord when querying prior records). Using pandas' default
    # .rolling(window=7), which includes the current row, would make the
    # training feature definition diverge from the production feature
    # definition — a real bug that was caught during review, not a
    # hypothetical one. shift(1) before rolling ensures only PRIOR days
    # are averaged, exactly like the production query.
    df["nrw_rolling_7d"] = df["nrw_percentage"].shift(1).rolling(window=7, min_periods=1).mean()
    df["nrw_rolling_7d"] = df["nrw_rolling_7d"].fillna(df["nrw_percentage"])  # first day of a zone: no prior history, deviation defaults to 0
    df["nrw_deviation_from_rolling"] = df["nrw_percentage"] - df["nrw_rolling_7d"]

    return df


def main():
    rng = np.random.default_rng(RNG_SEED)
    leak_zone_ids = set(
        rng.choice(N_ZONES, size=int(N_ZONES * LEAK_ZONE_FRACTION), replace=False)
    )

    all_frames = []
    for zone_id in range(N_ZONES):
        has_leak = zone_id in leak_zone_ids
        all_frames.append(generate_zone_timeseries(zone_id, rng, has_leak))

    dataset = pd.concat(all_frames, ignore_index=True)

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    dataset.to_csv(OUTPUT_PATH, index=False)

    print(f"Generated {len(dataset)} rows across {N_ZONES} zones ({N_DAYS} days each).")
    print(f"Zones with an injected leak: {len(leak_zone_ids)} ({len(leak_zone_ids)/N_ZONES*100:.1f}%)")
    print(f"Total leak-positive days (ground truth): {dataset['is_leak'].sum()} "
          f"({dataset['is_leak'].mean()*100:.2f}% of all rows)")
    print(f"Written to: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
