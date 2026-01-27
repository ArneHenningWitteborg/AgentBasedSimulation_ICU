"""
Simulation utilities for ICU bed allocation scenarios.
"""

from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from config import SimulationConfig, PatientConfig, ICUPolicy

EMERGENCY_URGENCY_LEVEL = 1


@dataclass
class SimulationResult:
    """Container for simulation outputs."""

    patients: pd.DataFrame
    daily_stats: pd.DataFrame


def generate_patients(
    sim_config: SimulationConfig,
    patient_config: PatientConfig,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """Generate patient arrivals and characteristics."""
    dataset_sizes = sim_config.dataset_sizes or SimulationConfig().dataset_sizes
    dataset_size = dataset_sizes.get(sim_config.dataset_size, dataset_sizes["medium"])
    arrival_days = rng.integers(0, sim_config.simulation_days, size=dataset_size)
    urgency = rng.choice(
        patient_config.urgency_levels,
        size=dataset_size,
        p=patient_config.urgency_weights,
    )
    severity = rng.integers(
        patient_config.severity_min, patient_config.severity_max + 1, size=dataset_size
    )
    length_of_stay = rng.normal(
        patient_config.los_mean, patient_config.los_std, size=dataset_size
    )
    length_of_stay = np.clip(
        np.round(length_of_stay).astype(int),
        patient_config.los_min,
        patient_config.los_max,
    )
    departments = rng.choice(
        patient_config.departments,
        size=dataset_size,
        p=patient_config.department_weights,
    )
    procedure_types = patient_config.procedure_types
    procedures = [rng.choice(procedure_types[dept]) for dept in departments]
    ages = rng.normal(patient_config.age_mean, patient_config.age_std, size=dataset_size)
    ages = np.clip(
        np.round(ages).astype(int), patient_config.age_min, patient_config.age_max
    )

    patients = pd.DataFrame(
        {
            "patient_id": np.arange(1, dataset_size + 1),
            "arrival_day": arrival_days,
            "urgency": urgency,
            "severity": severity,
            "length_of_stay": length_of_stay,
            "department": departments,
            "procedure": procedures,
            "age": ages,
        }
    )
    patients = (
        patients.sort_values(["arrival_day", "patient_id"])
        .reset_index(drop=True)
        .set_index("patient_id", drop=True)
    )
    return patients


def _quota_shortfall(
    active_patient_ids: List[int],
    patients: pd.DataFrame,
    sim_config: SimulationConfig,
) -> Dict[str, float]:
    quotas = sim_config.department_quotas or SimulationConfig().department_quotas
    if active_patient_ids:
        valid_ids = patients.index.intersection(active_patient_ids)
        current_departments = patients.loc[valid_ids, "department"].tolist()
        current_counts = pd.Series(current_departments).value_counts()
    else:
        current_counts = pd.Series(dtype=int)
    shortfall = {}
    for department, quota in quotas.items():
        target = sim_config.total_icu_beds * quota
        shortfall[department] = target - current_counts.get(department, 0)
    return shortfall


def _order_waiting_list(
    waiting_ids: List[int],
    patients: pd.DataFrame,
    sim_config: SimulationConfig,
    active_patient_ids: List[int],
) -> List[int]:
    """Return waiting list ordered according to the selected ICU policy."""
    if not waiting_ids:
        return []
    waiting_df = patients.loc[
        waiting_ids,
        ["arrival_day", "length_of_stay", "urgency", "severity", "department"],
    ].copy()
    # Reset index to make patient_id accessible as a column for sorting
    waiting_df = waiting_df.reset_index()
    if sim_config.icu_policy == ICUPolicy.FCFS:
        return (
            waiting_df.reset_index()
            .sort_values(["arrival_day", "patient_id"])
            .set_index("patient_id")
            .index.tolist()
        )
    if sim_config.icu_policy == ICUPolicy.SHORTEST_STAY:
        # Lower urgency values indicate more urgent cases, so sort ascending by urgency.
        return waiting_df.sort_values(
            ["length_of_stay", "urgency", "arrival_day", "patient_id"]
        )["patient_id"].tolist()
    if sim_config.icu_policy == ICUPolicy.QUOTA_BASED:
        shortfall = _quota_shortfall(active_patient_ids, patients, sim_config)
        waiting_df["shortfall"] = waiting_df["department"].map(shortfall).fillna(0)
        # Prioritize: 1) Largest quota shortfall, 2) Urgency (lower=better), 
        # 3) Severity (higher=better), 4) Arrival day, 5) Patient ID
        return waiting_df.sort_values(
            ["shortfall", "urgency", "severity", "arrival_day", "patient_id"],
            ascending=[False, True, False, True, True],
        )["patient_id"].tolist()
    # Default: URGENCY policy - sort by urgency, severity, arrival_day, and patient_id
    return waiting_df.sort_values(
        ["urgency", "severity", "arrival_day", "patient_id"], ascending=[True, False, True, True]
    )["patient_id"].tolist()


def _available_beds(
    sim_config: SimulationConfig, waiting_ids: List[int], occupied: int, patients: pd.DataFrame
) -> int:
    available = sim_config.total_icu_beds - occupied
    if available <= 0:
        return 0
    if sim_config.emergency_reserve_beds <= 0:
        return available
    has_urgent = any(
        patients.at[pid, "urgency"] == EMERGENCY_URGENCY_LEVEL for pid in waiting_ids
    )
    if has_urgent:
        return available
    return max(available - sim_config.emergency_reserve_beds, 0)


def run_simulation(
    sim_config: SimulationConfig,
    patient_config: PatientConfig,
    rng: Optional[np.random.Generator] = None,
) -> SimulationResult:
    """Run the ICU bed allocation simulation."""
    rng = rng or np.random.default_rng(sim_config.random_seed)
    patients = generate_patients(sim_config, patient_config, rng)
    patients["admitted"] = False
    patients["admission_day"] = pd.NA
    patients["discharge_day"] = pd.NA
    patients["waiting_days"] = pd.NA

    waiting_list: List[int] = []
    active_patients: Dict[int, int] = {}
    daily_stats = []

    for day in range(sim_config.simulation_days):
        discharged_today = []
        for patient_id in list(active_patients.keys()):
            active_patients[patient_id] -= 1
            if active_patients[patient_id] <= 0:
                discharged_today.append(patient_id)
                del active_patients[patient_id]
                patients.at[patient_id, "discharge_day"] = day

        arrivals_today = patients.index[patients["arrival_day"] == day].tolist()
        waiting_list.extend(arrivals_today)

        capacity_today = _available_beds(
            sim_config, waiting_list, len(active_patients), patients
        )
        admitted_today = []
        if capacity_today > 0 and waiting_list:
            ordered_waiting = _order_waiting_list(
                waiting_list, patients, sim_config, list(active_patients.keys())
            )
            admitted_today = ordered_waiting[:capacity_today]
            waiting_list = [pid for pid in waiting_list if pid not in admitted_today]
            for patient_id in admitted_today:
                active_patients[patient_id] = int(
                    patients.at[patient_id, "length_of_stay"]
                )
            patients.loc[admitted_today, "admitted"] = True
            patients.loc[admitted_today, "admission_day"] = day
            patients.loc[admitted_today, "waiting_days"] = (
                day - patients.loc[admitted_today, "arrival_day"]
            )

        daily_stats.append(
            {
                "day": day,
                "new_arrivals": len(arrivals_today),
                "new_admissions": len(admitted_today),
                "discharges": len(discharged_today),
                "occupied_beds": len(active_patients),
                "waiting_count": len(waiting_list),
                "bed_utilization": len(active_patients) / sim_config.total_icu_beds,
            }
        )

    remaining_patients = list(active_patients.keys())
    patients.loc[remaining_patients, "discharge_day"] = sim_config.simulation_days
    not_admitted = ~patients["admitted"]
    patients.loc[not_admitted, "waiting_days"] = (
        sim_config.simulation_days - patients.loc[not_admitted, "arrival_day"]
    )

    daily_stats_df = pd.DataFrame(daily_stats)
    return SimulationResult(patients=patients, daily_stats=daily_stats_df)


def gini_coefficient(values: np.ndarray) -> float:
    """Compute the Gini coefficient using the relative mean difference formula."""
    values = np.array(values, dtype=float)
    if values.size == 0:
        return 0.0
    if np.all(values == 0):
        return 0.0
    sorted_values = np.sort(values)
    indices = np.arange(1, len(values) + 1)
    numerator = np.sum((2 * indices - len(values) - 1) * sorted_values)
    return numerator / (len(values) * np.sum(sorted_values))


def calculate_summary_metrics(
    result: SimulationResult, sim_config: SimulationConfig
) -> Dict[str, float]:
    """Calculate key summary metrics for the simulation."""
    admitted = result.patients[result.patients["admitted"]]
    admission_rate = admitted.shape[0] / result.patients.shape[0]
    waiting_times = admitted["waiting_days"].dropna().astype(float)
    utilization = result.daily_stats["bed_utilization"].mean()
    urgency_corr = admitted[["urgency", "waiting_days"]].corr(method="spearman").iloc[0, 1]
    if pd.isna(urgency_corr):
        urgency_corr = 0.0

    return {
        "admission_rate": admission_rate,
        "average_waiting_days": waiting_times.mean() if not waiting_times.empty else 0.0,
        "median_waiting_days": waiting_times.median() if not waiting_times.empty else 0.0,
        "p90_waiting_days": waiting_times.quantile(0.9) if not waiting_times.empty else 0.0,
        "average_utilization": utilization,
        "gini_waiting_time": gini_coefficient(waiting_times.values),
        "urgency_waiting_correlation": urgency_corr,
        "waiting_time_variance": waiting_times.var() if not waiting_times.empty else 0.0,
        "unserved_patients": int(result.patients.shape[0] - admitted.shape[0]),
        "icu_beds": sim_config.total_icu_beds,
    }


def calculate_department_metrics(result: SimulationResult) -> pd.DataFrame:
    """Summarize admissions and waiting times by department."""
    admitted = result.patients[result.patients["admitted"]]
    if admitted.empty:
        return pd.DataFrame(
            columns=["department", "admissions", "share", "avg_waiting_days"]
        )
    admissions = admitted.groupby("department").size().rename("admissions")
    waiting = admitted.groupby("department")["waiting_days"].mean().rename(
        "avg_waiting_days"
    )
    dept_summary = (
        pd.concat([admissions, waiting], axis=1)
        .reset_index()
        .sort_values("admissions", ascending=False)
    )
    dept_summary["share"] = dept_summary["admissions"] / dept_summary["admissions"].sum()
    return dept_summary
