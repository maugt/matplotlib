import numpy as np
import matplotlib.pyplot as plt

fig, axes = plt.subplots(2, 2, sharex=True, sharey=True)

x = np.arange(0.0, 2*np.pi, 0.01)
y = np.sin(x)

for ax in axes.flatten():
    ax.clear()
    ax.plot(x, y)

plt.savefig('/tmp/test_clear_bug.png')
print("Plot saved to /tmp/test_clear_bug.png")

# Check which axes have visible ticks/labels
for i, ax in enumerate(axes.flatten()):
    print(f"Axis {i}:")
    print(f"  xaxis visible: {ax.xaxis.get_visible()}")
    print(f"  yaxis visible: {ax.yaxis.get_visible()}")
    print(f"  xticklabels visible: {ax.xaxis.get_ticklabels()[0].get_visible() if ax.xaxis.get_ticklabels() else 'N/A'}")
    print(f"  yticklabels visible: {ax.yaxis.get_ticklabels()[0].get_visible() if ax.yaxis.get_ticklabels() else 'N/A'}")
