# Madden NFL 27 — 2026 Week 13 Standings Snapshot Audit

**Audit date:** 2026-12-11  
**Historical standings cutoff:** After Week 13; before the Dec. 10 Week 14 Vikings–Patriots final  
**Latest completed-game field:** Separately current through Dec. 10 for Minnesota and New England

## Result

**[VERIFIED] 32/32 team standings rows audited.** All 8 division orders (4 teams each), all 32 conference ranks, W-L-T percentages, points-for/against differentials, and the Week 13 cutoff were checked.

## What was corrected and why

The current NFL.com standings pages retrieved Dec. 11 already include the Week 14 Thursday game. The official Week 14 game result was Minnesota 10, New England 9. The official Week 14 pregame capsules list Minnesota at 9-3 and New England at 7-5. Therefore, only the Week 13 historical standings fields for those two teams were restored to pregame values; their latest-completed-game entries still show the Week 14 final.

| Team | Week 13 record | Week 13 PF-PA | Week 13 conference rank | Latest completed game |
|---|---:|---:|---:|---|
| Minnesota Vikings | 9-3 | 244-192 | 5 | Week 14: W 10-9 vs NE |
| New England Patriots | 7-5 | 282-276 | 7 | Week 14: L 9-10 vs MIN |
| Cleveland Browns | 7-5 | 228-246 | 8 | Week 13: W 27-10 vs CIN |

NE and MIN point totals and streaks are rolled back by removing only the Dec. 10 game from the current live standings row. Division positions remain unchanged. The AFC conference ordering changes for NE/CLE: NE rank 7 and CLE rank 8. Minnesota remains NFC rank 5 and Detroit rank 6.

## Division rank audit

| Division | Rank 1 | Rank 2 | Rank 3 | Rank 4 |
|---|---|---|---|---|
| AFC East | Buffalo Bills | New England Patriots | New York Jets | Miami Dolphins |
| AFC North | Pittsburgh Steelers | Cincinnati Bengals | Cleveland Browns | Baltimore Ravens |
| AFC South | Jacksonville Jaguars | Houston Texans | Indianapolis Colts | Tennessee Titans |
| AFC West | Denver Broncos | Kansas City Chiefs | Las Vegas Raiders | Los Angeles Chargers |
| NFC East | New York Giants | Washington Commanders | Dallas Cowboys | Philadelphia Eagles |
| NFC North | Chicago Bears | Minnesota Vikings | Detroit Lions | Green Bay Packers |
| NFC South | Carolina Panthers | Tampa Bay Buccaneers | Atlanta Falcons | New Orleans Saints |
| NFC West | San Francisco 49ers | Seattle Seahawks | Los Angeles Rams | Arizona Cardinals |

## Conference rank audit

| Rank | AFC | W-L-T | NFC | W-L-T |
|---:|---|---:|---|---:|
| 1 | Buffalo Bills | 10-2-0 | San Francisco 49ers | 11-1-0 |
| 2 | Denver Broncos | 9-3-0 | Chicago Bears | 10-2-0 |
| 3 | Jacksonville Jaguars | 8-4-0 | New York Giants | 7-4-1 |
| 4 | Pittsburgh Steelers | 8-4-0 | Carolina Panthers | 6-6-0 |
| 5 | Kansas City Chiefs | 9-3-0 | Minnesota Vikings | 9-3-0 |
| 6 | Cincinnati Bengals | 8-4-0 | Detroit Lions | 9-3-0 |
| 7 | New England Patriots | 7-5-0 | Green Bay Packers | 7-5-0 |
| 8 | Cleveland Browns | 7-5-0 | Seattle Seahawks | 7-5-0 |
| 9 | Houston Texans | 5-7-0 | Los Angeles Rams | 7-5-0 |
| 10 | Las Vegas Raiders | 5-7-0 | Washington Commanders | 5-6-1 |
| 11 | New York Jets | 4-8-0 | Dallas Cowboys | 5-8-0 |
| 12 | Baltimore Ravens | 4-8-0 | Tampa Bay Buccaneers | 4-8-0 |
| 13 | Indianapolis Colts | 3-9-0 | Philadelphia Eagles | 4-8-0 |
| 14 | Tennessee Titans | 2-10-0 | Arizona Cardinals | 4-9-0 |
| 15 | Los Angeles Chargers | 1-11-0 | Atlanta Falcons | 3-9-0 |
| 16 | Miami Dolphins | 1-11-0 | New Orleans Saints | 3-9-0 |

## Integrity checks

- [VERIFIED] 32 unique teams; AFC/NFC each contain 16.
- [VERIFIED] Eight divisions; four unique teams and rank positions 1-4 in every division.
- [VERIFIED] AFC and NFC conference rank sequences are each complete and unique from 1 through 16.
- [VERIFIED] Win percentage recalculated as `(W + 0.5 × T) / (W + L + T)` for all 32 teams; all match to three decimals.
- [VERIFIED] Point differential recalculated as `PF - PA` for all 32 teams; all match.
- [VERIFIED] League-wide wins equal losses; two tie appearances represent one tied game.
- [VERIFIED] Latest-game data is separate: Minnesota and New England show the Dec. 10 Week 14 final, while standings fields remain through Week 13.
- [VERIFIED] No real NFL result or standings field feeds Madden ratings, unit OVR, Team OVR, individual Spider Web axes, or matchup scores.

## Scope limitation

This audit verifies the Week 13 team standings snapshot and its ranks. It does not claim that the live current Week 14 standings for every team have been refreshed after all Week 14 games; those games had not all been played at the audit cutoff.

## Sources

1. NFL.com 2026 division standings: https://www.nfl.com/standings/division/2026/reg
2. NFL.com 2026 conference standings: https://www.nfl.com/standings/conference/2026/reg
3. NFL.com official Week 14 game recap (Minnesota 10, New England 9): https://www.nfl.com/news/vikings-patriots-on-thursday-night-football-what-we-learned-from-minnesota-s-10-9-win
4. NFL official Week 14 capsules (pregame MIN 9-3, NE 7-5): https://media.nfl.com/content/dam/communications/football-communications/2026/capsules/Week%2014%20Capsules.pdf

----------------------------------------------------------------------------------------------------
