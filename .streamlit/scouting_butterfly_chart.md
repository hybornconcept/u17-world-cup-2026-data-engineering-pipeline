# Player scouting butterfly comparison

The Player Scouting page uses a mirrored horizontal bar chart for two players
in the same position group. The selected player is shown on the left and the
comparison player on the right.

Bars show percentiles against same-position players who meet the minutes
filter. Labels and hover details show the players' actual tournament values.
Starts and starter-minute share describe role and usage, not player quality.
Lower fouls committed (or goals conceded for goalkeepers) scores higher.

Outfield comparisons use:

- Starts per appearance
- Minutes played in starts as a share of total minutes
- Non-penalty goals per 90
- Assists per 90
- Fouls drawn per 90
- Fouls committed per 90

Goalkeeper comparisons use starts, starter-minute share, save percentage,
saves per 90, goals conceded per 90, and clean-sheet percentage.

All values are calculated from the existing player and player-match tables;
the chart does not require external metrics or data.
