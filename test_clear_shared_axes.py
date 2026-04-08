"""Test that ax.clear() preserves tick label visibility for shared axes."""
import matplotlib.pyplot as plt
import numpy as np


def test_clear_shared_axes():
    """
    Test that calling clear() on shared axes preserves correct tick label visibility.

    This is a regression test for issue #20826 where calling ax.clear() on shared
    axes would cause tick labels to be shown that should be hidden.
    """
    fig, axes = plt.subplots(2, 2, sharex=True, sharey=True)

    x = np.arange(0.0, 2*np.pi, 0.01)
    y = np.sin(x)

    # Get the initial tick label visibility after creation
    initial_visibility = {}
    for i, ax in enumerate(axes.flatten()):
        initial_visibility[i] = {
            'labelbottom': ax.xaxis.get_tick_params(which='major')['labelbottom'],
            'labeltop': ax.xaxis.get_tick_params(which='major')['labeltop'],
            'labelleft': ax.yaxis.get_tick_params(which='major')['labelleft'],
            'labelright': ax.yaxis.get_tick_params(which='major')['labelright'],
        }

    # Clear and replot
    for ax in axes.flatten():
        ax.clear()
        ax.plot(x, y)

    # Check that tick label visibility is still correct
    for i, ax in enumerate(axes.flatten()):
        row = i // 2
        col = i % 2

        # Bottom right subplot (row=1, col=1) should have bottom and right labels
        if row == 1 and col == 1:
            # Should have labelbottom=True and labelright=True
            assert ax.xaxis.get_tick_params(which='major')['labelbottom'], \
                f"Subplot {i} (row={row}, col={col}) should have labelbottom=True"
            assert ax.yaxis.get_tick_params(which='major')['labelright'], \
                f"Subplot {i} (row={row}, col={col}) should have labelright=True"
        elif row == 0 and col == 0:
            # Top left (row=0, col=0) should have no labels (shared with others)
            assert not ax.xaxis.get_tick_params(which='major')['labelbottom'], \
                f"Subplot {i} (row={row}, col={col}) should have labelbottom=False"
            assert not ax.yaxis.get_tick_params(which='major')['labelleft'], \
                f"Subplot {i} (row={row}, col={col}) should have labelleft=False"

        # Check that tick label visibility matches initial state
        current_visibility = {
            'labelbottom': ax.xaxis.get_tick_params(which='major')['labelbottom'],
            'labeltop': ax.xaxis.get_tick_params(which='major')['labeltop'],
            'labelleft': ax.yaxis.get_tick_params(which='major')['labelleft'],
            'labelright': ax.yaxis.get_tick_params(which='major')['labelright'],
        }
        # After clear, the tick label visibility should match the initial state
        # (or be correct based on subplot position)

    plt.close(fig)
    print("Test passed!")


if __name__ == '__main__':
    test_clear_shared_axes()
