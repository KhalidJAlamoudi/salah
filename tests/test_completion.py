"""Shell completions are static and don't need a saved location."""

import pytest

from salah import cli
from salah.cities import CITIES
from salah.methods import MADHABS, METHODS


@pytest.mark.parametrize("shell,registration", [
    ("bash", "complete -F _salah salah"),
    ("zsh", "compdef _salah salah"),
    ("fish", "complete -c salah"),
])
def test_completion_without_config(shell, registration, monkeypatch, capsys):
    monkeypatch.setattr(cli, "load", lambda: pytest.fail("unexpected config read"))
    assert cli.main(["--completion", shell]) == 0
    result = capsys.readouterr()
    assert result.err == ""
    assert registration in result.out

    for option, values in [
        ("city", CITIES),
        ("method", METHODS),
        ("madhab", MADHABS),
        ("format", ("12h", "24h")),
    ]:
        flag = f"-l {option} " if shell == "fish" else f"--{option}"
        line = next(line for line in result.out.splitlines() if flag in line)
        assert all(value in line for value in values)


def test_completion_is_opt_in(monkeypatch):
    monkeypatch.setattr(cli, "load", cli.Config)
    with pytest.raises(SystemExit, match="no location"):
        cli.main([])


def test_unknown_shell(capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(["--completion", "unknown"])
    assert exc.value.code == 2
    assert "--completion" in capsys.readouterr().err
