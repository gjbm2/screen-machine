"""tree2 -> run: the same, but every tool works in the private project AquariumBoat and keeps its own scene.json, stamps, session and log. python mkrun.py G [SRC DST]
python mkrun.py G base2 runold: the tree without the boat, to build and look at the old reef in the same project (never both at once: a build replaces the plug-in)."""
import sys,subprocess,pathlib
G=pathlib.Path(sys.argv[1]); SRC,DST=(sys.argv[2:4] if len(sys.argv)>3 else ('tree2','run')); R=G/DST; BOAT=(R.name=='run')
subprocess.run(['rsync','-a','--delete','--exclude=__pycache__',f'{G}/{SRC}/',f'{R}/'],check=True)
def ed(f,*prs):
    p=R/'aquarium'/f; t=p.read_text()
    for a,b,n in prs:
        assert t.count(a)==n,(f,a,t.count(a)); t=t.replace(a,b)
    p.write_text(t)
ed('tools/unreal_run.py',('return workspace() / "unreal" / "Aquarium"','return workspace() / "unreal" / "AquariumBoat"',1),
   ('out = ws / "unreal" / "made"','out = proj_dir() / "work" / "made"',1),('p = ws / "unreal" / "scene.json"','p = proj_dir() / "work" / "scene.json"',1),
   ('ws / "unreal" / "swim','proj_dir() / "work" / "swim',2),*[('(hull := a / "boat" / "boat.glb")','(hull := proj_dir() / "work" / "boat.glb")',1)]*BOAT)
ed('tools/unreal_server.py',('workspace() / "unreal" / "push_cmd.py"','ur.proj_dir() / "work" / "push_cmd.py"',1),('workspace() / "unreal" / "session.pid"','ur.proj_dir() / "work" / "session.pid"',2),
   ('workspace() / "unreal" / "session.log"','ur.proj_dir() / "work" / "boatlog.log"',2),('\\\\session.log','\\\\boatlog.log',1))
ed('unreal/Python/rc_client.py',('"session.log" in str','"boatlog.log" in str',1))
ed('unreal/Python/aq_lib.py',('os.path.join(PROJECT, "..")','os.path.join(PROJECT, "work")',1))
ed('tools/unreal_build.py',('"--project", default="Aquarium"','"--project", default="AquariumBoat"',1),('    main = project_dir() / "Content"\n','    return                                   # the private copy: never a link\n    main = project_dir() / "Content"\n',1))
ed('tools/sea_check.py',('default="AquariumDev"','default="AquariumBoat"',1),('"--adapter", type=int, default=0','"--adapter", type=int, default=1',1),('ADAPTER = 0','ADAPTER = 1',1))
ed('unreal/Plugins/SMAquarium/Source/SMAquarium/Private/SMEncoder.cpp',('HangSeconds = 10.0','HangSeconds = 90.0',1))      # the driver stands still for 30 s at a time today
print(DST+' tree ready')
