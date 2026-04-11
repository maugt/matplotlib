# Matplotlib Development Guide

## Build and Install

Install in editable (development) mode:

```bash
python -m pip install -ve .
```

This builds C extensions and creates links so Python imports your local source.
If you change C extension code or switch branches, re-run the install command.
Changes to `.py` files take effect immediately without reinstall.

### Dependencies

Core build requires a C compiler, NumPy, and FreeType. Install test dependencies:

```bash
python -m pip install -r requirements/dev/dev-requirements.txt
```

## Running Tests

Matplotlib uses pytest. Tests live in `lib/matplotlib/tests/`.

```bash
# Run all tests
python -m pytest

# Run a specific test file
python -m pytest lib/matplotlib/tests/test_axes.py

# Run a specific test
python -m pytest lib/matplotlib/tests/test_axes.py::test_function_name

# Run in parallel (requires pytest-xdist)
python -m pytest -n auto

# Verbose with stdout capture disabled
python -m pytest -v -s
```

Image comparison tests generate and compare plot images. On first run or after
changes, use `--mpl-generate-path` to regenerate baselines if needed.

Set random seeds in tests -- randomness breaks deterministic comparison.

## Architecture: Axes / Axis / Figure Hierarchy

### Class Hierarchy

```
Artist
  +-- FigureBase
  |     +-- SubFigure
  |     +-- Figure
  +-- _AxesBase          (lib/matplotlib/axes/_base.py)
  |     +-- Axes         (lib/matplotlib/axes/_axes.py -- plotting methods)
  +-- Axis               (lib/matplotlib/axis.py)
  |     +-- XAxis
  |     +-- YAxis
  +-- Spine              (lib/matplotlib/spines.py)
  +-- Tick
        +-- XTick
        +-- YTick
```

### Subplot Classes

`SubplotBase` (lib/matplotlib/axes/_subplots.py) is mixed into Axes via
`subplot_class_factory`, which dynamically creates `type("AxesSubplot", (SubplotBase, Axes), {})`.
SubplotBase adds GridSpec/SubplotSpec awareness to any Axes class.

### Key Ownership Rules

- **Figure** owns the axes collection (`_axstack`, `_localaxes`) and the draw loop
- **_AxesBase** owns the transform chain (`transData`, `transAxes`, `transScale`, `transLimits`), children artists, and delegates to Axis objects
- **Axis** (XAxis/YAxis) owns scale, locators, formatters (via Ticker), ticks, labels, and the offsetText
- **Spine** holds a reference to its registered Axis and calls `axis.clear()` when the spine is cleared
- **Tick** owns the individual tick mark lines, gridlines, and tick labels

### Shared Axes

`_shared_axes` is a **class-level** dict of `Grouper` objects (disjoint-set / union-find). All `_AxesBase` instances share the same groupers. When `sharex(other)` is called:

1. Both axes are joined in `_shared_axes["x"]`
2. The Ticker instances (locator + formatter) are shared **by reference**
3. The scale object is copied by reference
4. View limits are synchronized

`set_xlim` propagates to siblings via `emit=True` / `emit=False` to avoid recursion.

### Initialization Order

`_AxesBase.__init__` runs in this order:

1. `super().__init__()` (Artist)
2. Position/bbox setup, store `_sharex`/`_sharey` references
3. `set_figure(fig)` -- creates bbox, viewLim, builds entire transform chain
4. `_init_axis()` -- creates XAxis/YAxis, registers them with spines
5. `self.cla()` -- the big state reset (see below)
6. Post-cla setup: `tick_params` for minor+major ticks, `fmt_xdata`/`fmt_ydata`, navigation, scale, unit callbacks

### The cla() / clear() Method

`cla()` is the state-reset method called both during init and by users. It:

1. Stashes axis/patch visibility
2. Calls `xaxis.clear()` and `yaxis.clear()` (resets scale to linear, clears ticks)
3. Clears all spines (which ALSO call `axis.clear()` again -- axes get cleared 3x total)
4. Re-shares axes if `_sharex`/`_sharey` is set (re-establishes Ticker sharing)
5. Sets up minor locators, autoscale, margins, grid, titles, patch
6. Restores visibility for shared axes
7. Cleans dead weak references from shared axes groupers

**Critical asymmetry:** `cla()` does NOT re-apply `tick_params` configuration. The minor/major tick visibility settings from rcParams (like `xtick.minor.top`) are only applied once in `__init__`, after `cla()`. Calling `ax.clear()` loses this configuration.

### Axis.clear() vs Axis.__init__

`Axis.clear()` resets: label text, scale (to linear), callbacks, tick keywords, ticks, units.

`Axis.clear()` does NOT reset: `label_position`, label transform, offsetText transform, `labelpad`, `pickradius`, `_autolabelpos`. These are set only in `XAxis.__init__`/`YAxis.__init__`.

## Common Gotchas

1. **`_shared_axes` is class-level:** It is defined on the class body, not in `__init__`. All axes instances in the process share the same groupers. Serialization (`__getstate__`) snapshots per-instance.

2. **`clear()` is not a full reset:** It does not restore tick_params, unit callbacks, or format functions that `__init__` sets after calling `cla()`. This is by design but surprising.

3. **Spine.clear() triggers Axis.clear():** During `cla()`, axes are cleared explicitly, then spines are cleared which clears axes again. Each axis is cleared 3 times per `cla()` call.

4. **Shared axes share Ticker by reference:** Changing a formatter on one axes in a share group changes it for all. There is no "shared limits, independent formatters" mode.

5. **`viewLim` property has side effects:** Accessing `self.viewLim` may trigger `autoscale_view()`. Internal code must use `self._viewLim` when it needs the raw bbox without side effects.

6. **SubplotBase bypasses MRO:** It calls `self._axes_class.__init__` explicitly rather than using `super()`, which can break cooperative multiple inheritance for custom axes classes.

7. **`twinx()`/`twiny()` set adjustable='datalim':** This is required for twins to share the same box. It is set on both the original and the twin. Changing it back will break aspect ratio handling.

8. **Figure.clf() both clears and removes:** It calls `ax.cla()` then `delaxes(ax)` for each axes. Both steps are necessary.
