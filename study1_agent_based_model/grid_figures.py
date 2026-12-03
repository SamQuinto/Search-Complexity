"""Draw the Study 1 distribution and party-by-issue heatmap."""

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, Normalize, PowerNorm, to_rgba
from matplotlib.patches import FancyBboxPatch
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d

from . import grid

INK = '#281739'
MUTED = '#574b63'
PURPLE = '#5b2881'
LAVENDER = '#d9c4e6'
GOLD = '#c98235'
PARTY_COLORS = ('#502570', '#9867b2', '#e7d8ee')
ISSUE_COLORS = ('#a85b1f', '#df9d51', '#f4e0c7')


def group_zeros(zeros, column):
    n = zeros[column].value_counts()
    return [int(n.get(2, 0)), int(n.get(3, 0)), int(n.loc[n.index >= 4].sum())]


def positive_curve(frame):
    """Smooth positive bins using all configurations as the denominator."""
    shares, edges = np.histogram(100*frame.loc[frame.blocked_packages.gt(0), 'search_complexity'],
                                 bins=np.linspace(0, 100, 26))
    mids = (edges[:-1]+edges[1:])/2
    share_pct = 100*shares/len(frame)
    smooth_x = np.linspace(mids[0], mids[-1], 350)
    smooth_y = PchipInterpolator(mids, gaussian_filter1d(share_pct, .85, mode='nearest'))(smooth_x)
    return mids, share_pct, smooth_x, smooth_y


def distribution(frame):
    zeros = frame.loc[frame.blocked_packages.eq(0)]
    zero_pct = 100*len(zeros)/len(frame)
    mids, share_pct, smooth_x, smooth_y = positive_curve(frame)

    fig = plt.figure(figsize=(12.2, 6.05), facecolor='white')
    fig.text(.073, .93, 'Search complexity across 100,000 configurations', fontsize=21, weight='bold', color=INK)
    fig.text(.073, .875, '1,000 matched payoff tables at each combination of 2–11 parties and 2–11 issues',
             fontsize=10.6, color=MUTED)
    ax = fig.add_axes([.077, .185, .54, .615])
    ax.bar(mids, share_pct, width=3.5, color=LAVENDER, linewidth=0, zorder=2)
    ax.fill_between(smooth_x, smooth_y, color=PURPLE, alpha=.09, zorder=2)
    ax.plot(smooth_x, smooth_y, color=PURPLE, linewidth=2.2, zorder=3)
    ax.bar(0, zero_pct, width=1.9, color=GOLD, zorder=4)
    ax.annotate(f'{zero_pct:.1f}% at zero', (0, zero_pct), xytext=(11, 0), textcoords='offset points',
                color='#884915', fontsize=11, weight='bold', va='center')
    ax.set(xlim=(-2.8, 100), ylim=(0, 20), xticks=np.arange(0, 101, 20),
           xlabel='Search complexity', ylabel='Share of configurations')
    ax.xaxis.set_major_formatter(ticker.PercentFormatter(100, decimals=0))
    ax.yaxis.set_major_locator(ticker.MultipleLocator(5))
    ax.yaxis.set_major_formatter(ticker.PercentFormatter(100, decimals=0))
    ax.set_axisbelow(True)
    ax.grid(axis='y', color='#e8dfeb', linewidth=.8)
    ax.tick_params(colors=MUTED, length=0, pad=6)
    for side in ('top', 'right', 'left'):
        ax.spines[side].set_visible(False)
    ax.spines['bottom'].set_color('#c6b7cd')
    fig.text(.077, .078, 'Bars use 4-point bins. The curve smooths positive values. Exact zeros have their own bar.',
             fontsize=9, color=MUTED)

    # The inset uses the same zero-complexity cases in both rings.
    panel = FancyBboxPatch((.653, .111), .31, .70, boxstyle='round,pad=.010,rounding_size=.020',
                           transform=fig.transFigure, facecolor='#faf7fc', edgecolor='#eadff1', linewidth=.8,
                           zorder=-1)
    fig.add_artist(panel)
    fig.text(.672, .757, 'Where zero complexity appears', fontsize=12.3, weight='bold', color=INK)
    fig.text(.672, .719, 'Share of the zero-complexity configurations', fontsize=9.0, color=MUTED)
    parties = group_zeros(zeros, 'parties')
    issues = group_zeros(zeros, 'issues')
    donut = fig.add_axes([.687, .30, .24, .405], facecolor='none')
    donut.pie(issues, colors=ISSUE_COLORS, startangle=90, counterclock=False,
              radius=1, wedgeprops={'width': .20, 'edgecolor': '#faf7fc', 'linewidth': 1.8})
    donut.pie(parties, colors=PARTY_COLORS, startangle=90, counterclock=False,
              radius=.76, wedgeprops={'width': .20, 'edgecolor': '#faf7fc', 'linewidth': 1.8})
    donut.text(0, .04, f'{len(zeros):,}', ha='center', va='center', color=INK, fontsize=14, weight='bold')
    donut.text(0, -.16, 'configurations', ha='center', va='center', color=MUTED, fontsize=8.5)
    for xpos, title, values, colors in ((.673, 'Parties · inner ring', parties, PARTY_COLORS),
                                        (.822, 'Issues · outer ring', issues, ISSUE_COLORS)):
        fig.text(xpos, .294, title, color=INK, weight='bold', fontsize=8.5)
        for i, (label, value, color) in enumerate(zip(('2', '3', '4–11'), values, colors)):
            y = .262-i*.035
            fig.text(xpos, y, '■', color=color, fontsize=8.4)
            fig.text(xpos+.013, y, f'{label}   {value/len(zeros):.1%}', color=MUTED, fontsize=8.5)
    best = zeros.groupby(['parties', 'issues']).size().idxmax()
    fig.text(.672, .139, f'Most common combination  ·  {best[0]} parties, {best[1]} issues', color=INK, fontsize=8.5)
    return fig


def party_comparison(frame):
    """Compare two party counts and show the point mass at zero separately."""
    fig = plt.figure(figsize=(11.6, 5.85), facecolor='white')
    fig.text(.073, .93, 'Search complexity with two or five parties', fontsize=21, weight='bold', color=INK)
    fig.text(.073, .875, '10,000 configurations per party count, spread equally across 2–11 issues',
             fontsize=10.6, color=MUTED)

    panel = FancyBboxPatch((.067, .198), .279, .581, boxstyle='round,pad=.012,rounding_size=.020',
                           transform=fig.transFigure, facecolor='#faf7fc', edgecolor='#eadff1', linewidth=.8,
                           zorder=-1)
    fig.add_artist(panel)
    fig.text(.087, .718, 'Exactly zero', fontsize=12.3, weight='bold', color=INK)
    fig.text(.087, .679, 'Share of all configurations in each group', fontsize=8.7, color=MUTED)
    zero_ax = fig.add_axes([.087, .245, .239, .398], facecolor='none')
    zero_ax.set(xlim=(0, 100), ylim=(-.2, 1.65))
    zero_ax.axis('off')

    fig.text(.423, .766, 'Positive search complexity', fontsize=12.3, weight='bold', color=INK)
    curve_ax = fig.add_axes([.423, .198, .532, .505])
    for parties, y, color, line, pattern in ((2, 1.08, PURPLE, '-', '////'),
                                              (5, .25, '#a35119', '--', '....')):
        configs = frame.loc[frame.parties.eq(parties)]
        n_zero = int(configs.blocked_packages.eq(0).sum())
        zero_pct = 100*n_zero/len(configs)
        zero_ax.text(0, y+.24, f'{parties} parties', color=color, fontsize=10.7, weight='bold')
        zero_ax.text(100, y+.24, f'{zero_pct:.1f}%', color=color, fontsize=12, weight='bold', ha='right')
        zero_ax.barh(y, 100, height=.15, color='#eee7f1', linewidth=0)
        zero_ax.barh(y, zero_pct, height=.15, linewidth=.5, facecolor=to_rgba(color, .18),
                     edgecolor=color, hatch=pattern)
        zero_ax.text(0, y-.21, f'{n_zero:,} of {len(configs):,}', fontsize=9, color=MUTED)

        _, _, x, share = positive_curve(configs)
        curve_ax.fill_between(x, share, color=color, alpha=.10, linewidth=0)
        curve_ax.plot(x, share, color=color, linewidth=2.4, linestyle=line, label=f'{parties} parties')

    curve_ax.set(xlim=(0, 100), ylim=(0, None), xticks=np.arange(0, 101, 20),
                 xlabel='Search complexity', ylabel='Share of configurations per bin')
    curve_ax.xaxis.set_major_formatter(ticker.PercentFormatter(100, decimals=0))
    curve_ax.yaxis.set_major_formatter(ticker.PercentFormatter(100, decimals=0))
    curve_ax.yaxis.set_major_locator(ticker.MaxNLocator(5, integer=True))
    curve_ax.set_axisbelow(True)
    curve_ax.grid(axis='y', color='#e8dfeb', linewidth=.8)
    curve_ax.tick_params(colors=MUTED, length=0, pad=6)
    for side in ('top', 'right', 'left'):
        curve_ax.spines[side].set_visible(False)
    curve_ax.spines['bottom'].set_color('#c6b7cd')
    curve_ax.legend(loc='upper right', frameon=False, labelcolor=INK, fontsize=9.5)
    fig.text(.073, .075, 'Curves smooth 4-percentage-point bins. Both panels use all configurations in each group as the denominator.',
             fontsize=9, color=MUTED)
    return fig


def draw_heatmap(matrix, *, colors, norm, ticks, title, subtitle, note, cell_format, scale_format,
                 mask_zeros=False):
    fig = plt.figure(figsize=(8.9, 7.65), facecolor='white')
    fig.text(.109, .936, title, fontsize=22, weight='bold', color=INK)
    fig.text(.109, .889, subtitle, fontsize=10.8, color=MUTED)
    ax = fig.add_axes([.115, .145, .72, .69])
    values = matrix.to_numpy()
    pixels = np.ma.masked_equal(values, 0) if mask_zeros else values
    mesh = ax.imshow(pixels, cmap=colors, norm=norm, aspect='auto')
    ax.set(xticks=range(len(matrix.columns)), xticklabels=matrix.columns,
           yticks=range(len(matrix.index)), yticklabels=matrix.index,
           xlabel='Number of issues', ylabel='Number of parties')
    ax.xaxis.labelpad = 10
    ax.yaxis.labelpad = 9
    ax.tick_params(axis='both', colors=MUTED, length=0, pad=7)
    ax.set_xticks(np.arange(-.5, len(matrix.columns)), minor=True)
    ax.set_yticks(np.arange(-.5, len(matrix.index)), minor=True)
    ax.tick_params(which='minor', bottom=False, left=False)
    ax.grid(which='minor', color='white', linewidth=.9)
    for spine in ax.spines.values():
        spine.set_visible(False)
    for (row, col), value in np.ndenumerate(values):
        rgb = colors(norm(value))[:3]
        foreground = 'white' if np.dot(rgb, [.2126, .7152, .0722]) < .51 else INK
        ax.text(col, row, format(value, cell_format), ha='center', va='center', color=foreground, fontsize=9.3)
    scale = fig.add_axes([.865, .145, .025, .69])
    colorbar = fig.colorbar(mesh, cax=scale, ticks=ticks, format=scale_format)
    colorbar.outline.set_visible(False)
    colorbar.ax.tick_params(colors=MUTED, length=0, labelsize=9, pad=7)
    fig.text(.109, .050, note, fontsize=9, color=MUTED)
    return fig


def heatmap(summary):
    matrix = summary.pivot(index='parties', columns='issues', values='mean_search_complexity')
    colors = LinearSegmentedColormap.from_list('purple', ['#f9f4fc', '#dac1e9', '#a370bb', '#643687', '#2c104d'])
    # Keep whole percentage labels and a fixed 0–90% scale.
    return draw_heatmap(matrix, colors=colors, norm=Normalize(0, .9), ticks=np.arange(0, 91, 15)/100,
                        title='Mean search complexity', subtitle='Each cell averages 1,000 matched payoff tables',
                        note='Search complexity is the share of packages without an improving one-issue path to the bargaining zone.',
                        cell_format='.0%', scale_format=ticker.PercentFormatter(1))


def zero_heatmap(summary):
    matrix = summary.pivot(index='parties', columns='issues', values='zero_complexity')
    colors = LinearSegmentedColormap.from_list('amber', ['#fff8ea', '#f4d4a0', '#dc994e', '#a95b23', '#6d310f'])
    colors.set_bad('#efeef2')
    return draw_heatmap(matrix, colors=colors, norm=PowerNorm(.5, vmin=0, vmax=1000),
                        ticks=(0, 25, 100, 250, 500, 750, 1000), title='Configurations with zero search complexity',
                        subtitle='Counts out of 1,000 configurations in each cell',
                        note='Gray cells contain zero. The square-root color scale makes small counts easier to see.',
                        cell_format='d', scale_format=ticker.StrMethodFormatter('{x:,.0f}'), mask_zeros=True)


def render(destination, *, force=False):
    source = grid.run(force=force)
    frame, summary = (pd.read_csv(source / path) for path in grid.FILES[:2])
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    for name, figure in (('search_complexity_distribution', distribution(frame)),
                         ('search_complexity_by_party_count', party_comparison(frame)),
                         ('search_complexity_heatmap', heatmap(summary)),
                         ('zero_search_complexity_heatmap', zero_heatmap(summary))):
        figure.savefig(destination / f'{name}.png', dpi=180)
        figure.savefig(destination / f'{name}.pdf')
        plt.close(figure)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=grid.CACHE)
    parser.add_argument('--force', action='store_true')
    args = parser.parse_args()
    render(args.output, force=args.force)
