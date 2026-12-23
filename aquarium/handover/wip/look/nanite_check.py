"""Triangles that miss Nanite, run inside the session (repo root):
    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_server py "$(cat aquarium/handover/wip/look/nanite_check.py)"
Right: only the snow, the panes of water and the surface are listed under "no nanite". Any coral or rock there costs tens of ms a frame."""
import unreal
rows=[]
for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    for c in a.get_components_by_class(unreal.StaticMeshComponent):
        m=c.get_editor_property('static_mesh')
        if not m: continue
        n=c.get_instance_count() if isinstance(c,unreal.InstancedStaticMeshComponent) else 1
        rows.append((m.get_num_triangles(0)*n, m.get_num_nanite_triangles(), m.get_num_triangles(0), n, str(a.get_actor_label()), m.get_name()))
rows.sort(reverse=True)
unreal.log('AQ: '+repr(('comps',len(rows),'no nanite',[(r[4],r[2],r[3]) for r in rows if not r[1]][:60])))
unreal.log('AQ: '+repr(('top fallback',rows[:12])))
unreal.log('AQ: '+repr(('sum fallback of nanite ones',sum(r[0] for r in rows if r[1]), 'sum non-nanite', sum(r[0] for r in rows if not r[1]))))
