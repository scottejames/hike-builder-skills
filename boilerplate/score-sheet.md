<!--
Values: hike_name, date, offsets, label (e.g. CP2), name, from (the checkpoint before), allowed (time allowed for the leg, h:mm),
walk, climb (its walking and climb minutes), zero_after (the time taken that scores 0, h:mm), challenge (this checkpoint runs a challenge),
rest_visit (a second visit: no challenge), finish (this is the finish), teams (the table: ready reckoner beside a row per team)
-->
# Checkpoint score sheet: {{label}}

**{{name}}** · {{hike_name}}{{#if date}} · {{date}}{{/if}}

**Leg {{from}} → {{label}}: time allowed {{allowed}}** ({{walk}} min walking + {{climb}} min for the climb). Time taken = arrival here − departure from {{from}} (on the team card). Find it in the first column and read off the hike points; {{zero_after}} or more scores 0.{{#if challenge}} Challenge points: out of 20.{{/if}}{{#if rest_visit}} **No challenge on this visit.**{{/if}}{{#if finish}} **Finish: no challenge.** Collect every team card.{{/if}}

{{teams}}

Write the points on the team card too, and sign it.
