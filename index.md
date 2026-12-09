---
layout: default
title: Home
nav_order: 1
permalink: /
description: >-
  Course website for Data Structures and Algorithms at Punahou School.
---

# {{ site.title }}
{: .no_toc }

{{ site.school }}, taught by {{ site.teacher }}
{: .fs-5 .text-grey-dk-100 }

This course studies the structures that programs use to hold data and the
algorithms that work on them: arrays and grids, linked lists, stacks and
queues, recursion, searching and sorting, hash maps, trees, heaps and graphs.
Each structure is traced by hand and in a visualizer, implemented in GDScript,
and then put to work in a tabletop dungeon crawler that every student builds
in the Godot engine over the semester, starting from an empty project. Some
classes run the game on a Meta Quest headset.

## Units

Each unit adds a feature to the course game. Table 1 lists the units, the
classes in which they are taught, and what each one adds.

Table 1. The units of the course.
{: .table-caption }

| Unit | Classes | Structures | In the game |
|---|---|---|---|
{% for unit in site.data.units -%}
| [{{ unit.nav_title }}]({{ unit.url | relative_url }}) | {{ unit.classes }} | {{ unit.structures }} | {{ unit.feature }} |
{% endfor %}

## Announcements

{% assign recent = site.announcements | reverse %}
{% if recent.size > 0 %}
{% for announcement in recent limit: 3 %}
{{ announcement }}
{% endfor %}
[All announcements]({{ '/announcements/' | relative_url }})
{% else %}
There are no announcements yet.
{% endif %}

## Using this site

The pages for each unit are published before the unit's first class. A
student who misses a class can learn its content from the unit's chapter,
which works through examples step by step and ends with questions to check
understanding, with answers. The [schedule]({{ '/schedule/' | relative_url }})
lists every class by its label, such as class 4.2, with the pages to read
for it.
