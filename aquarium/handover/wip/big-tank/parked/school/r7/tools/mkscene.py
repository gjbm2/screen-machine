import sys, json; from load import scene
import shutil; shutil.copy(scene(sys.argv[2:]), sys.argv[1]); print(sys.argv[1])
