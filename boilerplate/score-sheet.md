<!--
Values: hike_name, date, offsets, label (e.g. CP2), name, from (the checkpoint before), allowed (time allowed for the leg, min),
walk, climb (its walking and climb minutes), challenge (this checkpoint runs a challenge), rest_visit (a second visit: no challenge),
finish (this is the finish), reckoner (ready reckoner table), teams (the team table)
-->
# Score sheet {{label}}: {{name}}

{{hike_name}}{{#if date}} · {{date}}{{/if}}

**Leg scored here:** {{from}} → {{label}}. **Time allowed: {{allowed}} min** ({{walk}} walking + {{climb}} for the climb).

**Time taken** = time in here − time out at {{from}} (on the team card). Count whole minutes.

- **Hike points:** 20 if the time taken is no more than the time allowed. Take off 1 point for every minute over, down to 0.
{{#if challenge}}- **Challenge points:** score the challenge out of 20, with part of the score for teamwork.{{/if}}
{{#if rest_visit}}- **No challenge here:** teams did it on their first visit. This visit scores hike points only.{{/if}}
{{#if finish}}- **No challenge at the finish:** hike points only. Collect every team card.{{/if}}
- Write the points on this sheet **and** on the team card, then initial the card.

## Ready reckoner for this leg

{{reckoner}}

## Teams

{{teams}}
