# salah

Offline prayer times in your terminal — accurate astronomical calculation, no
internet, no API keys, no account.

```console
$ salah --city makkah
2026-03-20  (Asia/Riyadh)  method: Umm al-Qura, Makkah
──────────────────────────────────
Fajr     05:03
Sunrise  06:22
Dhuhr    12:26
Asr      15:47
Maghrib  18:30
Isha     19:52

10 Shawwal 1447 AH

next: Asr at 15:47 (in 2h 05m)
```

## Why

- **Offline.** Positions and times are computed locally from the solar
  declination and equation of time. Nothing leaves your machine.
- **All major calculation methods** — MWL, ISNA, Egypt, Umm al-Qura, Karachi,
  Dubai, Kuwait, Qatar, Singapore, Turkey, Tehran — plus per-prayer minute
  offsets.
- **Asr madhab** (Shafi/Hanafi), 12h or 24h, Hijri date, month calendars.
- **Watch mode** — `salah --watch` shows a live countdown and pops a desktop
  notification when a prayer arrives (`--no-notify` to silence it).
- **Built-in city table** so `salah --city riyadh` just works, and any
  `--lat/--lon` pair works too.

## Install

```console
pipx install salah-cli
```

or from source:

```console
git clone https://github.com/KhalidJAlamoudi/salah
cd salah && pip install .
```

## Usage

Save a location once, then plain `salah` works:

```console
salah --set --city jeddah --method makkah
salah
```

Ad-hoc and scripted use:

```console
salah --lat 21.42 --lon 39.83 --tz Asia/Riyadh   # explicit coordinates
salah --next --json                              # countdown, machine-readable
salah --watch                                    # live countdown, notifies at each prayer (Ctrl+C to stop)
salah --month 2026-03 --city cairo               # full month table
salah --city london --format 12h                 # 12-hour clock
salah --city makkah --offset fajr=2              # nudge one prayer by 2 min
```

Custom method angles are a one-liner from Python:

```python
from datetime import date
from zoneinfo import ZoneInfo
from salah.methods import Method
from salah.times import compute

custom = Method("custom", "Local", fajr_angle=17.0, isha_angle=16.0)
pt = compute(date.today(), 24.71, 46.67, ZoneInfo("Asia/Riyadh"), custom)
print(pt["fajr"])
```

## Calculation methods

| Key | Angles (Fajr / Isha) |
| --- | --- |
| `mwl` | 18.0° / 17.0° |
| `isna` | 15.0° / 15.0° |
| `egypt` | 19.5° / 17.5° |
| `makkah` | 18.5° / 90 min after Maghrib |
| `karachi` | 18.0° / 18.0° |
| `dubai` | 18.2° / 18.2° |
| `kuwait` | 18.0° / 17.5° |
| `qatar` | 18.0° / 90 min after Maghrib |
| `singapore` | 20.0° / 18.0° |
| `turkey` | 18.0° / 17.0° |
| `tehran` | 17.7° / 14.0° |

Pick what your local mosque or authority uses — a union is not possible, and
`--offset` is there for fine tuning. Times are approximate; always confirm with
your mosque for the start of a prayer.

## Accuracy

Times come from the same solar geometry used by PrayTimes-based calculators and
are within a minute in the test suite. High-latitude cities (above ~48°) where
the sun never reaches the twilight angle fall back to a proportional night
split.

## Shell completion

`salah --completion SHELL` prints a script for Bash, Zsh or Fish. It needs no saved
location. The script completes options and built-in values for `--city`,
`--method` (`-m`), `--madhab` and `--format` (`-f`) without running `salah` on
each Tab press. Regenerate it after upgrading to pick up new cities or methods.

**Bash** — save the script:

```bash
mkdir -p ~/.local/share/salah
salah --completion bash > ~/.local/share/salah/completion.bash
```

Add `source ~/.local/share/salah/completion.bash` to `~/.bashrc`.

**Zsh** — save the script:

```zsh
mkdir -p ~/.local/share/salah
salah --completion zsh > ~/.local/share/salah/completion.zsh
```

Add `source ~/.local/share/salah/completion.zsh` to `~/.zshrc` after completion
initialization (`autoload -Uz compinit && compinit` if not already configured).

**Fish** — save it in Fish's completions directory for automatic loading:

```fish
mkdir -p ~/.config/fish/completions
salah --completion fish > ~/.config/fish/completions/salah.fish
```

Open a new shell, type `salah --city ku` and press Tab.

## Development

```console
pip install -e .[dev]
pytest
```

## License

MIT
