# MADDEN-NFL-27

Madden NFL 27 — 32-Team Spider Web Engine.

## Current input

The repository now includes a real, structured **2,365-row third-party Launch Ratings snapshot** under `data/third_party/`. It is explicitly marked **[INCOMPLETE]**: EA's base-iteration page separately reports 3,111 results, the mirror has no free-agent rows, and long-snap rating is absent.

The HTML UI auto-loads the partial CSV as a fallback and permits player-vs-player profiles. Team-vs-team and Team Overall are blocked while the partial dataset is active. No third-party data is labeled as official EA data.

## Launch the bundled input

```bash
python -m pip install -r requirements.txt
python madden27_partial_launcher.py
```

See [DATA_INPUT_STATUS.md](DATA_INPUT_STATUS.md) for the row-count and coverage audit.

## Full-data condition

The complete EA `iteration=1-base` payload, current NFL roster layer, and current-week injury report still require separate retrieval and validation. Do not mark the engine complete until those inputs pass their audits.
