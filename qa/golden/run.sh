#!/bin/bash
# Golden-Master gegen den Simulator (lpsim, Port 8100, Code aus diesem Checkout).
#   qa/golden/run.sh save    # Referenz vom aktuellen Stand (vor dem Umbau)
#   qa/golden/run.sh check   # nach jedem Umbauschritt: 0 Abweichungen = gleiches Verhalten
# Die Referenz (ref.json) haengt am Simulator-Stand und wird nicht eingecheckt.
set -e
cd "$(dirname "$0")"
mode=${1:-check}
docker restart lpsim > /dev/null
sleep 8
docker cp golden.py lpsim:/tmp/golden.py
if [ "$mode" = save ]; then
	docker exec lpsim python /tmp/golden.py save http://127.0.0.1:8100 /tmp/ref.json
	docker cp lpsim:/tmp/ref.json ref.json
else
	docker cp ref.json lpsim:/tmp/ref.json
	docker exec lpsim python /tmp/golden.py check http://127.0.0.1:8100 /tmp/ref.json
fi
