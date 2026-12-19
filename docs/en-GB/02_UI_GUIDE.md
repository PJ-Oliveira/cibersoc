# 2. Interface Guide

## 2.1 Current state

The desktop window (`cibersoc-ui`) shows the federation after the demonstration has run. The button **Run demonstration** runs it again and refreshes every tab. The language selector switches the whole window between en-GB, pt and es.

## 2.2 Shared visual system

The modules that do not depend on the domain are kept:

- `ui/theme.py`: the dark palette, the stylesheet and the font-size steps.
- `ui/widgets.py`: buttons and group boxes that elide long text, and the adaptive window size.
- `ui/icon.py`: the emblem and the full-HD wallpaper, exported in each language.
- `ui/markdown_renderer.py`: Markdown rendering for the manuals.

## 2.3 Tabs

1. **Federation**: units, their kind, their number of members and the federations each one adheres to.
2. **Agreements**: the resolution of each unit on the regional agreement, and how many members are exempt after objection.
3. **Mandates**: delegates drawn by lot, the assembly that sent each one, their status and their cycles.
4. **Association and consequences**: the last surplus distribution of the productive association, and the advisory technical report on a plan.
5. **Justice and defence**: arbitral awards, and the communal defence and mutual-aid commitments.
6. **Charter and log**: the refused principles and the chronological record.

## 2.4 Language

The interface follows one of three languages: en-GB, pt or es. Every user-visible text is a key in the three catalogues.
