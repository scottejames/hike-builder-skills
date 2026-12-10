<!--
Values: hike_name, date, legs (number of legs), challenges (number of challenge checkpoints), challenge_list (their IDs),
available (total points available), hike_available, challenge_available, teams (the team table)
-->
# Master points: {{hike_name}}

{{#if date}}{{date}} · {{/if}}Copy each team's totals from its team card at the finish.

| | |
|-----|---------|
| **Hike points** | 20 for each of the {{legs}} legs = **{{hike_available}}** |
| **Challenge points** | 20 for each of the {{challenges}} challenges ({{challenge_list}}) = **{{challenge_available}}** |
| **Available** | **{{available}}** |

- **Hike points** on each leg: 20 if the team took no longer than the time allowed, less 1 a minute over, never below 0. The time allowed is the planned walking time plus 1 minute for every 10 m of climb. Time spent at checkpoints doesn't count.
- **Challenge points:** out of 20 at each challenge checkpoint. A place visited twice runs its challenge on the first visit only.
- **Position:** highest total first. Teams with the same total share the position.

{{teams}}
