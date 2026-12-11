"""Neighbour prices on the windy 6-7 Jan 2025: observed, model before B8 (B7), model after B8c.
Values from workshop/person_b/neighbour_prices.py, run on the solved market runs of each state."""
import sys
from pathlib import Path
import numpy as np, matplotlib.pyplot as plt
sys.path.insert(0, str(Path.cwd() / "workshop/plotstyle"))
import studystyle as st
st.use()
zones = ["DK1", "FR", "BE", "NL", "PL", "AT", "CZ", "CH"]
obs = [25.7, 56.1, 60.1, 69.4, 72.1, 106.8, 114.5, 127.1]
before = [90.7, 86.3, 97.9, 98.8, 112.5, 105.0, 107.7, 94.6]
after = [float(v) for v in sys.argv[1:9]]
x = np.arange(len(zones))
fig, ax = plt.subplots(figsize=(7.8, 3.4))
ax.bar(x - 0.27, obs, 0.27, color="#222222")
ax.bar(x, before, 0.27, color=st.NEUTRAL)
ax.bar(x + 0.27, after, 0.27, color=st.BLUE)
ax.set_xticks(x, zones)
st.legend_squares(ax, [("#222222", "observed"), (st.NEUTRAL, "model before (B7)"), (st.BLUE, "model with Norway and Sweden (B8c)")])
ax.set_title("Day-ahead price of the neighbours on the windy 6 and 7 January 2025, EUR/MWh", loc="left")
fig.savefig("workshop/figures/neighbour_prices_jan67.png", dpi=300)
