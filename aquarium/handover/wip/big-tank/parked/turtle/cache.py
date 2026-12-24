import pickle,sys,os
from aquarium.tools import bigtank_turtle as U
D='/tmp/claude-1000/s/509632751876/scratchpad/turtle/'
def skin(new=False):
    if new or not os.path.exists(D+'skin.pkl'): pickle.dump(U.Skin(px=1536),open(D+'skin.pkl','wb'))
    return pickle.load(open(D+'skin.pkl','rb'))
if __name__=='__main__': skin(True)
