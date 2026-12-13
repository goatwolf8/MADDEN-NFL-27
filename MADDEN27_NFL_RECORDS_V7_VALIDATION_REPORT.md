# Madden NFL 27 — v7 Real NFL Records Validation

**Snapshot:** 2026 regular season through Week 13, entering Week 14  
**Verification date:** 2026-12-11

## Verified

- [VERIFIED] 32 unique NFL teams present; AFC/NFC split 16/16.
- [VERIFIED] All 32 last completed games reconciled from official NFL.com schedules.
- [VERIFIED] 28 latest games are Week 13; 4 latest games are Week 12 because Baltimore, Indianapolis, Las Vegas and the New York Jets had Week 13 byes.
- [VERIFIED] Each last-game row includes week, date, opponent, both scores, result, venue, final status and source URL.
- [VERIFIED] JSON checks confirm score/result consistency and exactly 28 Week 13 + 4 Week 12 rows.
- [VERIFIED] Browser JavaScript syntax check passes; last-game fields are rendered in the real-NFL records table.
- [VERIFIED] Python syntax checks pass for the engine, live pull, roster/injury sync and launcher modules.
- [VERIFIED] Real NFL records remain a separate overlay and do not enter Madden ratings, Team OVR, radar axes or matchup calculations.

## Snapshot correction discovered

The live NFL standings endpoint retrieved Dec. 11 included the Dec. 10 Week 14 Vikings-Patriots game (MIN 10, NE 9). The intended Week 13 cutoff therefore required rollback:

- New England restored to 7-5, PF 282, PA 276, streak 2W.
- Minnesota restored to 9-3, PF 244, PA 192, streak 2W.
- New England/Cleveland conference ranks adjusted to 7/8 after restoring the pregame 7-5 record and conference ordering.

## Still incomplete

- [INCOMPLETE] Full historical audit of all 32 Week 13 conference/division ranks and standings source snapshots.
- [INCOMPLETE] Automatic live refresh/snapshot selection is not yet wired into the launcher.
- [INCOMPLETE] Last-game reconciliation is complete, but the wider Madden player database, roster/depth-chart coverage and original weekly matchup scoring remain separate unfinished work.

## Sources

- NFL.com Week 13 schedule/results: https://www.nfl.com/schedules/2026/by-week/week-13
- NFL.com Week 12 schedule/results: https://www.nfl.com/schedules/2026/by-week/week-12
- NFL.com Week 13 results recap: https://www.nfl.com/news/2026-nfl-season-week-13-what-we-learned-from-sunday-s-games
- NFL.com Week 14 capsules: https://media.nfl.com/content/dam/communications/football-communications/2026/capsules/Week%2014%20Capsules.pdf
- NFL.com Week 14 Vikings-Patriots result: https://www.nfl.com/news/vikings-patriots-on-thursday-night-football-what-we-learned-from-minnesota-s-10-9-win

## Separation rule

Real NFL records and game results are context-only. They must never modify Madden player ratings, unit OVRs, Team OVR, player Spider Web axes, or weekly matchup scores.

----------------------------------------------------------------------------------------------------
