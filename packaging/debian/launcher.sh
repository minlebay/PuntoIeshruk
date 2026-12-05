#!/bin/sh
# Launcher for the vendored PuntoIeshruk install (Story 2.2). Relies on the
# system's own python3 (Depends: python3 >= 3.12 in DEBIAN/control) rather
# than a vendored interpreter — see that story's Design decisions for why a
# vendored venv is avoided here.
export PYTHONPATH="/opt/puntoieshruk/lib${PYTHONPATH:+:$PYTHONPATH}"
exec /usr/bin/python3 -m puntoieshruk.app "$@"
