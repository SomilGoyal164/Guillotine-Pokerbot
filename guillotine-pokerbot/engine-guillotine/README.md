# ISTC Pokerbots: Guillotine Hold'em kit

Everything you need to write a poker bot for the ISTC Pokerbots Mock
(All-Nighter Edition) and play it on your own computer.

**You only work in `bots/`.** Your bot is `bots/my_bot.py`, and that file
is the one you upload. Everything else is the kit: leave it as it is.

## Start

You need Python 3.12 ([python.org/downloads](https://www.python.org/downloads/);
on Windows, tick "Add python.exe to PATH" when installing) and git.

macOS and Linux:

```sh
git clone https://github.com/ISTC27/engine-guillotine.git
cd engine-guillotine
./dealer setup
./dealer play bots/my_bot.py house:caller
```

Windows (PowerShell):

```powershell
git clone https://github.com/ISTC27/engine-guillotine.git
cd engine-guillotine
.\dealer setup
.\dealer play bots/my_bot.py house:caller
```

`setup` runs once. It gives the kit its own Python environment (`.venv`)
and installs what the kit needs there; `dealer` uses it from then on.

Then read **`docs/bot-guide.pdf`** (how to write a bot) and
**`docs/variant.pdf`** (the game's rules).

## What's here

| | |
|---|---|
| `bots/` | **yours**: `my_bot.py` (the one you upload), `example.py`, and any other bots you write. `pkbot/` in here is the library your bots import: keep it next to them, don't edit it |
| `docs/` | the bot guide and the rulebook (PDF) |
| `logs/` | your match logs, one `.tell` file per match |
| `config.py` | your local settings (hands per match, ...) |
| `dealer` | the tool you run (`dealer.cmd` on Windows) |
| `engine/` | the game engine, the same code the server runs |
| `dev/` | for the organisers: tests and document sources. You can ignore it |

## dealer

```sh
./dealer play bots/my_bot.py house:caller     # one match; also house:random, house:tight, or another bot file
./dealer bench bots/my_bot.py bots/example.py # 10 matches, seats swapped
./dealer read logs/<match>.tell               # a match, hand by hand
./dealer stats logs/<match>.tell              # the match summary
./dealer check bots/my_bot.py                 # the server's upload checks
./dealer update                               # the latest kit, during the event
```

`./dealer <command> --help` lists the options.

Prefer pip? `pip install istc-pkbots-guillotine`, then `dealer new my-bot`
makes the same folder.

MIT licence.
