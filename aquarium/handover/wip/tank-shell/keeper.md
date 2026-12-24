# tank-shell: the keeper's notes

**The owner has ruled (24 Dec, 09:25), and it overturns the first design and the keeper's first notes here:** "no no no ... we shouldn't show a PICTURE OF A
TANK, the face of the screen should BE the front face of the tank."

So the shell is the INSIDE of a tank whose front glass is the TV's picture:

- Front pane = the pane from `aquarium/service/panes.py`, corner to corner (1.65 x 0.928 m), in its plane, no set-back. All five views use that one front. Depth is the view's.
- Gone, not hidden behind a setting: rim, trim, hood, hanging lamps in view, stand, shelf, the room's wall, the tank's outside, the drawn green glass edge, the dry band above the water.
- What there is: the two end walls starting exactly at the picture's left and right edges (both show alike, about 12 % of the
  width each: the eye stands in front of each screen, `panes.panes(scale=1.0, eye_back=1.5, eye_drop=0.065, strength=0.0)`, the owner, 09:35), the back wall, two back corners, the bed meeting the glass along the picture's bottom edge, the surface from below meeting the picture's top edge as a
  shivering mirror of the tank's contents, and the lamps' light through it (its pools, its ripple on the bed and back wall). Lamps are lights only.
- Water fills to the picture's top edge. The terrarium is the same box with its water a third of the way up and its own walls above; its lamps are out of sight above the top edge too.
- Keep what is good and still true: the ripple field, the mirror under the surface, the end walls as mirrors, the depth squash with the real eye, the Unreal shaders for those.

- 24 Dec, 23:06. From 23:02:07 to 23:02:50 (penguins: to 23:03:52) the shared files in aquarium/scene, service and tools were, by mistake, those of 22:08. They are put back, and I found no edit of yours missing. **Any test, film or reading whose python started in those seconds ran on old code: run it again.** Look also that your last edit before 23:02 is still in its file.

## 24 Dec, 23:18: hold your Unreal jobs for a while

The cichlid tank goes live next and takes `Content/Aquarium/TankShell` with it, as it is since 22:26. **Queue no job that writes in that folder until this line says "copy done".** Go on with everything that needs no Unreal.
After that, one thing first: the surface mirror of 22:36 costs the cichlid tank about 3 to 4 ms a window (P4000, single readings: translucent 1.6 before, 4.8 after). Its end walls are painted, and its stones stand close: find how many of the 56 steps such a view needs, and make the count the view's own.

## 24 Dec, 23:30: the card `tank-shell-2-engine`, looked at

Accepted as the base for the tank views: the bar tank's surface and end walls, the spots' light on the bed, the waterline of the half-filled one. I do not put it to the owner: the stand-in stones and branches would be what he judges. No more rounds on the empty tank. What is left for you is the surface mirror's cost (23:18 above), after the copy.
