"""
post_processing/validator.py — Valida rangos científicos y detecta outliers.

Basado en literatura de proyectos ERNC en Chile (SEIA, CNE, IRENA).
"""

import logging
import pandas as pd
from dataclasses import dataclass

log = logging.getLogger("rca_extractor")


@dataclass
class RangeRule:
    col: str
    min_val: float
    max_val: float
    unit: str
    note: str = ""


# ── Rangos válidos para proyectos ERNC en Chile ───────────────────────────────
RANGE_RULES: list[RangeRule] = [
    RangeRule("potencia_nominal_bruta_mw", 0.1, 2000, "MW"),
    RangeRule("superficie_total_intervenida_ha", 0.01, 50000, "ha"),
    RangeRule("intensidad_de_uso_de_suelo_ha_mw_1", 0.01, 200, "ha/MW"),
    RangeRule("vida_util_anos", 5, 60, "años"),
    RangeRule("generacion_anual_estimada_gwh_ano_1", 0.1, 10000, "GWh/año"),
    RangeRule(
        "factor_de_planta",
        0.05,
        0.80,
        "—",
        note="FV Chile ~0.15-0.40; Eólica ~0.20-0.60; CSP c/almacenamiento hasta ~0.75; >0.80 probable PR/disponibilidad",
    ),
    RangeRule("perdida_de_cobertura_vegetal_ha", 0, 50000, "ha"),
    RangeRule("emisiones_mp10_t_ano_1", 0, 10000, "t/año"),
    RangeRule("emisiones_mp2_5_t_ano_1", 0, 5000, "t/año"),
    RangeRule("consumo_agua_construccion_m3_ano_1", 0, 5_000_000, "m³/año"),
    RangeRule("consumo_agua_operacion_m3_ano_1", 0, 10_000_000, "m³/año"),
    RangeRule(
        "consumo_de_agua_dulce_m3_mwh_1",
        0,
        20,
        "m³/MWh",
        note="FV casi 0; CSP húmedo hasta 3; >20 probable error",
    ),
    # ── Rangos adicionales: Eólica ────────────────────────────────────────────
    RangeRule("numero_aerogeneradores", 1, 300, "unidades"),
    RangeRule("potencia_unitaria_aerogenerador_kw", 500, 20_000, "kW"),
    RangeRule("altura_buje_m", 40, 200, "m"),
    RangeRule("diametro_rotor_m", 30, 280, "m"),
    RangeRule("numero_aspas_por_aerogenerador", 2, 4, "unidades"),
    RangeRule("velocidad_arranque_m_s", 2, 6, "m/s"),
    RangeRule("velocidad_nominal_m_s", 8, 18, "m/s"),
    RangeRule("velocidad_parada_m_s", 20, 35, "m/s"),
    # ── Rangos adicionales: Fotovoltaica ──────────────────────────────────────
    RangeRule("potencia_pico_mwp", 0.1, 2000, "MWp"),
    RangeRule("numero_modulos_paneles", 100, 5_000_000, "unidades"),
    RangeRule("irradiacion_ghi_kwh_m2_ano_1", 1200, 3500, "kWh/m²/año"),
    RangeRule("transformacion_superficie_km2_gw_1", 1, 100, "km²/GW"),
    RangeRule("erosion_suelo_ha", 0, 5000, "ha"),
    RangeRule("mortalidad_aves_ind_mw_ano_1", 0, 100, "ind/MW/año"),
]


@dataclass
class ValidationResult:
    archivo: str
    col: str
    valor: float
    estado: str  # "ok" | "fuera_de_rango" | "outlier_3sigma"
    mensaje: str = ""


def validate_ranges(df: pd.DataFrame) -> pd.DataFrame:
    """
    Valida rangos para cada fila y columna.
    Devuelve DataFrame con columnas: archivo, col, valor, estado, mensaje.
    """
    results = []
    for rule in RANGE_RULES:
        if rule.col not in df.columns:
            continue
        col_data = df[["archivo", rule.col]].dropna(subset=[rule.col])
        for _, row in col_data.iterrows():
            val = row[rule.col]
            if val < rule.min_val or val > rule.max_val:
                results.append(
                    ValidationResult(
                        archivo=row["archivo"],
                        col=rule.col,
                        valor=round(val, 6),
                        estado="fuera_de_rango",
                        mensaje=f"Valor {val:.4g} fuera de [{rule.min_val}, {rule.max_val}] {rule.unit}",
                    )
                )
    return (
        pd.DataFrame([vars(r) for r in results])
        if results
        else pd.DataFrame(columns=["archivo", "col", "valor", "estado", "mensaje"])
    )


def detect_outliers(df: pd.DataFrame, sigma: float = 3.0) -> pd.DataFrame:
    """
    Detecta outliers por columna usando z-score > sigma.
    Opera solo sobre columnas numéricas con al menos 10 valores.
    """
    results = []
    numeric_cols = [r.col for r in RANGE_RULES if r.col in df.columns]
    for col in numeric_cols:
        series = df[col].dropna()
        if len(series) < 10:
            continue
        mean, std = series.mean(), series.std()
        if std == 0:
            continue
        z = (series - mean) / std
        outlier_idx = z[z.abs() > sigma].index
        for idx in outlier_idx:
            val = df.loc[idx, col]
            results.append(
                {
                    "archivo": df.loc[idx, "archivo"],
                    "col": col,
                    "valor": round(val, 6),
                    "estado": "outlier_3sigma",
                    "z_score": round(z[idx], 2),
                    "mensaje": f"z={z[idx]:.2f} (media={mean:.3g}, σ={std:.3g})",
                }
            )
    return (
        pd.DataFrame(results)
        if results
        else pd.DataFrame(columns=["archivo", "col", "valor", "estado", "z_score", "mensaje"])
    )


def completeness_report(df: pd.DataFrame) -> pd.DataFrame:
    """Reporte de completitud por variable."""
    rows = []
    for col in df.columns:
        if col in ("archivo", "escaneado"):
            continue
        n_total = len(df)
        n_null = df[col].isna().sum()
        n_na_str = (df[col].astype(str).str.strip().str.upper() == "N/A").sum()
        n_missing = int(n_null + n_na_str)
        n_present = n_total - n_missing
        rows.append(
            {
                "variable": col,
                "presentes": n_present,
                "faltantes": n_missing,
                "completitud_pct": round(n_present / n_total * 100, 1),
            }
        )
    return pd.DataFrame(rows).sort_values("completitud_pct", ascending=False)
