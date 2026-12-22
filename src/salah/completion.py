"""Static shell completions built from salah's public options and tables."""

import re

from .cities import CITIES
from .methods import MADHABS, METHODS

SHELLS = ("bash", "zsh", "fish")

_FREE_VALUES = ("--lat", "--lon", "--tz", "--offset", "--month")
_FLAGS = ("--json", "--next", "--watch", "--no-notify", "--set", "--show-config",
          "--cities", "--version", "--help", "-h")


def completion_script(shell: str) -> str:
    choices = {
        ("--city",): sorted(CITIES),
        ("--method", "-m"): sorted(METHODS),
        ("--madhab",): MADHABS,
        ("--format", "-f"): ("12h", "24h"),
        ("--completion",): SHELLS,
    }
    # All three shells expect simple words, not arbitrary strings or expressions.
    for values in choices.values():
        if not all(re.fullmatch(r"[a-z0-9][a-z0-9-]*", value) for value in values):
            raise ValueError("invalid built-in completion word")

    return {"bash": _bash, "zsh": _zsh, "fish": _fish}[shell](choices)


def _bash(choices) -> str:
    options = [opt for names in choices for opt in names] + list(_FREE_VALUES + _FLAGS)
    cases = "\n".join(
        f"        {'|'.join(names)}) words='{' '.join(values)}' ;;"
        for names, values in choices.items()
    )
    return f"""_salah() {{
    local cur="${{COMP_WORDS[COMP_CWORD]}}" words word
    COMPREPLY=()
    case "${{COMP_WORDS[COMP_CWORD-1]}}" in
{cases}
        {'|'.join(_FREE_VALUES)}) return 0 ;;
        *) words='{' '.join(options)}' ;;
    esac
    for word in $words; do
        if [[ "$word" == "$cur"* ]]; then
            COMPREPLY+=("$word")
        fi
    done
}}
complete -F _salah salah"""


def _zsh(choices) -> str:
    specs = []
    for names, values in choices.items():
        for name in names:
            specs.append(f"'{name}:{names[0][2:]}:({' '.join(values)})'")
    specs.extend(f"'{name}:{name[2:]}:'" for name in _FREE_VALUES)
    specs.extend(f"'{name}'" for name in _FLAGS)
    args = " \\\n        ".join(specs)
    return f"""_salah() {{
    _arguments {args}
}}
compdef _salah salah"""


def _fish(choices) -> str:
    lines = ["complete -c salah -f"]
    for names, values in choices.items():
        options = " ".join(_fish_option(name) for name in names)
        lines.append(f"complete -c salah {options} -x -a '{' '.join(values)}'")
    lines.extend(f"complete -c salah {_fish_option(name)} -x" for name in _FREE_VALUES)
    lines.extend(f"complete -c salah {_fish_option(name)}" for name in _FLAGS)
    return "\n".join(lines)


def _fish_option(name: str) -> str:
    return f"-l {name[2:]}" if name.startswith("--") else f"-s {name[1:]}"
