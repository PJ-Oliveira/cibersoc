# 2. Interface Guide

## 2.1 Current state

The desktop window (`cibersoc-ui`) is being rebuilt on the application layer. The previous window was tied to the earlier model and has been removed. Until the new window exists, the command line is the working interface.

## 2.2 Shared visual system

The modules that do not depend on the domain are kept:

- `ui/theme.py`: the dark palette, the stylesheet and the font-size steps.
- `ui/widgets.py`: buttons and group boxes that elide long text, and the adaptive window size.
- `ui/icon.py`: the emblem and the full-HD wallpaper, exported in each language.
- `ui/markdown_renderer.py`: Markdown rendering for the manuals.

## 2.3 Planned tabs

The new window will show the domain in six views:

1. **Federation**: units, their kind and their adherence to federations.
2. **Agreements**: the resolution of each unit on a proposal, and the members exempt after objection.
3. **Mandates**: delegates drawn by lot, their status and their recall.
4. **Productive association**: members, the last surplus distribution and the protection of delegates.
5. **Justice and defence**: arbitral awards and communal defence commitments.
6. **Charter and log**: the refused principles and the chronological record.

## 2.4 Language

The interface follows one of three languages: en-GB, pt or es. Every user-visible text is a key in the three catalogues.
