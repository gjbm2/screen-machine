import pathlib
from aquarium.tools import fake_engine as F
F.loop_dir=lambda: pathlib.Path(__file__).parent/'loop'
F.main()
