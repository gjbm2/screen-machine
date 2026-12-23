"""Lay the anemones' hooks into a tree: python3 hook.py <root>"""
import sys
from pathlib import Path
root=Path(sys.argv[1])/"aquarium/service/world"
def edit(name, pairs):
    p=root/name; t=p.read_text()
    for a,b in pairs:
        assert t.count(a)==1,(name,t.count(a),a); t=t.replace(a,b)
    p.write_text(t)
edit("sim.py",[
 ("from aquarium.service.world.animals import Animals\n","from aquarium.service.world.anemones import Anemones\nfrom aquarium.service.world.animals import Animals\n"),
 ("        self.school = School(self)\n","        self.school = School(self)\n        self.anemones = Anemones.load(scene_dir, seed, night)\n        self.guests = self.cast.column(\"controller\") == \"anemone\"\n        self.sharks = self.cast.slots(\"reef_shark\")\n"),
 ("        a.move(self.water, self.terrain, self.t, DT)\n\n","        a.move(self.water, self.terrain, self.t, DT)\n        self._anemones()\n\n    def _anemones(self) -> None:\n        a, e = self.animals, self.anemones\n        if not e.n:\n            return\n        if self.tick % 2:\n            e.step(2 * DT, self.night.level)                # 30 a second: Unreal draws what is between\n        else:\n            about = np.flatnonzero(a.active)\n            e.look(a.pos[about], a.L[about], self.guests[about], a.pos[self.sharks[a.active[self.sharks]]])\n\n"),
 ("        return P.pack_state(groups,","        groups += self.anemones.groups(self.cast.n)\n        return P.pack_state(groups,"),
 ('                "events": self.programme.history[-5:],','                "anemones_open": [round(float(o), 2) for o in self.anemones.open],\n                "events": self.programme.history[-5:],'),
])
edit("runner.py",[
 ("        self.cast = Cast(self.seed)\n","        self.cast = Cast(self.seed)\n        self.anemones = Anemones.load(self.scene_dir, self.seed)\n"),
 ("        from aquarium.service.world.cast import Cast\n","        from aquarium.service.world.anemones import Anemones\n        from aquarium.service.world.cast import Cast\n"),
 ("        return self.epoch, self.cast.roster()\n","        return self.epoch, np.concatenate([self.cast.roster(), self.anemones.rows(self.cast.n)])\n"),
 ("        return self.cast.control_list()\n","        return self.cast.control_list() + self.anemones.control_list()\n"),
 ("from pathlib import Path\n\nfrom aquarium.service.world import EVENTS\n","from pathlib import Path\n\nimport numpy as np\n\nfrom aquarium.service.world import EVENTS\n"),
])
edit("brain.py",[
 ("        self.home, self.then, self.has_then =","        self.host = np.full(n, -1)                          # which anemone it lives in (anemones.py)\n        self.home, self.then, self.has_then ="),
 ('            self.home[i] = home["pos"]\n            at = home["pos"] + self._dome(home["radius"], len(i))\n','            self.home[i], self.host[i] = home["pos"], w.anemones.nearest(home["pos"])\n            middle, wide = self._crown(i[0], s)\n            at = middle + self._dome(wide, len(i))\n'),
 ("    def _anemone(self, i, s) -> None:\n        w, a, rng = self.w, self.w.animals, self.w.rng\n        L, home = a.L[i], self.home[i]\n","    def _crown(self, i, s):\n        \"\"\"(where the middle of its anemone is, how far it goes from there): both shrink when that one closes.\"\"\"\n        k = self.host[i]\n        return self.w.anemones.bed(k) if k >= 0 else (self.home[i], s[\"range\"])\n\n    def _anemone(self, i, s) -> None:\n        w, a, rng = self.w, self.w.animals, self.w.rng\n        L, (home, wide) = a.L[i], self._crown(i, s)\n"),
 ('            return self._roam(i, home + self._dome(s["range"] * 0.6, 1)[0] + [0, 0.5 * L, 0], s["roam"], rng.uniform(2, 7))\n',
  '            if self.host[i] >= 0:\n                return self._roam(i, w.anemones.lie(self.host[i], rng), 0.4 * s["roam"], rng.uniform(2, 7))\n            return self._roam(i, home + self._dome(s["range"] * 0.6, 1)[0] + [0, 0.5 * L, 0], s["roam"], rng.uniform(2, 7))\n'),
 ('home + self._dome(s["range"] * 0.8, 1)[0]','home + self._dome(wide * 0.8, 1)[0]'),
 ('            to = self.home[i] + self._dome(0.5 * s["range"], 1)[0]\n','            middle, wide = self._crown(i, s)\n            to = middle + self._dome(0.5 * wide, 1)[0]\n'),
])
