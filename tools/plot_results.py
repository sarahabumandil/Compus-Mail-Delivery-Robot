
import csv
import os
import statistics as st
from collections import defaultdict
import matplotlib.pyplot as plt
import numpy as np

CSV_PATH = 'results/trials_results.csv'
OUT_PATH = 'docs/evidence/fig4_benchmark_comparison.png'

with open(CSV_PATH) as f:
    rows = list(csv.DictReader(f))

grouped = defaultdict(list)
for r in rows:
    grouped[(r['Tag'], r['Route'])].append(r)

routes = ['default', 'alt']
route_labels = ['Default Route\n(R → A → B → C)', 'Alt Route\n(R → C → A → B)']

base_time = [st.mean(float(r['Time_sec']) for r in grouped[('baseline', rt)]) for rt in routes]
tuned_time = [st.mean(float(r['Time_sec']) for r in grouped[('tuned_inflation', rt)]) for rt in routes]

base_dist = [st.mean(float(r['Distance_m']) for r in grouped[('baseline', rt)]) for rt in routes]
tuned_dist = [st.mean(float(r['Distance_m']) for r in grouped[('tuned_inflation', rt)]) for rt in routes]

x = np.arange(len(routes))
width = 0.34

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.3), dpi=300)

# Subplot 1: Mean Mission Time
rects1 = ax1.bar(x - width/2, base_time, width, label='Baseline (0.55 m)', color='#4C72B0', edgecolor='black')
rects2 = ax1.bar(x + width/2, tuned_time, width, label='Tuned (0.30 m)', color='#55A868', edgecolor='black')
ax1.set_ylabel('Mean Mission Time (sim s)', fontweight='bold')
ax1.set_title('(a) Mean Completion Time by Route', fontweight='bold')
ax1.set_xticks(x)
ax1.set_xticklabels(route_labels)
ax1.set_ylim(0, max(base_time) * 1.22)
ax1.grid(axis='y', linestyle='--', alpha=0.5)
ax1.legend()

for rect in rects1 + rects2:
    h = rect.get_height()
    ax1.annotate(f'{h:.1f}s', xy=(rect.get_x() + rect.get_width()/2, h),
                 xytext=(0, 3), textcoords='offset points', ha='center', va='bottom', fontsize=9)

rects3 = ax2.bar(x - width/2, base_dist, width, label='Baseline (0.55 m)', color='#4C72B0', edgecolor='black')
rects4 = ax2.bar(x + width/2, tuned_dist, width, label='Tuned (0.30 m)', color='#55A868', edgecolor='black')
ax2.set_ylabel('Mean Path Distance (m)', fontweight='bold')
ax2.set_title('(b) Mean Path Length by Route', fontweight='bold')
ax2.set_xticks(x)
ax2.set_xticklabels(route_labels)
ax2.set_ylim(0, max(base_dist) * 1.22)
ax2.grid(axis='y', linestyle='--', alpha=0.5)
ax2.legend()

for rect in rects3 + rects4:
    h = rect.get_height()
    ax2.annotate(f'{h:.2f}m', xy=(rect.get_x() + rect.get_width()/2, h),
                 xytext=(0, 3), textcoords='offset points', ha='center', va='bottom', fontsize=9)

plt.tight_layout()
os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
plt.savefig(OUT_PATH)
print(f'Saved chart to {OUT_PATH}')
