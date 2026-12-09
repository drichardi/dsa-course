---
title: Image credits
nav_order: 5
permalink: /credits/
---

{%- comment -%}
  Generated from the credits register, _data/credits.yml. Do not edit the
  tables by hand: add or correct the image's entry in the register, and this
  page follows on the next build. "Used on" lists every page whose source
  names the image's file.
{%- endcomment -%}
{%- assign all_pages = site.pages | concat: site.documents -%}
{%- assign credits = site.data.credits | sort -%}
{%- assign other_count = 0 -%}
{%- assign own_count = 0 -%}
{%- for item in credits -%}
  {%- if item[1].author == "course" -%}
    {%- assign own_count = own_count | plus: 1 -%}
  {%- else -%}
    {%- assign other_count = other_count | plus: 1 -%}
  {%- endif -%}
{%- endfor -%}

# Image credits

This page lists every image on the site, with its author, its source and its
license. It is generated from the course's credits register each time the
site is built, so it always matches the images in use. The credit line under
each figure gives the same information in short form.

Diagrams and screenshots made for the course are the work of the course
authors and are licensed, like the text of the site, under
[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
Screenshots of the Godot editor show software released by the Godot Engine
contributors under the [MIT license](https://godotengine.org/license/).

Images from other sources are not covered by the site's license. Each is
used under its own license, given below, and any change we made to it, such
as cropping, is noted. If you hold the rights to an image here and believe it
is credited wrongly, please tell {{ site.teacher }}, and it will be corrected
or removed.

## Images from other sources

{% if other_count == 0 -%}
There are no images from other sources on the site yet.
{%- else -%}
<table class="credits-table">
  <thead>
    <tr><th>Image</th><th>Author</th><th>Source</th><th>License</th><th>Used on</th></tr>
  </thead>
  <tbody>
  {%- for item in credits -%}
    {%- assign key = item[0] -%}
    {%- assign c = item[1] -%}
    {%- if c.author != "course" %}
    <tr id="{{ key | slugify }}">
      <td>{{ c.title }}{% if c.kind %} ({{ c.kind | downcase }}){% endif %}{% if c.changes %}<br><span class="credits-note">Changes: {{ c.changes }}</span>{% endif %}</td>
      <td>{{ c.author }}</td>
      <td>{% if c.source_url %}<a href="{{ c.source_url }}">{{ c.source }}</a>{% else %}{{ c.source }}{% endif %}</td>
      <td>{% if c.license_url %}<a href="{{ c.license_url }}">{{ c.license }}</a>{% else %}{{ c.license }}{% endif %}</td>
      <td>{% include credit_uses.html file=key pages=all_pages %}</td>
    </tr>
    {%- endif -%}
  {%- endfor %}
  </tbody>
</table>
{%- endif %}

## Images by the course authors

{% if own_count == 0 -%}
There are no diagrams or screenshots on the site yet.
{%- else -%}
All of these are licensed under
[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).

<table class="credits-table">
  <thead>
    <tr><th>Image</th><th>Kind</th><th>File</th><th>Used on</th></tr>
  </thead>
  <tbody>
  {%- for item in credits -%}
    {%- assign key = item[0] -%}
    {%- assign c = item[1] -%}
    {%- if c.author == "course" %}
    <tr id="{{ key | slugify }}">
      <td>{{ c.title }}{% if c.changes %}<br><span class="credits-note">Changes: {{ c.changes }}</span>{% endif %}</td>
      <td>{{ c.kind | default: "Diagram" }}</td>
      <td><code>{{ key }}</code></td>
      <td>{% include credit_uses.html file=key pages=all_pages %}</td>
    </tr>
    {%- endif -%}
  {%- endfor %}
  </tbody>
</table>
{%- endif %}
