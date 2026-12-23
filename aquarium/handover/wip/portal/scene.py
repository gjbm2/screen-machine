"""scene.py <out.png>: five frames of the real aquarium source (no screen, so its poster) with the window over them."""
import sys, os; from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parents[4])); os.environ.setdefault("SM_DEPLOYMENT", "laptop")
import cupy as cp, stream_service.plugins.sources.aquarium as m
from PIL import Image
from stream_service.gpu import RenderContext
ctx = RenderContext(gpu=0, width=2560, height=1440, fps=60)
src = m.Aquarium(); ps = {k: (v.get("default") if isinstance(v, dict) else v.default) for k, v in m.Aquarium.params.items()}
with ctx.device:
    src.setup(ctx, ps); out = cp.zeros((1440, 2560, 4), cp.uint8)
    for k in range(5): src.render(k / 60, 1 / 60, out)
    print("broken", src.broken, "portal px", src.portal.n); Image.fromarray(cp.asnumpy(out)[..., :3]).resize((1280, 720)).save(sys.argv[1]); src.close()
