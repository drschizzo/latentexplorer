#!/bin/zsh
# Double-clic : démarre le serveur et ouvre la page.
cd "${0:A:h}"
(until nc -z 127.0.0.1 8017; do sleep .3; done; open http://localhost:8017) &
exec .venv/bin/python serveur.py "$@"
