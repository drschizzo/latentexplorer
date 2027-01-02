"""Lance l'explorateur latent sur http://localhost:8017."""

import argparse
from pathlib import Path

import uvicorn

from latent.application import application
from latent.chemins import CARTES, MODELE

if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--modele", type=Path, default=MODELE)
    a.add_argument("--port", type=int, default=8017)
    a.add_argument("--neural-engine", action="store_true", help="un peu plus lent sur M1 Max, mais laisse le GPU libre")
    a.add_argument("--cartes", type=Path, default=CARTES, help="où ranger les cartes enregistrées")
    a = a.parse_args()
    uvicorn.run(application(a.modele, not a.neural_engine, a.cartes), host="127.0.0.1", port=a.port, log_level="warning")
