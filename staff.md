---
layout: default
title: Staff
nav_order: 4
permalink: /staff/
---

# Staff

{% assign instructors = site.staffers | where: 'role', 'Instructor' %}
{% for staffer in instructors %}
{{ staffer }}
{% endfor %}
