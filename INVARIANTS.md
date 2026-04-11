# Matplotlib Structural Invariants

Cross-component contracts in the axes/axis/figure/subplot subsystem that must hold for correct behavior but are not enforced by the type system.

---

## INV-1: SharedAxesGrouper(axis, class_level)

**What it says:** The `_shared_axes` dict and `_twinned_axes` grouper are **class-level** (not instance-level) `cbook.Grouper` objects on `_AxesBase`, shared across all Axes instances in the process.

**Where it's enforced:** `lib/matplotlib/axes/_base.py:546-547` (class body definition), serialized/deserialized per-instance in `__getstate__`/`__setstate__` (lines 684-704).

**What breaks if violated:** If these were instance attributes, sharing relationships between axes would silently fail -- `set_xlim` propagation to siblings (line 3732), `_unstale_viewLim` checks (line 770), and `autoscale_view` coordination would all stop working because each axes would only see its own empty grouper.

---

## INV-2: InitCallsClaCascade(Axes.__init__, cla)

**What it says:** `_AxesBase.__init__` always calls `self.cla()` after `_init_axis()` and `set_figure()`, and `cla()` is the canonical state-reset method. `clear()` is just an alias for `cla()`.

**Where it's enforced:** `lib/matplotlib/axes/_base.py:632` (init calls cla), `lib/matplotlib/axes/_base.py:1473-1475` (clear delegates to cla).

**What breaks if violated:** Any state that `__init__` sets before `cla()` and that `cla()` also sets will be overwritten. Conversely, state set only in `__init__` (after `cla()`) will NOT be reset when the user calls `ax.clear()`. This is the source of asymmetry between initial construction and clearing.

---

## INV-3: PostClaOnlyState(tick_params, fmt_data, navigate)

**What it says:** `__init__` configures tick visibility/position (`tick_params` for both major and minor ticks), `fmt_xdata`/`fmt_ydata`, navigation, scale, and unit change callbacks **after** calling `cla()`. These configurations are NOT re-applied by `cla()`.

**Where it's enforced:** `lib/matplotlib/axes/_base.py:634-682` (all post-cla setup in `__init__`).

**What breaks if violated:** Calling `ax.clear()` or `ax.cla()` resets axes state but does NOT re-apply the minor/major tick_params configuration from rcParams (lines 654-682), does not re-register unit change callbacks (lines 648-651), and does not reset `fmt_xdata`/`fmt_ydata` (lines 635-636). After `clear()`, minor tick visibility configuration from rcParams like `xtick.minor.top` will be lost because `cla()` does not call `tick_params()`.

---

## INV-4: ClaVisibilityStash(xaxis, yaxis, patch)

**What it says:** `cla()` stashes the visibility of `xaxis`, `yaxis`, and `patch` before clearing, then restores visibility **only if the axes has a share partner** (`_sharex` or `_sharey` is not None).

**Where it's enforced:** `lib/matplotlib/axes/_base.py:1186-1193` (stash), `lib/matplotlib/axes/_base.py:1305-1310` (restore).

**What breaks if violated:** When `twinx()`/`twiny()` creates a twin axes, it sets the shared axis invisible (e.g., `ax2.xaxis.set_visible(False)` at line 4681). If `cla()` did not preserve visibility for shared axes, calling `clear()` on a twin axes would make the hidden axis reappear, breaking the twin layout. But this stash-restore only fires when `_sharex`/`_sharey` is set, so axes that share via `_shared_axes` grouper but don't have `_sharex`/`_sharey` set won't get the visibility restore.

---

## INV-5: SpineClearsAxis(Spine.clear, Axis.clear)

**What it says:** `Spine.clear()` calls `self.axis.clear()` on its registered axis, and `Spine.register_axis()` also calls `axis.clear()`. In `_AxesBase.cla()`, spines are cleared (line 1198-1199), which triggers axis clearing. But `cla()` also explicitly calls `self.xaxis.clear()` and `self.yaxis.clear()` (lines 1195-1196) before the spine loop.

**Where it's enforced:** `lib/matplotlib/spines.py:219-223` (Spine.clear calls axis.clear), `lib/matplotlib/axes/_base.py:1195-1199` (cla clears axes then spines).

**What breaks if violated:** During `cla()`, each axis gets cleared **multiple times**: once explicitly by `cla()` (line 1195-1196), and then again by each spine that has that axis registered (there are 2 spines per axis -- top/bottom for xaxis, left/right for yaxis). This means `Axis.clear()` runs 3 times per axis during a single `cla()` call. This is wasteful but not incorrect because `Axis.clear()` is idempotent. However, it means any setup done between the explicit `xaxis.clear()` call and the spine clear loop will be undone.

---

## INV-6: SharexCopiesTicker(sharex, Ticker_instance)

**What it says:** When `sharex(other)` or `sharey(other)` is called, the Ticker instances (`major` and `minor`) are **shared by reference** -- not copied. The sharing axes gets the exact same `Ticker` objects as the source axes.

**Where it's enforced:** `lib/matplotlib/axes/_base.py:1157-1158` (sharex), `lib/matplotlib/axes/_base.py:1176-1177` (sharey).

**What breaks if violated:** If Tickers were copied instead of shared, changing the locator or formatter on one axes would not affect its siblings, violating the user's expectation that shared axes have synchronized ticks. Conversely, because they ARE shared by reference, changing the formatter on any member of a share group affects all members -- there is no way to have shared limits but independent formatters.

---

## INV-7: SharexCopiesScale(sharex, _scale)

**What it says:** `sharex()` and `sharey()` copy the `_scale` attribute by reference from the source axis, but this is done AFTER calling `set_xlim`/`set_ylim` which does not update the scale.

**Where it's enforced:** `lib/matplotlib/axes/_base.py:1161` (sharex), `lib/matplotlib/axes/_base.py:1180` (sharey).

**What breaks if violated:** If scale were not copied, a shared axes group could have members with different scales (e.g., one linear, one log), causing the same data coordinates to render at different positions on different axes.

---

## INV-8: ClaReSharesAxes(cla, sharex/sharey)

**What it says:** `cla()` re-calls `self.sharex(self._sharex)` if `_sharex` is not None (and similarly for `_sharey`). This re-establishes the Ticker sharing and limit synchronization after the axis objects have been cleared.

**Where it's enforced:** `lib/matplotlib/axes/_base.py:1204-1218`.

**What breaks if violated:** `Axis.clear()` (called earlier in `cla()`) resets the scale to linear and reinstalls default locators/formatters via `_set_scale('linear')` (axis.py:804). Without re-sharing, the cleared axis would have fresh default Tickers instead of the shared ones, breaking tick synchronization across the share group.

---

## INV-9: AxisInitSetScaleAfterClear(Axis.__init__)

**What it says:** `Axis.__init__` calls `self.clear()` and then `self._set_scale('linear')`. Since `clear()` already calls `_set_scale('linear')` internally, the scale is set twice during construction.

**Where it's enforced:** `lib/matplotlib/axis.py:678-679`.

**What breaks if violated:** The double-set is redundant during init. But the ordering matters: `clear()` must run first to initialize callback registries and tick keyword dicts. If `_set_scale` ran before `clear()`, it would install locators and formatters that `clear()` would then reset.

---

## INV-10: TransformChainSetup(set_figure, _set_lim_and_transforms)

**What it says:** The transform chain (`transScale`, `transLimits`, `transData`, `transAxes`, `_xaxis_transform`, `_yaxis_transform`) is set up in `set_figure()` which calls `_set_lim_and_transforms()`. This happens before `cla()` in the `__init__` sequence.

**Where it's enforced:** `lib/matplotlib/axes/_base.py:615` (set_figure in init), `lib/matplotlib/axes/_base.py:763` (set_figure calls _set_lim_and_transforms), `lib/matplotlib/axes/_base.py:803-837` (_set_lim_and_transforms builds chain).

**What breaks if violated:** All artist rendering depends on `transData`. If the transform chain is not established before `cla()`, the title and patch setup inside `cla()` (which use `self.transAxes`) would fail. The transforms reference `self._viewLim` and `self.bbox`, which must already exist from `set_figure()`.

---

## INV-11: ViewLimLazyAutoscale(_viewLim, viewLim_property)

**What it says:** `self._viewLim` is the raw Bbox, but access through the `self.viewLim` property triggers `_unstale_viewLim()`, which checks all siblings in the share group and potentially runs `autoscale_view()`.

**Where it's enforced:** `lib/matplotlib/axes/_base.py:779-782` (viewLim property), `lib/matplotlib/axes/_base.py:765-777` (_unstale_viewLim).

**What breaks if violated:** Code that accesses `self._viewLim` directly (as `set_xlim` does at line 3722) bypasses autoscaling. Code that accesses `self.viewLim` may trigger autoscaling as a side effect. This distinction is critical -- internal code must carefully choose between the raw `_viewLim` and the property `viewLim`.

---

## INV-12: SetXlimPropagation(set_xlim, emit, shared_axes)

**What it says:** `set_xlim` with `emit=True` (the default) propagates the new limits to all siblings in the share group by calling `other.set_xlim(..., emit=False)`. The `emit=False` prevents infinite recursion.

**Where it's enforced:** `lib/matplotlib/axes/_base.py:3729-3737`.

**What breaks if violated:** Without the `emit=False` guard, setting limits on any member of a share group would trigger an infinite callback loop. Without the propagation, shared axes would have inconsistent view limits until the next draw.

---

## INV-13: SubplotBaseInitDelegation(SubplotBase, _axes_class)

**What it says:** `SubplotBase.__init__` calls `self._axes_class.__init__` (not `super().__init__`), where `_axes_class` is set by `subplot_class_factory`. The subplot class is dynamically generated via multiple inheritance: `type(name, (SubplotBase, axes_class), {})`.

**Where it's enforced:** `lib/matplotlib/axes/_subplots.py:33` (init delegation), `lib/matplotlib/axes/_subplots.py:161-162` via `cbook._make_class_factory`.

**What breaks if violated:** Because `SubplotBase` uses explicit `_axes_class.__init__` instead of `super()`, the MRO is bypassed. If a custom axes class relies on cooperative multiple inheritance (`super().__init__`), it may not compose correctly with `SubplotBase`.

---

## INV-14: GridSpecBelongsToFigure(GridSpec, figure)

**What it says:** A `GridSpec` may optionally be bound to a `Figure` via its `figure` attribute. `SubplotSpec.get_position()` uses this figure to compute grid cell positions. `GridSpec.subplots()` requires the figure to be set.

**Where it's enforced:** `lib/matplotlib/gridspec.py:270-274` (subplots checks figure), `lib/matplotlib/gridspec.py:143-202` (get_grid_positions takes fig parameter).

**What breaks if violated:** If a GridSpec is used with a different figure than the one it was created for, subplot positions will be computed using the wrong figure's `subplotpars`, leading to incorrect layout.

---

## INV-15: TwinAxesAdjustable(twinx/twiny, adjustable=datalim)

**What it says:** Both `twinx()`/`twiny()` and `SubplotBase._make_twin_axes()` set `adjustable='datalim'` on both the original and twin axes, and join them in `_twinned_axes`.

**Where it's enforced:** `lib/matplotlib/axes/_base.py:4650-4652` (_AxesBase._make_twin_axes), `lib/matplotlib/axes/_subplots.py:155-157` (SubplotBase._make_twin_axes).

**What breaks if violated:** If `adjustable` were left as `'box'` (the default), `apply_aspect()` would try to resize the axes box to match the aspect ratio, but twinned axes must occupy the same box. With `'datalim'`, the data limits are adjusted instead of the box size.

---

## INV-16: FigureClfClearsAndRemoves(clf, cla+delaxes)

**What it says:** `Figure.clf()` calls both `ax.cla()` AND `self.delaxes(ax)` for each axes, then clears the axes stack. The `cla()` call resets axes state; the `delaxes()` call removes the axes from the figure's tracking structures.

**Where it's enforced:** `lib/matplotlib/figure.py:2706-2713`.

**What breaks if violated:** If only `delaxes()` were called without `cla()`, axes in shared groups would retain stale references. If only `cla()` were called without `delaxes()`, the figure would still reference the old axes and they would be redrawn on the next render.

---

## INV-17: AxesStackTracking(_axstack, _localaxes)

**What it says:** The figure maintains two axes tracking structures: `_axstack` (ordered stack with current-axes tracking) and `_localaxes` (local axes list). Both must be updated in sync when axes are added or removed.

**Where it's enforced:** `lib/matplotlib/figure.py:780-781` (_add_axes_internal adds to both), `lib/matplotlib/figure.py:2706-2713` (clf clears _axstack).

**What breaks if violated:** If an axes is in `_axstack` but not `_localaxes` (or vice versa), iteration and drawing will miss axes or include stale references.

---

## INV-18: ClaGridReset(cla, grid)

**What it says:** `cla()` calls `self.grid(False)` to disable all gridlines, then immediately calls `self.grid(self._gridOn, ...)` with rcParams to re-enable based on configuration. This two-step reset ensures a clean slate.

**Where it's enforced:** `lib/matplotlib/axes/_base.py:1249-1251`.

**What breaks if violated:** Without the initial `grid(False)`, the second `grid()` call would toggle rather than set, because `grid()` without explicit `visible` parameter toggles the current state. The explicit `False` first ensures deterministic behavior.

---

## INV-19: XAxisLabelPositionInit(XAxis.__init__, label_position)

**What it says:** `XAxis.__init__` and `YAxis.__init__` set `label_position`, `label` transform, and `offsetText` transform using `self.axes.transAxes`. These are set in the subclass `__init__`, not in the base `Axis.__init__`, and not in `Axis.clear()`.

**Where it's enforced:** `lib/matplotlib/axis.py:2010-2025` (XAxis), `lib/matplotlib/axis.py:2276-2293` (YAxis).

**What breaks if violated:** `Axis.clear()` resets the label text to empty (line 802) and resets scale, but does NOT reset `label_position`, the label's transform, or the offsetText's transform. These are set only once during construction. If `clear()` were expected to fully reset axis state to construction-time defaults, the label position and transform setup would be missing.

---

## INV-20: SharedAxesClean(cla, _shared_axes.clean)

**What it says:** At the end of `cla()`, `self._shared_axes["x"].clean()` and `self._shared_axes["y"].clean()` are called to purge dead weak references from the class-level groupers.

**Where it's enforced:** `lib/matplotlib/axes/_base.py:1303-1304`.

**What breaks if violated:** Since the groupers use weak references internally (Grouper is backed by weakref), deleted axes would leave dead references. Without periodic cleaning, the grouper's internal mapping would grow unboundedly and `get_siblings()` could return stale entries.
