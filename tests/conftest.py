"""Réglages communs aux essais.

    python -m pytest --rapide       la série sans EnergyPlus, celle de la CI : à jouer avant chaque fusion

`--rapide` fait comme si EnergyPlus n'était pas installé : les essais qui le lancent se sautent d'eux-mêmes, comme
sur le poste de la CI. Les chiffres, eux, ne sont prouvés que par la série courante.
"""

import pytest


def pytest_addoption(parser):
    parser.addoption("--rapide", action="store_true", default=False,
                     help="sans EnergyPlus : les essais qui le lancent sont sautés, comme dans la CI")


def pytest_configure(config):
    if not config.getoption("--rapide"):
        return
    try:
        from honeybee_energy.config import folders
    except ImportError:
        return                                  # sans honeybee-energy, ces essais se sautent déjà
    folders._energyplus_exe = None              # pas de réglage public pour cela dans honeybee-energy
    if folders.energyplus_exe:
        raise pytest.UsageError("--rapide n'a pas su écarter EnergyPlus : honeybee-energy a changé, revoir tests/conftest.py")
