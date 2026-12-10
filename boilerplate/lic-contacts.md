<!--
Values: hike_name, date, offsets, emergency (the emergency phone number), lic, contacts (a table of every role, made by the build)
-->
# Contacts: {{hike_name}}

{{#if date}}**Date:** {{date}} · {{/if}}**Leader in charge:** {{lic}}

## Emergency phone: {{emergency}}

This number is on every team card. Whoever carries the phone keeps it charged, switched on and loud from the first checkpoint opening until every team is home.

## Everyone on the day

{{contacts}}

{{#if offsets}}Times count from the first team's start: **+1:10** is 1 hour 10 min after it.{{/if}} Names and mobiles come from the staffing sheet; fill in any gaps by hand.
