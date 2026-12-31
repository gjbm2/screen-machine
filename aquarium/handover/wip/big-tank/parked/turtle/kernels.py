# ------------------------------------------------------------------------------------------------- the compiled loop
# One step of every turtle costs a few tens of microseconds here; the same arithmetic in numpy (aquarium/service/tests/turtle_plain.py, kept as
# the reference: test_swim.py holds the two together to 1e-8 over 600 steps) cost 2 ms. Everything the loops read of the drawn turtle is handed
# in as arrays (_K): a cached compile would not see a number change in another file.

def _consts():
    late = .045 * np.clip((T.R - T.ARM) / T.FORE, 0, 1) ** 1.5              # the outer flipper follows a little behind (bigtank_turtle._flipper)
    grid = np.stack([late, T.ramp(.06, .36, T.R), T.ramp(.05, .34, T.R)])
    vec = np.array([T.UPPER, T.SHOULDER, T.HIP, T.GLIDING[0], T.FOLDED[0], T.GLIDING[1], T.FOLDED[1]], float)
    num = np.array([T.FRONT, T.FORE, T.ARM, T.R[1], T.HIND, T.LOOK[0], T.LOOK[1], T.RUDDER, T.TRIM[0], T.TRIM[1], float(T.HY(.13)), T.SNOUT + .13, .01,
                    T.GLIDING[2], T.FOLDED[2], T.GLIDE_AT], float)
    shell = np.stack([SHELL, _MIDDLE, _TALL, _WIDE])
    return tuple(np.ascontiguousarray(a) for a in (T.DIR.astype(float), T.ELBOW.astype(float), vec, num, grid, shell, _I.astype(np.int64),
                                                   np.stack([_F, _CHORD_MID]), HIND_AT.astype(float)))


_K = _consts()


@njit(cache=True)
def _ramp(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


@njit(cache=True)
def _neck(x, y, z, lx, ly, front):
    """bigtank_turtle.stroke's part 3: the neck bends as an arc, the head beyond it stays straight."""
    base, bend = -front + .10, .20
    d = max(base - z, 0.0)
    k = max(math.hypot(lx, ly), 1e-6)
    ux, uy = lx / k, ly / k
    th, rad, far = k * min(d / bend, 1.0), bend / k, max(d - bend, 0.0)
    fwd, off = rad * math.sin(th) + far * math.cos(th), rad * (1 - math.cos(th)) + far * math.sin(th)
    s = x * ux + y * uy
    g = off + s * (math.cos(th) - 1)
    return x + ux * g, y + uy * g, (base - fwd + s * math.sin(th)) if d > 0 else z


@njit(cache=True)
def _frame(q0, q1, q2, out):
    """A place, a step along and a step across -> out[0] along, out[1] = unit((across) x (along))."""
    tx, ty, tz = q1[0] - q0[0], q1[1] - q0[1], q1[2] - q0[2]
    m = math.sqrt(tx * tx + ty * ty + tz * tz)
    tx, ty, tz = tx / m, ty / m, tz / m
    ax, ay, az = q2[0] - q0[0], q2[1] - q0[1], q2[2] - q0[2]
    nx, ny, nz = ay * tz - az * ty, az * tx - ax * tz, ax * ty - ay * tx
    m = math.sqrt(nx * nx + ny * ny + nz * nz)
    out[0, 0], out[0, 1], out[0, 2] = tx, ty, tz
    out[1, 0], out[1, 1], out[1, 2] = nx / m, ny / m, nz / m


@njit(cache=True)
def _shape(L, phase, held, rudder, effort, fold, look, DIR, ELB, VEC, NUM, GRID, SHL, IDX, STR, HAT, new):
    """Every turtle's pieces from its pose, in its own axes: new[0] places, new[1] along, new[2] and new[3] the two ways across. The pose is
    read as the shader reads the wire record (bigtank_turtle.record with own, then posed), and laid out as bigtank_turtle.stroke lays it."""
    ns, strips, nh, nr = SHL.shape[1], STR.shape[1], HAT.shape[0], GRID.shape[1]
    per = ns + 1 + 2 * strips + 2 * nh
    FRONT, FORE, ARM, R1, HIND, LOOKX, LOOKY, RUD, TRIMA, TRIMU, HY, ZS, E = NUM[0], NUM[1], NUM[2], NUM[3], NUM[4], NUM[5], NUM[6], NUM[7], NUM[8], NUM[9], NUM[10], NUM[11], NUM[12]
    D, line, CC, NN = np.empty((nr, 3)), np.empty((nr, 3)), np.empty((nr, 3)), np.empty((nr, 3))
    q0, q1, q2, fr, d, e, u = np.empty(3), np.empty(3), np.empty(3), np.empty((2, 3)), np.empty(3), np.empty(3), np.empty(3)
    r, t, n, b = new[0], new[1], new[2], new[3]
    two_pi = 2 * math.pi
    for i in range(L.shape[0]):
        o, Li, ph = i * per, L[i], phase[i]
        # the record, and the pose read back from it
        top, most = max(effort[i, 0], effort[i, 1]), max(fold[i, 0], fold[i, 1])
        bal = (fold[i, 1] - fold[i, 0]) / most if most > .02 else 0.0
        amp, bend = top * (1 - held[i]), (effort[i, 1] - effort[i, 0]) / max(top, 1e-4)
        pect = (1 + .125 * bal) % 1.0
        bal = min(max(((pect + .5) % 1.0 - .5) * 8, -1.0), 1.0)
        fo0, fo1 = most * (1 - max(bal, 0.0)), most * (1 + min(bal, 0.0))
        flat = min(fo0, fo1) ** 1.5
        lx, ly, rud = look[i, 0] / LOOKX * LOOKX, look[i, 1] / LOOKY * LOOKY, rudder[i] / RUD * RUD
        left, right = amp * (1 - max(bend, 0.0)), amp * (1 + min(bend, 0.0))
        lift, spread = .45 * ly * (1 - flat) - .06 * flat, .42 + .30 * flat
        up, aside = TRIMU * ly * (1 - flat), TRIMA * lx * (1 - flat)
        # the shell
        for j in range(ns):
            r[o + j, 0], r[o + j, 1], r[o + j, 2] = 0.0, SHL[1, j] * Li, (SHL[0, j] - FRONT) * Li
            t[o + j, 0], t[o + j, 1], t[o + j, 2] = 0.0, 0.0, 1.0
            n[o + j, 0], n[o + j, 1], n[o + j, 2] = 1.0, 0.0, 0.0
            b[o + j, 0], b[o + j, 1], b[o + j, 2] = 0.0, 1.0, 0.0
        # the head: its length toward the tail, its top
        h = o + ns
        q0[0], q0[1], q0[2] = _neck(0.0, HY, ZS, lx, ly, FRONT)
        q1[0], q1[1], q1[2] = _neck(0.0, HY, ZS + E, lx, ly, FRONT)
        q2[0], q2[1], q2[2] = _neck(E, HY, ZS, lx, ly, FRONT)
        _frame(q0, q1, q2, fr)
        s = -1.0 if fr[1, 1] < 0 else 1.0
        for k in range(3):
            r[h, k], t[h, k], b[h, k] = q0[k] * Li, fr[0, k], fr[1, k] * s
        n[h, 0] = b[h, 1] * t[h, 2] - b[h, 2] * t[h, 1]
        n[h, 1] = b[h, 2] * t[h, 0] - b[h, 0] * t[h, 2]
        n[h, 2] = b[h, 0] * t[h, 1] - b[h, 1] * t[h, 0]
        for sd in range(2):
            side = -1.0 if sd == 0 else 1.0
            am = left if sd == 0 else right
            fo = fo0 if sd == 0 else fo1
            trim = up + aside if sd == 0 else up - aside
            # a front flipper (bigtank_turtle._flipper): its line and frame at each station, then the strips between
            gtw = NUM[13] + (NUM[14] - NUM[13]) * fo
            for j in range(nr):
                turns = ph - GRID[0, j]
                a = two_pi * turns
                c1, s1, c2, s2, c3, s3, c4, s4 = math.cos(a), math.sin(a), math.cos(2 * a), math.sin(2 * a), math.cos(3 * a), math.sin(3 * a), math.cos(4 * a), math.sin(4 * a)
                p = turns % 1.0
                tw = math.radians(72 - 100 * (_ramp(.20, .417, p) - _ramp(.86, 1.0, p)))
                back = (math.radians(72) - tw) / math.radians(100)
                m = 0.0
                for k in range(3):
                    dk = DIR[0, k] + c1 * DIR[1, k] + s1 * DIR[2, k] + c2 * DIR[3, k] + s2 * DIR[4, k] + c3 * DIR[5, k] + s3 * DIR[6, k] + c4 * DIR[7, k] + s4 * DIR[8, k]
                    ek = VEC[0, k] + FORE * (ELB[0, k] + c1 * ELB[1, k] + s1 * ELB[2, k] + c2 * ELB[3, k] + s2 * ELB[4, k])
                    gd = VEC[3, k] + (VEC[4, k] - VEC[3, k]) * fo
                    ge = VEC[5, k] + (VEC[6, k] - VEC[5, k]) * fo
                    d[k], e[k] = gd + (dk - gd) * am, ge + (ek - ge) * am
                    m += d[k] * d[k]
                tw = gtw + (tw - gtw) * am
                tw -= trim * (1.0 if trim >= 0 else 1 - am * (1 - back))
                m = math.sqrt(m)
                if j == 0:
                    u[0], u[1], u[2] = e[0] / ARM, e[1] / ARM, e[2] / ARM
                bl = GRID[1, j]
                x, y, z = u[0] * (1 - bl) + d[0] / m * bl, u[1] * (1 - bl) + d[1] / m * bl, u[2] * (1 - bl) + d[2] / m * bl
                m = math.sqrt(x * x + y * y + z * z)
                x, y, z = x / m, y / m, z / m
                D[j, 0], D[j, 1], D[j, 2] = x, y, z
                hh = max(math.hypot(x, y), 1e-3)
                co, si = x / hh, y / hh
                ct, st = math.cos(tw * GRID[2, j]), math.sin(tw * GRID[2, j])
                CC[j, 0], CC[j, 1], CC[j, 2] = -z * co * ct - si * st, -z * si * ct + co * st, hh * ct
                NN[j, 0], NN[j, 1], NN[j, 2] = -si * ct + z * co * st, co * ct + z * si * st, -hh * st
            ax = ay = az = 0.0
            line[0, 0], line[0, 1], line[0, 2] = VEC[1, 0], VEC[1, 1], VEC[1, 2]
            for j in range(1, nr):
                ax += (D[j, 0] + D[j - 1, 0]) / 2 * R1
                ay += (D[j, 1] + D[j - 1, 1]) / 2 * R1
                az += (D[j, 2] + D[j - 1, 2]) / 2 * R1
                line[j, 0], line[j, 1], line[j, 2] = ax + VEC[1, 0], ay + VEC[1, 1], az + VEC[1, 2]
            for m_ in range(strips):
                j, f, row = IDX[m_], STR[0, m_], h + 1 + sd * strips + m_
                cx, cy, cz = CC[j, 0] + (CC[j + 1, 0] - CC[j, 0]) * f, CC[j, 1] + (CC[j + 1, 1] - CC[j, 1]) * f, CC[j, 2] + (CC[j + 1, 2] - CC[j, 2]) * f
                m = math.sqrt(cx * cx + cy * cy + cz * cz)
                cx, cy, cz = cx / m, cy / m, cz / m
                nx, ny, nz = NN[j, 0] + (NN[j + 1, 0] - NN[j, 0]) * f, NN[j, 1] + (NN[j + 1, 1] - NN[j, 1]) * f, NN[j, 2] + (NN[j + 1, 2] - NN[j, 2]) * f
                m = math.sqrt(nx * nx + ny * ny + nz * nz)
                nx, ny, nz = nx / m, ny / m, nz / m
                r[row, 0] = (line[j, 0] + (line[j + 1, 0] - line[j, 0]) * f + cx * STR[1, m_]) * side * Li
                r[row, 1] = (line[j, 1] + (line[j + 1, 1] - line[j, 1]) * f + cy * STR[1, m_]) * Li
                r[row, 2] = (line[j, 2] + (line[j + 1, 2] - line[j, 2]) * f + cz * STR[1, m_]) * Li
                cx, nx = cx * side, nx * side
                t[row, 0], t[row, 1], t[row, 2] = cx, cy, cz
                n[row, 0], n[row, 1], n[row, 2] = nx, ny, nz
                b[row, 0], b[row, 1], b[row, 2] = cy * nz - cz * ny, cz * nx - cx * nz, cx * ny - cy * nx
            # a hind flipper (stroke's part 2): a flat paddle swung, spread and curled
            a = side * (spread + .05 * math.sin(two_pi * ph) * am) + rud
            upp = lift + .10 * math.cos(two_pi * ph) * am
            sa, ca = math.sin(a), math.cos(a)
            for m_ in range(nh):
                row = h + 1 + 2 * strips + sd * nh + m_
                for which in range(3):
                    l = HAT[m_] + (E if which == 1 else 0.0)
                    c = E if which == 2 else 0.0
                    y = upp * l * l / HIND * .8 - .02 * l / HIND
                    q = q0 if which == 0 else q1 if which == 1 else q2
                    q[0], q[1], q[2] = side * VEC[2, 0] + sa * l + side * c * ca, VEC[2, 1] + y, VEC[2, 2] + ca * l - side * c * sa
                _frame(q0, q1, q2, fr)
                for k in range(3):
                    r[row, k], t[row, k], n[row, k] = q0[k] * Li, fr[0, k], fr[1, k]
                b[row, 0] = t[row, 1] * n[row, 2] - t[row, 2] * n[row, 1]
                b[row, 1] = t[row, 2] * n[row, 0] - t[row, 0] * n[row, 2]
                b[row, 2] = t[row, 0] * n[row, 1] - t[row, 1] * n[row, 0]


@njit(cache=True)
def _place(stall, R, xi, who, dt, was, new, pr, pt, pn, pb, ln, ln0, slope, attack, most):
    """The new pieces into the body. With `stall`: first cap each plate's lift by how it met the water in the step just gone (its own speed
    through the water, and how its piece moved on the body), against the frame it had then."""
    per = pr.shape[0] // who.shape[0]
    for i in range(who.shape[0]):
        if stall:
            Rm, x = R[who[i]], xi[who[i]]
            vx, vy, vz = Rm[0, 0] * x[0] + Rm[1, 0] * x[1] + Rm[2, 0] * x[2], Rm[0, 1] * x[0] + Rm[1, 1] * x[1] + Rm[2, 1] * x[2], Rm[0, 2] * x[0] + Rm[1, 2] * x[1] + Rm[2, 2] * x[2]
            wx, wy, wz = Rm[0, 0] * x[3] + Rm[1, 0] * x[4] + Rm[2, 0] * x[5], Rm[0, 1] * x[3] + Rm[1, 1] * x[4] + Rm[2, 1] * x[5], Rm[0, 2] * x[3] + Rm[1, 2] * x[4] + Rm[2, 2] * x[5]
            for e in range(i * per, (i + 1) * per):
                ux = vx + wy * was[e, 2] - wz * was[e, 1] + (new[0, e, 0] - was[e, 0]) / dt
                uy = vy + wz * was[e, 0] - wx * was[e, 2] + (new[0, e, 1] - was[e, 1]) / dt
                uz = vz + wx * was[e, 1] - wy * was[e, 0] + (new[0, e, 2] - was[e, 2]) / dt
                vt, vn = ux * pt[e, 0] + uy * pt[e, 1] + uz * pt[e, 2], ux * pn[e, 0] + uy * pn[e, 1] + uz * pn[e, 2]
                attack[e] = math.atan2(vn, abs(vt))
                want = slope[e] * abs(vt * vn) / max(vt * vt + vn * vn, 1e-9)        # sin x cos of the angle of attack
                ln[e] = ln0[e] * (most / max(want, 1e-9) if want > most else 1.0)
    for e in range(pr.shape[0]):
        for k in range(3):
            was[e, k] = new[0, e, k]
            pr[e, k], pt[e, k], pn[e, k], pb[e, k] = new[0, e, k], new[1, e, k], new[2, e, k], new[3, e, k]


@njit(cache=True)
def _sense(R, xi, who, dt, lag, fresh, fwd, now, u, pitch, roll, rates, rise, path, side):
    for i in range(who.shape[0]):
        Rm, x = R[who[i]], xi[who[i]]
        k = 1.0 if fresh else min(dt / .6, 1.0)                              # its own feel of where it points: evened over half a second
        m = 0.0
        for c in range(3):
            fwd[i, c] += (-Rm[c, 2] - fwd[i, c]) * k
            m += fwd[i, c] * fwd[i, c]
        m = math.sqrt(m)
        for c in range(3):
            fwd[i, c] /= m
        now[i] = -(x[0] * Rm[0, 2] + x[1] * Rm[1, 2] + x[2] * Rm[2, 2])
        u[i] += (now[i] - u[i]) * min(dt / 1.5, 1.0)
        pitch[i] = math.asin(min(max(fwd[i, 1], -1.0), 1.0))
        roll[i] = math.asin(min(max(Rm[1, 0], -1.0), 1.0))
        late = 1.0 if fresh else min(dt / lag, 1.0)                          # felt a little late: a reflex answering the very last step's rate would chatter
        for c in range(3):                                                   # about its own right, up and tail axes
            rates[i, c] += (Rm[0, c] * x[3] + Rm[1, c] * x[4] + Rm[2, c] * x[5] - rates[i, c]) * late
        rise[i] = x[1]
        path[i] += (math.atan2(rise[i], max(u[i], .12)) - path[i]) * min(dt / 3.0, 1.0)       # the slope it is really going along, over a beat
        sd = x[0] * Rm[0, 0] + x[1] * Rm[1, 0] + x[2] * Rm[2, 0]             # how fast it is sliding to its right
        side[i] += (sd - side[i]) * (1.0 if fresh else min(dt / .5, 1.0))


@njit(cache=True)
def _act(dt, who, turn, speed, climb, hang, settle, breathe, wfold, calm, gaze, lift, beating, hz, air, nod, u, now, pitch, rates, rise, path, side,
         phase, held, rudder, effort, fold, look, L, mass, sink, NUM, RX):
    """What each turtle does with its body this step to get what it wants (Reflex.act has the words)."""
    GLIDE_AT = NUM[15]
    hz0, slow, quick, burst, STRIDE_, STEER_, SLIP_, LUNGS_, G = RX[0], RX[1], RX[2], RX[3], RX[4], RX[5], RX[6], RX[7], RX[8]
    for i in range(who.shape[0]):
        still = hang[i] or settle[i] or breathe[i]
        want = 0.0 if still else max(speed[i], 0.0)
        # beats and glides: a beat starts and ends with the flipper level on its way back
        before = math.floor(phase[i] - GLIDE_AT)
        rate = burst * want / (STRIDE_ * L[i]) * (1.12 if climb[i] > .25 else 1.0)             # beats a second that would carry it a little faster than it wants
        hz[i] += (min(max(rate, slow * hz0), quick * hz0) - hz[i]) * min(dt / 1.0, 1.0)
        if beating[i]:
            phase[i] += hz[i] * dt
        done = beating[i] and math.floor(phase[i] - GLIDE_AT) > before
        off = abs(turn[i] + rates[i, 1]) > .10                                               # it is not turning as it means to: worth a beat to put right
        if done and ((u[i] > 1.04 * want and not off) or still):
            beating[i] = False
        if (not beating[i]) and (now[i] < .80 * want or off) and not still:
            beating[i] = True
        held[i] += ((0.0 if beating[i] else 1.0) - held[i]) * min(dt / .45, 1.0)
        # the turn
        right = -rates[i, 1]                                                                 # how fast it is turning to the right now
        slip = side[i] / max(abs(u[i]), .15)                                                 # sliding sideways, it turns its nose the way it is really going
        lean = min(max(turn[i] / STEER_ + 3.0 * (turn[i] - right) + SLIP_ * slip, -1.0), 1.0)    # what the turn takes, and more until it turns as it means to
        k = min(dt / .6, 1.0)
        effort[i, 0] += ((1 + min(lean, 0.0) * .45) * (1 - .9 * wfold[i, 0]) - effort[i, 0]) * k
        effort[i, 1] += ((1 - max(lean, 0.0) * .45) * (1 - .9 * wfold[i, 1]) - effort[i, 1]) * k
        k = min(dt / .8, 1.0)
        fold[i, 0] += ((1.0 if settle[i] else wfold[i, 0]) - fold[i, 0]) * k
        fold[i, 1] += ((1.0 if settle[i] else wfold[i, 1]) - fold[i, 1]) * k
        rudder[i] += (-.75 * lean * (1 - min(fold[i, 0], fold[i, 1]) ** 1.5) - rudder[i]) * min(dt / .5, 1.0)
        # the head: into the turn, and up or down for the climb; the hind flippers follow its look up
        p_err = (0.0 if still else climb[i]) - pitch[i]
        nod[i] = min(max(nod[i] + .5 * (p_err if still else climb[i] - path[i]) * dt, -.3), .3)   # a beat sinks it a little: it holds its nose up by what that takes
        a0 = min(max(.55 * lean, -.55), .55)
        a1 = min(max(1.6 * p_err + nod[i] - .8 * rates[i, 0] + (.45 if breathe[i] else 0.0), -.5), .5)
        if calm[i]:
            a0, a1 = gaze[i, 0], gaze[i, 1]
        k = min(dt / .5, 1.0)
        look[i, 0] += (a0 - look[i, 0]) * k
        look[i, 1] += (a1 - look[i, 1]) * k
        # the lungs: swimming, it is trimmed level and climbs by its flippers
        heavy = .35 if settle[i] else -.6 if breathe[i] else min(max(2.5 * rise[i], -1.0), 1.0) if hang[i] else -lift[i]
        air[i] += min(max(heavy - air[i], -dt / 3), dt / 3)
        sink[who[i]] = air[i] * LUNGS_ * mass[i] * G


@njit(cache=True)
def _push(R, X, xi, who, pr, mu, L, mass, air, floor, surface, glass, walls, SHL, RX, out, low):
    """Each turtle's pushes on its pieces for Swim.step(push=), newtons, world: where the lungs' lift really acts (ahead of the weight), and with
    `walls` the sand's, the air's and the glass's (bit 1, 2, 4): a firm bed with grip under whatever touches it, the weight of whatever is lifted out
    of the water, and a pane that gives two centimetres and never pulls. Nothing is moved: these are forces. Returns the hardest of them;
    low[i]: the lowest point of each shell."""
    ns = SHL.shape[1]
    per = pr.shape[0] // who.shape[0]
    LUNGS_, G, AHEAD = RX[7], RX[8], RX[9]
    worst = 0.0
    for i in range(who.shape[0]):
        Rm, Xm, x, o = R[who[i]], X[who[i]], xi[who[i]], i * per
        share = mass[i] * G / ns
        low[i] = 1e9
        for j in range(per):
            e = o + j
            rx = Rm[0, 0] * pr[e, 0] + Rm[0, 1] * pr[e, 1] + Rm[0, 2] * pr[e, 2]
            ry = Rm[1, 0] * pr[e, 0] + Rm[1, 1] * pr[e, 1] + Rm[1, 2] * pr[e, 2]
            rz = Rm[2, 0] * pr[e, 0] + Rm[2, 1] * pr[e, 1] + Rm[2, 2] * pr[e, 2]
            y = Xm[1] + ry
            vx, vy, vz = x[0] + x[4] * rz - x[5] * ry, x[1] + x[5] * rx - x[3] * rz, x[2] + x[3] * ry - x[4] * rx
            half = SHL[2, j] * L[i] / 2 if j < ns else .06 * L[i] if j == ns else .02 * L[i]
            px = py = pz = 0.0
            if j < ns:
                low[i] = min(low[i], y - half)
            if walls & 1:
                deep = max(floor - (y - half), 0.0)
                if deep > 0:
                    py += share * (deep / .01) - 60.0 * vy                   # a centimetre of give carries its share of the weight
                    px -= 40.0 * vx
                    pz -= 40.0 * vz
            if walls & 2:
                py -= mu[e] * G * min(max((y + half - surface) / (2 * half), 0.0), 1.0)
            if walls & 4:                                                    # z: the glass stands at `glass`, the water behind it (z below)
                wide = SHL[3, j] * L[i] / 2 if j < ns else half
                deep = max(Xm[2] + rz + wide - glass, 0.0)
                if deep > 0:
                    pz -= max(share * (deep / .02) + 60.0 * vz, 0.0)
            out[e, 0], out[e, 1], out[e, 2] = px, py, pz
        level = math.sqrt(min(max(1 - Rm[1, 2] ** 2, .09), 1.0))                               # how far from upright its length lies
        arm = (pr[o + ns - 1, 2] - pr[o, 2]) * level                                           # from the first shell piece to the last, metres across
        f = -air[i] * LUNGS_ * mass[i] * G * AHEAD * L[i] * level / arm                        # light: up in front, down behind
        out[o, 1] += f
        out[o + ns - 1, 1] -= f
        for e in range(o, o + per):
            worst = max(worst, abs(out[e, 0]), abs(out[e, 1]), abs(out[e, 2]))
    return worst
