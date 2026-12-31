# Guillotine Pokerbot

A collection of heads-up poker bots built for the **ISTC Pokerbots Mock · All-Nighter Edition**, 29–30 December 2026.

**[Final bot — A13 cap500](bots/final_a13.py)** · [Game rules](engine-guillotine/docs/variant.pdf) · [Local results](results/final_confirmation_summary.md) · [Source index](SOURCES.csv)

The central decision comes after the river. The highest community card is about to disappear. You can give up one of your two private cards to save it, but your opponent makes the same decision in secret. If both players sacrifice, the offers cancel and the community card is cut.

Say the board is **A♠ K♦ Q♣ J♥ 4♠** and you hold **10♣ 2♦**. Giving up the deuce saves your ace-high straight if your opponent keeps. If the opponent alone offers, you get the straight for free. That distinction makes the opponent’s willingness to sacrifice part of the value of your hand.

## Run a local match

Use **Python 3.12**. The repository includes the [ISTC engine](https://github.com/ISTC27/engine-guillotine) at version 1.0.0. Its setup command creates an isolated environment and installs the pinned evaluators and NumPy. Run these commands from the repository root.

### Linux or macOS

```bash
cd engine-guillotine
chmod +x dealer
./dealer setup
./dealer check ../bots/final_a13.py
./dealer play ../bots/final_a13.py house:caller --hands 100 --seed 42
./dealer play ../bots/final_a13.py ../bots/guillotine_v9.py --hands 1000 --seed 123
```

### Windows PowerShell

```powershell
Set-Location engine-guillotine
.\dealer.cmd setup
.\dealer.cmd check ..\bots\final_a13.py
.\dealer.cmd play ..\bots\final_a13.py house:caller --hands 100 --seed 42
```

A seed fixes the deal. A13 uses its own random draws and adapts its simulation budget to the clock, so chip totals can vary between runs. For comparisons, play both seats on each seed and use several independent seeds. See the [kit guide](engine-guillotine/README.md) for replay commands.

## How A13 plays

A13 runs as a single Python file. It requires the engine’s bot API and `eval7`, with no separate strategy file or network service. Its opponent statistics start fresh each match.

| Stage | Decision |
| --- | --- |
| Preflop | Use a starting-hand table and opponent raise frequencies to select an action. With chips behind and a legal call, a proposed fold becomes a call when the opponent’s **total wager is below 500**. A wager of exactly 500 returns to the underlying policy. The threshold does not cap our own raises. |
| Flop and turn | Sample possible opponent hands and future boards. Estimate how often a draw survives the cut, then compare the price of continuing with the estimated return. |
| Guillotine | Compare keeping against giving up the weaker card for a saved board. Account for an opponent offer, cancelled offers and the cost of exposing a card. |
| River | When the opponent alone sacrifices, use the exposed card to narrow possible holdings. With full enumeration, combine a fitted estimate of the retained card with the original range model. |
| Between hands | Update betting tendencies and sacrifice rates. Learn hand-strength labels from revealed cards only. |

The most useful functions to read in [A13](bots/final_a13.py) are `preflop`, `runout_equity`, `River.decide`, `River.outcome`, `betting` and `Profile.update`.

## Development history

| Branch | Starting points |
| --- | --- |
| Early bots | [V1](bots/guillotine_v1.py), [V2](bots/guillotine_v2.py), [V3 trial](bots/guillotine_v3_trial.py), [V4](bots/guillotine_v4.py) |
| Simulation and opponent models | [V5](bots/guillotine_v5.py), [V6 experiments](research/v6_research/bots), [V6 lookahead](research/arena/bots/guillotine_v6_lookahead.py) |
| Ladder experiments | [V7](bots/guillotine_v7.py), [V8](bots/guillotine_v8.py), [D1](bots/Guillotine_D1_V7_challenger.py) |
| Protected limps and river prediction | [V9](bots/guillotine_v9.py), [offline fitting](research/v9_lab/fit.py) |
| Simplified river CFR+ | [V10 strict](bots/guillotine_v10_strict.py), [trainer](research/v10_lab/train.py) |
| Arena variants | [A8](bots/Guillotine_A8_V9_improved.py), [A12](bots/Guillotine_A12_No_Preflop_Folds.py), [B12 sacrifice guard](bots/Guillotine_B12_A12_Sacrifice_Guard.py), [A13](bots/final_a13.py) |

The branches explored different approaches. V10 trained a small river model with 48 strength groups and six bet sizes. A13 followed the V9/A8 branch and does not load V10’s CFR table. V6 is a family of experiments. The competition platform’s upload numbers also differ from these development names.

## Results and limitations

The [last local comparison](results/final_confirmation.csv) used three opponents, two deals per opponent and both seats. Each match lasted 1,000 hands. The score for one match was `1 / (1 + exp(-net_chips / 7000))`. The table averages those scores.

| Candidate | Wins | Net chips | Mean score |
| --- | ---: | ---: | ---: |
| A13 cap500 | 12/12 | +223,701 | 0.9002 |
| E13 cap500 | 12/12 | +213,209 | 0.8847 |
| B13 sacrifice guard | 11/12 | +201,132 | 0.8408 |

**The ladder told a different story.** In the available event snapshot, A13 won 16 of 36 matches and lost 8,429 chips overall. A12 won 33 of 62 and gained 312,604 chips. They faced different opponents and deals. The local comparison covered only six paired opponent/deal combinations per candidate. Neither sample establishes a universal winner or a final leaderboard rank.

## Explore the archive

From the repository root, these commands use only the Python standard library.

```bash
python tools/results.py
python tools/sources.py
python tools/sources.py --restore Guillotine_arena_final.zip
```

- [bots](bots/) contains the standalone releases. The final A13 file matches the original cap500 upload byte for byte.
- [research](research/) holds the arena opponents, trainers, experiments, tests and analysis scripts. A short hash suffix distinguishes revisions with the same filename.
- [SOURCES.csv](SOURCES.csv) maps original archive members and standalone names to their published paths and SHA-256 digests. Exact duplicate source files share one path. The bundled engine has its own directory and licence.
- The restore command recreates the selected archive’s **source layout** under `scratch/`. It refuses to overwrite an existing directory. Use the exact name from the first CSV column. Run historical scripts in a disposable copy because some generate or overwrite files.
- Historical analysis may require extra packages such as SciPy, private logs, derived training arrays or original working directories. Those inputs are outside this source archive. In analysis scripts, replace `your player name` with the lowercase name used in your own logs.

## Credits and licensing

The [ISTC kit](engine-guillotine/) includes the original [MIT licence](engine-guillotine/LICENSE), documentation and synthetic test fixtures. The bundled copy excludes the original Git history, workflows, local environment, caches and gameplay logs.

The V10 work drew on ideas from [jeffelin/CFR_pokerbot](https://github.com/jeffelin/CFR_pokerbot) and [Fro116/Pokerbots](https://github.com/Fro116/Pokerbots). The project used ChatGPT and Codex for implementation, testing and analysis. The kit’s licence applies to the kit. No separate licence has been selected for the project code.
