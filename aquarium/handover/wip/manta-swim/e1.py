exec(open('/tmp/claude-1000/s/509632751876/scratchpad/manta/put.py').read())
put('bigtank_manta_swim.py',[
 ('        s.bend, s.v_bend = _follow(s.bend, s.v_bend, s.turn * (1 - s.ease_off * min(fall, .85))','''        # (The hardest turns are for something close: there the pull comes at once and little is eased. Come slow and nose up out of a climb it had turned
        # 20 degrees after six seconds, now 70: checks/noseturn.py. A gentle one builds up, and does not go past what was asked)
        hard = _clip((abs(s.turn) - .23) / .04, 0.0, 1.0)
        due_lag, rounded = s.due_lag + (.5 - s.due_lag) * hard, s.round + (s.round_hard - s.round) * hard
        s.bend, s.v_bend = _follow(s.bend, s.v_bend, s.turn * (1 - (s.ease_off + (.4 - s.ease_off) * hard) * min(fall, .85))'''),
 ('.25 if undoing else s.due_lag)','.25 if undoing else due_lag)'),
 ('+ s.trim + s.round * max(','+ s.trim + rounded * max('),
 ('"roll_first": 1.0,','"roll_first": 1.0, "round_hard": 2.0,'),
])
