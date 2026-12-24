"""Read or set one console variable in the shared Unreal build session, for a trial of the big tank's look.

    ... unreal_jobs add big-tank ... "bigtank_cvar r.Some.Variable" "bigtank_cvar r.Some.Variable 8" "bigtank_still ..." "bigtank_cvar r.Some.Variable 1.5"

A step of a queued job (aquarium/handover/WORKING_ON_PC22.md). The session is shared and a variable set in it stays set: the job that changes one
ends by putting it back. What the live engine runs with is not this: that is aq_quality.py and the service's start.
"""
from __future__ import annotations

import sys

from aquarium.tools import unreal_server as us


def main() -> None:
    name, *value = sys.argv[1:]
    if not all(c.isalnum() or c in "._-" for c in name + "".join(value)):
        raise SystemExit("a variable's name and a number, nothing else")
    body = "import unreal\n"
    if value:
        body += f"unreal.SystemLibrary.execute_console_command(None, '{name} {value[0]}')\n"
    body += f"log('{name} is', unreal.SystemLibrary.get_console_variable_float_value('{name}'))\n"
    if not us.session(body):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
