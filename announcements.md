---
layout: default
title: Announcements
nav_exclude: true
permalink: /announcements/
---

# Announcements

{% assign announcements = site.announcements | reverse %}
{% if announcements.size > 0 %}
{% for announcement in announcements %}
{{ announcement }}
{% endfor %}
{% else %}
There are no announcements yet.
{% endif %}
