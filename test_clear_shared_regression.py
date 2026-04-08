"""Regression test for issue #20826: ax.clear() adds extra ticks on shared axes."""
import matplotlib.pyplot as plt
import numpy as np


def test_clear_shared_axes_no_extra_ticks():
    """
    Verify that ax.clear() doesn't add extra ticks/labels on shared axes.

    This reproduces the issue from bug #20826 where calling clear() on
    shared axes would cause tick labels to appear that should be hidden.
    """
    fig, axes = plt.subplots(2, 2, sharex=True, sharey=True)
    x = np.arange(0.0, 2*np.pi, 0.01)
    y = np.sin(x)

    # Store the initial visible tick labels for each subplot
    # In a 2x2 shared subplot grid:
    # - Top-left and top-right should not show x-axis labels (labelbottom=False)
    # - Top-left and bottom-left should not show y-axis labels (labelleft=False)
    # - Bottom-right should show both

    initial_ticks = {}
    for i, ax in enumerate(axes.flatten()):
        row = i // 2
        col = i % 2
        initial_ticks[i] = {
            'labelbottom': ax.xaxis.get_tick_params(which='major')['labelbottom'],
            'labelleft': ax.yaxis.get_tick_params(which='major')['labelleft'],
        }

    # Clear each axis and replot
    for ax in axes.flatten():
        ax.clear()
        ax.plot(x, y)

    # Verify that tick label visibility is unchanged after clear
    for i, ax in enumerate(axes.flatten()):
        row = i // 2
        col = i % 2

        # Check x-axis labels
        should_have_x_labels = (row == 1)  # Only bottom row
        current_labelbottom = ax.xaxis.get_tick_params(which='major')['labelbottom']
        assert current_labelbottom == should_have_x_labels, \
            f"Subplot {i} at row {row}: expected labelbottom={should_have_x_labels}, " \
            f"got {current_labelbottom}"

        # Check y-axis labels
        should_have_y_labels = (col == 0)  # Only left column
        current_labelleft = ax.yaxis.get_tick_params(which='major')['labelleft']
        assert current_labelleft == should_have_y_labels, \
            f"Subplot {i} at col {col}: expected labelleft={should_have_y_labels}, " \
            f"got {current_labelleft}"

    plt.close(fig)
    print("✓ Test passed: clear() preserves correct tick label visibility")


if __name__ == '__main__':
    test_clear_shared_axes_no_extra_ticks()
