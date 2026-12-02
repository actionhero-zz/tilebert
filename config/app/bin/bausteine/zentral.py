"""Kacheln: Zentralbausteine.
Aus App._control_item_build verschoben; app ist die
App (frueher self), W die Modulnamen aus webvisu (Konstanten, Helfer)."""
from __future__ import annotations

import dienste.audio
import seiten.zentral
from gemeinsam import LIGHT

from . import kachel, kachel_wenn  # noqa: F401


@kachel_wenn(lambda t: (t or "").startswith("Central"), rang=48)
def kachel_zentral(app, uuid, c, it, t):
    muuids = [m.get("uuid") for m in ((c.get("details") or {}).get("controls") or [])
              if m.get("uuid") in app.controls]
    n = 0
    n2 = len(muuids)
    if t == "CentralLightController":
        n = sum(1 for mu in muuids if LIGHT.render(app._with_uuid(mu), app.states)["on"])
        it["sublabel"] = seiten.zentral._central_sum(t, n, n2)
    elif t == "CentralAudioZone":
        n = sum(1 for mu in muuids if dienste.audio._audio_playing(app, app.controls[mu]))
        it["sublabel"] = seiten.zentral._central_sum(t, n, n2)
    elif t in ("CentralGate", "CentralWindow"):
        n = sum(1 for mu in muuids if (app._state(app.controls[mu], "position") or 0) > 0)
        it["sublabel"] = seiten.zentral._central_sum(t, n, n2)
    elif t == "CentralJalousie":
        k = sum(1 for mu in muuids if (app._state(app.controls[mu], "position") or 0) < 0.02)
        it["sublabel"] = seiten.zentral._central_sum(t, k, n2) or "Zentral"
    elif t == "CentralAlarm":
        k = sum(1 for mu in muuids if app._state(app.controls[mu], "armed"))
        it["sublabel"] = seiten.zentral._central_sum(t, k, n2)
    it.setdefault("sublabel", "Zentral")
    it.update(icon="central", on=(n > 0),
              nav={"view": "group", "kind": "central", "id": uuid})
    if n and t in ("CentralGate", "CentralWindow"):
        it.update(count=n, countTone="hint")
    elif n and t in ("CentralLightController", "CentralAudioZone"):
        it["count"] = n
