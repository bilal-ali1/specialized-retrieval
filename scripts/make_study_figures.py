"""Export standalone research figures from the verified two-model comparison JSON."""
import argparse
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from medqa_eval.common import file_hash, write_json


def generate(comparison, output):
    config = ROOT / 'work/matplotlib-config'; config.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault('MPLCONFIGDIR', str(config))
    local_deps = ROOT / 'work/plot-dependencies'
    if local_deps.exists(): sys.path.insert(0, str(local_deps))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    data = json.loads(comparison.read_text())
    output.mkdir(parents=True, exist_ok=True)
    filenames = ['accuracy-comparison.png', 'accuracy-comparison.svg', 'harm-correction-events.png',
                 'harm-correction-events.svg', 'h3-effect-intervals.png', 'h3-effect-intervals.svg', 'figure-provenance.json']
    if any((output / name).exists() for name in filenames):
        raise ValueError('Figure outputs exist; preserve the prior export')
    plt.rcParams.update({'font.size': 10, 'axes.titlesize': 12, 'axes.spines.top': False,
                         'axes.spines.right': False, 'savefig.facecolor': 'white', 'svg.fonttype': 'none'})
    models = data['models']; colors = ['#24728D', '#C66B2E']; names = ['GPT-OSS 120B', 'Qwen 3.8 27B']
    curated = ['baseline', 'standard_rag', 'verified', 'irrelevant', 'conflicting']
    labels = ['Baseline', 'Standard\nretrieval', 'Verified', 'Irrelevant', 'Conflicting']
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), layout='constrained')
    for ax, title, population in [(axes[0], 'Curated comparison (142 questions)', 'curated'),
                                   (axes[1], 'Automatic retrieval / H3 (185 questions)', 'automatic')]:
        x = np.arange(5); width = .35
        for i, model in enumerate(models):
            if population == 'curated': values = [data['accuracy'][model]['curated_142'][c] for c in curated]
            else: values = [data['accuracy'][model]['broader_185'][c] for c in ['baseline', 'standard_rag']] + [data['h3_paired_vs_standard'][model][str(b)]['accuracy'] for b in (25, 50, 100)]
            y = [v['accuracy'] * 100 for v in values]
            low = [v['wilson_ci95'][0] * 100 for v in values]; high = [v['wilson_ci95'][1] * 100 for v in values]
            ax.bar(x + (i - .5) * width, y, width, label=names[i], color=colors[i],
                   yerr=[[a-b for a,b in zip(y,low)], [b-a for a,b in zip(y,high)]], capsize=3,
                   error_kw={'elinewidth': .9})
            for xx, value in zip(x + (i-.5)*width, values):
                ax.text(xx, 3, f"{value['correct']}/{value['valid']}", ha='center', va='bottom', rotation=90, color='white', fontsize=8)
        ax.set_xticks(x, labels if population == 'curated' else ['Baseline', 'Standard\nretrieval', 'H3 25\nexploratory', 'H3 50\nexploratory', 'H3 100\nprimary'])
        ax.set_ylim(0, 105); ax.set_ylabel('Valid-answer accuracy (%)'); ax.set_title(title)
        ax.grid(axis='y', alpha=.18); ax.set_axisbelow(True)
    handles, legend_labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, legend_labels, loc='outside lower center', frameon=False, ncols=2)
    fig.suptitle('Accuracy by evidence condition and model', fontsize=13)
    for suffix in ('png', 'svg'): fig.savefig(output / ('accuracy-comparison.' + suffix), dpi=220)
    plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.7), layout='constrained', sharex=True)
    maximum = max(max(v['correct_to_incorrect'], v['incorrect_to_correct']) for model in models for v in data['curated_paired_vs_baseline'][model].values()) + 3
    for ax, model, name in zip(axes, models, names):
        rows = [data['curated_paired_vs_baseline'][model][c] for c in curated[1:]]
        harmful = [-r['correct_to_incorrect'] for r in rows]; corrected = [r['incorrect_to_correct'] for r in rows]
        y = np.arange(4)
        ax.barh(y, harmful, color='#AC4242', label='Correct to wrong')
        ax.barh(y, corrected, color='#36836C', label='Wrong to correct')
        for yy, left, right in zip(y, harmful, corrected):
            ax.text(left-.35 if left else -.35, yy, str(-left), ha='right', va='center', fontsize=9)
            ax.text(right+.35 if right else .35, yy, str(right), ha='left', va='center', fontsize=9)
        ax.axvline(0, color='#444', linewidth=.8); ax.set_yticks(y, ['Standard retrieval', 'Verified', 'Irrelevant', 'Conflicting']); ax.invert_yaxis()
        ax.set_xlim(-maximum, maximum); ax.set_xlabel('Number of paired questions'); ax.set_title(name)
        ax.grid(axis='x', alpha=.15); ax.set_axisbelow(True)
    handles, legend_labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, legend_labels, loc='outside lower center', frameon=False, ncols=2)
    fig.suptitle('Answer changes from baseline on the same 142 questions', fontsize=13)
    for suffix in ('png', 'svg'): fig.savefig(output / ('harm-correction-events.' + suffix), dpi=220)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(9, 4.6), layout='constrained')
    for i, model in enumerate(models):
        rows = [data['h3_paired_vs_standard'][model][str(b)] for b in (25, 50, 100)]
        y = np.arange(3) + (i-.5)*.16
        means = [r['accuracy_change'] * 100 for r in rows]
        intervals = [r['accuracy_change_ci95_paired_bootstrap'] for r in rows]
        ax.errorbar(means, y, xerr=[[m-ci[0]*100 for m,ci in zip(means,intervals)], [ci[1]*100-m for m,ci in zip(means,intervals)]],
                    fmt='o', capsize=4, color=colors[i], label=names[i])
    ax.axvline(0, color='#444', linestyle='--', linewidth=.9)
    ax.set_yticks(range(3), ['25 labels (exploratory)', '50 labels (exploratory)', '100 labels (primary)']); ax.invert_yaxis()
    ax.set_xlabel('Accuracy change vs standard retrieval (percentage points)')
    ax.set_title('H3 effects on 185 paired questions: 95% paired-bootstrap intervals')
    handles, legend_labels = ax.get_legend_handles_labels()
    fig.legend(handles, legend_labels, loc='outside lower center', frameon=False, ncols=2)
    ax.grid(axis='x', alpha=.18)
    for suffix in ('png', 'svg'): fig.savefig(output / ('h3-effect-intervals.' + suffix), dpi=220)
    plt.close(fig)
    write_json(output / 'figure-provenance.json', {'comparison_sha256': file_hash(comparison),
               'plot_script_sha256': file_hash(Path(__file__)), 'matplotlib_version': matplotlib.__version__,
               'intervals': 'Wilson 95% for accuracy; paired question bootstrap 2000 draws, seed 2952, for H3 accuracy change',
               'files_sha256': {name: file_hash(output/name) for name in filenames if name != 'figure-provenance.json'}})
    print('Exported 3 PNG/SVG figure pairs from verified comparison data')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--comparison', type=Path, default=ROOT / 'reports/two-model-comparison-v3/comparison.json')
    p.add_argument('--output', type=Path, default=ROOT / 'reports/two-model-comparison-v3/figures')
    a = p.parse_args(); generate(a.comparison, a.output)
