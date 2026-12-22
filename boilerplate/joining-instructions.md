<!--
Values: hike_name, date, section, start_name, start_grid, start_w3w, same_place (the hike starts and finishes in one place),
finish_name, finish_grid, finish_w3w, first_start, interval, earliest_finish, expected_finish (last team at the planned pace; empty without a team count), latest_finish (worst case), times_set (a start time is set),
distance_km, distance_miles, climb_m, maps, to_finish (minutes from the last checkpoint to the finish), challenges (checkpoints run challenges),
challenge_theme, difficulty, kit_pdf (the kit list file name), lic, emergency
-->
# Joining instructions: {{hike_name}}

{{section}}{{#if date}} · **{{date}}**{{/if}}

Teams of young people walk the route on their own, finding their way from checkpoint to checkpoint with a map and compass. Leaders staff every checkpoint and track every team.

## Where and when

| | |
|------|-------------|
| **Start** | {{start_name}}, grid reference {{start_grid}}, what3words {{start_w3w}} |
| **Finish** | {{finish_name}}, grid reference {{finish_grid}}, what3words {{finish_w3w}} |
| **Team starts** | {{first_start}}, one team every {{interval}} minutes. Your leader will tell you your team's start time. |
| **Finish times** | First team about {{earliest_finish}}; {{#if expected_finish}}last team expected about {{expected_finish}}, and by {{latest_finish}} at the latest if teams are slow.{{/if}}{{#unless expected_finish}}last team by about {{latest_finish}}.{{/unless}} |
| **Distance** | {{distance_km}} km ({{distance_miles}} miles), with about {{climb_m}} m of climb |
| **Map** | {{maps}} |

{{#if same_place}}The hike starts and finishes in the same place.{{/if}}
{{#unless times_set}}Times are still to be confirmed: you will get them before the day.{{/unless}}

**Collecting your young person:** each team phones when it leaves the last checkpoint, about {{to_finish}} minutes before it reaches the finish. Please be at the finish by then. Young people leave only with an adult who is expected to collect them.

{{#if difficulty}}**Map reading:** {{difficulty}}.{{/if}}

{{#if challenges}}**Challenges:** each checkpoint runs a short team challenge, scored out of 20.{{/if}}{{#if challenge_theme}} Theme: {{challenge_theme}}.{{/if}}

## Kit

Everyone needs the kit on the kit list, {{kit_pdf}}, sent with these instructions. A leader checks each team's kit before it starts.

## Safety

- Leader in charge: {{lic}}. **On the day, the emergency phone is {{emergency}}.**
- A risk assessment has been written for the hike and can be seen on request.
- Tell your leader before the day about any medical needs, allergies or medication.
- Photographs may be taken during the hike for Scout use. Tell your leader if your young person must not be photographed.
