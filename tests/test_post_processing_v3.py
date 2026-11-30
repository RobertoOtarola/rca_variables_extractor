"""
test_post_processing_v3.py — Tests para las mejoras v3 de normalizer.py y validator.py.
"""

import pandas as pd

from rca_extractor.post_processing.normalizer import normalize
from rca_extractor.post_processing.validator import validate_ranges


class TestNormalizerV3Derivations:
    def test_derives_factor_de_planta_and_water_intensity_from_generation(self):
        df = pd.DataFrame(
            [
                {
                    "archivo": "fv1.pdf",
                    "tipo_de_generacion": "Fotovoltaica",
                    "potencia_nominal_bruta_mw": "10",
                    "generacion_anual_estimada_gwh_ano_1": "21.9",
                    "factor_de_planta": "N/A",
                    "consumo_agua_construccion_m3_ano_1": "3000",
                    "consumo_agua_operacion_m3_ano_1": "2190",
                    "consumo_de_agua_dulce_m3_mwh_1": "N/A",
                }
            ]
        )
        out = normalize(df)
        assert out.loc[0, "factor_de_planta"] == 0.25
        assert out.loc[0, "consumo_de_agua_dulce_m3_mwh_1"] == 0.1
        assert out.loc[0, "consumo_agua_construccion_m3_ano_1"] == 3000.0

    def test_zero_operation_water_derives_zero_intensity(self):
        df = pd.DataFrame(
            [
                {
                    "archivo": "fv_dry.pdf",
                    "tipo_de_generacion": "Fotovoltaica",
                    "potencia_nominal_bruta_mw": "9.0",
                    "consumo_agua_operacion_m3_ano_1": "0",
                    "consumo_de_agua_dulce_m3_mwh_1": "N/A",
                }
            ]
        )
        out = normalize(df)
        assert out.loc[0, "consumo_de_agua_dulce_m3_mwh_1"] == 0.0


class TestValidatorV3Ranges:
    def test_flags_unphysical_fv_capacity_factor(self):
        df = pd.DataFrame(
            [
                {
                    "archivo": "fv_bad_cf.pdf",
                    "factor_de_planta": 0.95,
                }
            ]
        )
        res = validate_ranges(df)
        assert len(res) == 1
        assert res.loc[0, "col"] == "factor_de_planta"
        assert res.loc[0, "estado"] == "fuera_de_rango"
