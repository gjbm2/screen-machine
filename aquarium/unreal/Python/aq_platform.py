"""The small complete example of a scene in Unreal: one tank, one small fish, one stone (aquarium/handover/platform/scene-script.md). Copy its shape, not
its look. Its meshes, maps and rows: aquarium/tools/platform_example.py. Its numbers: aquarium/scene/platform.json."""
import aq_scene

S = aq_scene.Scene("Platform", tank=True, scalars={"Gain": 1.0})


def skin(g, normal, dark):
    c = g.custom("skin", S.code("platform_skin"), {"UV": g.node("TextureCoordinate"), "Map": g.texture("Map", "T_Platform_Stone_C"), "VN": normal, "Dark": g.scalar("Dark", dark)}, 3,
                 [("Nrm", 3), ("Rough", 1)])
    g.to(g.custom("gain", "return C * G;", {"C": (c, "return"), "G": g.mpc("Gain")}, 3), "", "BASE_COLOR")
    g.outputs(c, NORMAL="Nrm", ROUGHNESS="Rough")


def stone():
    g = S.graph("Stone")
    skin(g, g.vertex(g.node("VertexNormalWS")), 0.3)
    g.moved(None, 0)
    return g.done()


def fish():
    row = S.species()[0]
    a = row["swing"]
    g = S.graph("Fish", two_sided=True)
    r = g.record()
    move = g.custom("fish move", S.code("platform_fish_move", A0=a[0], A1=a[1], A2=a[2], WAVE=row["wave"], PIVOT=row["pivot"], BEND=row["bend_full"]),
                    {"LP": g.node("LocalPosition"), "Nl": g.node("VertexNormalWS"), "Ex": g.axis(1, 0, 0), "Ey": g.axis(0, 1, 0), "Ez": g.axis(0, 0, 1),
                     "Phase": r["Phase"], "Amp": r["Amp"], "Bend": r["Bend"]}, 3, [("Nrm", 3)])
    skin(g, g.vertex(move, "Nrm"), 0.0)
    g.moved((move, "return"), row["wpo_cm"])
    m = g.done()
    S.instance("Fish_Gold", m, textures={"Map": "T_Platform_Fish_C"})
    S.instance("Fish_Blue", m, textures={"Map": "T_Platform_Fish_v1_C"})


def dress(st, screen):
    S.shells(st)
    t = S.file["tanks"][0]
    st.instanced("stone", "SM_Platform_Stone", [S.row(t["stone"]["at"], t["stone"]["size"], t["stone"]["yaw"], tv=t["screen"])], **aq_scene.LIT)


bring, materials, level, still, live, leave = S.steps(dress, {"stone": stone, "fish": fish})
