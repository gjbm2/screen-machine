# PC22: after pulling 1 Dec (OpenCV pin, finsbury's own tests)

Written for a session on PC22. Made on the laptop on 1 Dec (commits `8fb683f4`, `e6c2ea48`). Pulling brings the code.
Steps 1 and 2 below change PC22's machine and are not in git, so someone on PC22 has to do them. When all four are
done, delete this note and its line in CLAUDE.md.

## 1. Python packages: OpenCV below 5, headless only

`requirements.txt` changed:
- **Now:** `opencv-python-headless>=4.5.0,<5`.
- **Removed:** `opencv-python`.

OpenCV 5 has no `cv2.CascadeClassifier`. Under OpenCV 5, `routes/reframe.py`'s face framing fails. It logs a warning
and frames the centre, and nothing else warns you. The laptop's `.venv` had 5.0.0.93 of both packages; PC22's may too.

```
cd ~/dev/screen-machine
.venv/bin/python -c "import cv2; print(cv2.__version__, hasattr(cv2, 'CascadeClassifier'))"
.venv/bin/pip uninstall -y opencv-python opencv-python-headless
.venv/bin/pip install -r requirements.txt
.venv/bin/python -c "import cv2; print(cv2.__version__, hasattr(cv2, 'CascadeClassifier'))"   # 4.x True
```

- **Why both are uninstalled:** both packages write the same `cv2` folder. Removing only one can leave a broken
  `cv2`, so take both out before reinstalling.
- **Other venvs:** on the laptop, none of `~/.venvs/sm-*` has `cv2`. If one on PC22 does, check it the same way.
- **Then:** restart Flask (`./start.sh restart flask`). Reframing runs in the Flask process.
- **Check:** `tests/unit/test_reframe.py` no longer skips its face test. It fails while OpenCV 5 is installed.

## 2. finsbury's live-schedule tests now live in `deployments/finsbury/tests/`

- **Moved:** `tests/unit/test_scheduler_e2e_house.py` is now `deployments/finsbury/tests/test_house_schedules.py`.
- **Moved:** the live-schedule half of `tests/unit/test_day_ring.py` is now
  `deployments/finsbury/tests/test_live_rings.py`.
- **What stayed:** the generic half of `test_day_ring.py` and its shared runner, `tests/unit/ring_kit.py`.
- **What they read:** `routes/scheduler/<id>.json`, which is only on PC22. They skip anywhere else.

What was run on the laptop:
- A copy of north's and south's live schedules, read through the API at 09:40 on 1 Dec. All 39 tests that use them
  pass.
- **Not run:** cloud's and the-beast's tests. Neither had a running scheduler to copy, so those 6 tests have only been
  skipped so far.

**On PC22:**
```
.venv/bin/python -m pytest -q -p no:cacheprovider deployments/finsbury/tests tests/unit/test_day_ring.py
```
- **Expect:** everything passes. Anything still skipped names a screen whose live schedule PC22 lacks.
- **If one fails:** the live schedule and the test disagree. Settle which one is right; don't just change the
  assertion.

## 3. The overnight run includes the site's tests

- **What changed:** `scripts/overnight-e2e` now also runs `deployments/<SM_DEPLOYMENT>/tests`. It reads
  `SM_DEPLOYMENT` from `.env`.
- **What PC22 needs:** `.env` must say `SM_DEPLOYMENT=finsbury`. Without it the run leaves these tests out, and
  nothing warns you.

## 4. Frontend

The Transitions page no longer hard-codes its screens; it reads them from the deployment. To ship it, run
`scripts/deploy-frontend`. No config is involved.

## What did not change

- **Deployment files:** `deployments/finsbury/` gained only the `tests/` folder. No screen, room, schedule or service
  file changed.
- **Live schedules:** none of `routes/scheduler/*.json` was touched.
