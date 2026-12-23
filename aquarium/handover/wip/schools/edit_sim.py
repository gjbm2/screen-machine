import sys
from pathlib import Path
p=Path(sys.argv[1]); s=p.read_text()
def r(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a); s=s.replace(a,b)
r("from scipy.spatial import cKDTree\n\n","\n")
r("from aquarium.service.world.programme import Programme\n","from aquarium.service.world.programme import Programme\nfrom aquarium.service.world.school import NEAR, School\n")
r("NEAR = 8                            # neighbours each animal knows\n","")
r("""        self.fear, self.away = np.zeros(n), np.zeros((n, 3))
""","")
r("""        self.scare = np.array([s.get("scare", 0.0) for s in self.cast.species])[self.cast.sp]
        self.spacing = self.cast.column("spacing").astype(float)
""","")
r("        self.passes: list = []\n","        self.passes: list = []\n        self.school = School(self)\n")
r("            self._look_out()\n        self._crowd()\n","        self.school.step()\n")
i=s.index("    def _crowd(self)"); j=s.index("    def message(self")
s=s[:i]+s[j:]
p.write_text(s)
