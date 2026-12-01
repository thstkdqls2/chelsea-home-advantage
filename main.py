"""Chelsea home advantage conditional on half-time draw type.
CAS1100-01 project | Python 3.11+ | See README.md for reproduction.
"""
from pathlib import Path
import argparse
import json
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
DEFAULT_CSV = ROOT / 'epl_matches_2010-2026.csv'
COLS = ['season', 'date', 'home_team', 'away_team', 'ht_home', 'ht_away', 'ft_home', 'ft_away']
GOALS = COLS[4:]
TYPES = ['0-0', 'Scoring draw']
VENUES = ['Home', 'Away']
GROUPS = pd.MultiIndex.from_product([TYPES, VENUES], names=['draw_type', 'venue'])


def load_matches(path):
    """Validate source schema, scores, dates and duplicate fixtures."""
    df = pd.read_csv(path, encoding='utf-8-sig')
    missing = set(COLS) - set(df.columns)
    if missing:
        raise ValueError(f'Missing columns: {sorted(missing)}')
    df = df[COLS].copy()
    if df.empty or df.isna().any().any():
        raise ValueError('Empty data or missing values in required columns.')
    for col in ['season', 'home_team', 'away_team']:
        df[col] = df[col].astype(str).str.strip()
        if df[col].eq('').any():
            raise ValueError(f'Empty text in {col}')
    df['date'] = pd.to_datetime(df['date'], format='%Y-%m-%d', errors='raise')
    for col in GOALS:
        values = pd.to_numeric(df[col], errors='raise')
        if not np.isfinite(values).all() or (values < 0).any() or (values % 1 != 0).any():
            raise ValueError(f'Invalid nonnegative integer score in {col}')
        df[col] = values.astype(int)
    if (df['ft_home'] < df['ht_home']).any() or (df['ft_away'] < df['ht_away']).any():
        raise ValueError('Full-time score cannot be below half-time score.')
    if df['home_team'].eq(df['away_team']).any():
        raise ValueError('A team cannot play itself.')
    if df.duplicated(['season', 'home_team', 'away_team']).any():
        raise ValueError('Duplicate league fixture detected.')
    return df.sort_values(['season', 'date', 'home_team', 'away_team']).reset_index(drop=True)


def points_for(goals_for, goals_against):
    """Premier League scoring rule."""
    return 3 if goals_for > goals_against else 1 if goals_for == goals_against else 0


def build_chelsea_matches(matches):
    """Compute opponent strength using only earlier dates within the same season.

    Read every fixture on a date before updating the standings for that date.
    This prevents information from the current match or later matches leaking in.
    """
    records = []
    for season, fixtures in matches.groupby('season', sort=True):
        standings = {}  # team -> [prior points, prior games]
        for date, day in fixtures.groupby('date', sort=True):
            for m in day.itertuples(index=False):
                if 'Chelsea' not in (m.home_team, m.away_team):
                    continue
                home = m.home_team == 'Chelsea'
                opponent = m.away_team if home else m.home_team
                prior_points, prior_games = standings.get(opponent, (0, 0))
                ppg = prior_points / prior_games if prior_games else np.nan
                strength = ('Insufficient history' if prior_games < 5 else
                            'Strong' if ppg >= 1.5 else 'Weak')
                ht_for, ht_against = (m.ht_home, m.ht_away) if home else (m.ht_away, m.ht_home)
                ft_for, ft_against = (m.ft_home, m.ft_away) if home else (m.ft_away, m.ft_home)
                draw_type = ('0-0' if ht_for == ht_against == 0 else
                             'Scoring draw' if ht_for == ht_against else 'Not a draw')
                records.append(dict(season=season, date=date, opponent=opponent,
                                    venue='Home' if home else 'Away', ht_for=ht_for,
                                    ht_against=ht_against, ft_for=ft_for, ft_against=ft_against,
                                    draw_type=draw_type, points=points_for(ft_for, ft_against),
                                    opponent_prior_points=prior_points, opponent_prior_games=prior_games,
                                    opponent_prior_ppg=ppg, strength=strength))
            # Update all league teams only AFTER reading the day's Chelsea matches.
            for m in day.itertuples(index=False):
                for team, gf, ga in [(m.home_team, m.ft_home, m.ft_away),
                                     (m.away_team, m.ft_away, m.ft_home)]:
                    stat = standings.setdefault(team, [0, 0])
                    stat[0] += points_for(gf, ga)
                    stat[1] += 1
    if not records:
        raise ValueError('No Chelsea fixtures found.')
    return pd.DataFrame(records)


def summarize(draws):
    """Count and aggregate the four groups; absent groups have undefined means."""
    table = draws.groupby(['draw_type', 'venue'])['points'].agg(
        matches='size', total_points='sum', mean_points='mean').reindex(GROUPS)
    for col in ['matches', 'total_points']:
        table[col] = table[col].fillna(0).astype(int)
    for label, score in [('wins', 3), ('draws', 1), ('losses', 0)]:
        table[label] = (draws.assign(flag=draws['points'].eq(score))
                        .groupby(['draw_type', 'venue'])['flag'].sum()
                        .reindex(GROUPS, fill_value=0).astype(int))
    return table[['matches', 'wins', 'draws', 'losses', 'total_points', 'mean_points']]


def home_advantage(table):
    """Home minus away PPG for each draw type, then difference of differences."""
    mean = table['mean_points'].unstack('venue')
    adv = mean['Home'] - mean['Away']
    return float(adv.loc['0-0']), float(adv.loc['Scoring draw']), float(adv.loc['0-0'] - adv.loc['Scoring draw'])


def season_bootstrap(draws, seasons, repeats=2000, seed=42):
    """Resample whole seasons, not individual fixtures (cluster bootstrap).

    Aggregate season/group counts and points first; repeating a season repeats
    its entire contribution. Recompute pooled match-weighted means each draw.
    """
    seasons = list(seasons)
    counts, sums = [], []
    for season in seasons:
        table = summarize(draws.loc[draws['season'].eq(season)])
        counts.append(table['matches'].to_numpy())
        sums.append(table['total_points'].to_numpy())
    counts, sums = np.asarray(counts), np.asarray(sums)
    rng = np.random.default_rng(seed)
    sample = rng.integers(0, len(seasons), size=(repeats, len(seasons)))
    n = counts[sample].sum(axis=1)
    p = sums[sample].sum(axis=1)
    valid = (n > 0).all(axis=1)
    means = p[valid] / n[valid]
    delta = means[:, 0] - means[:, 1] - means[:, 2] + means[:, 3]
    if not len(delta):
        raise ValueError('All bootstrap samples have an empty comparison group.')
    low, high = np.quantile(delta, [0.025, 0.975])
    return delta, float(low), float(high), int((~valid).sum())


def make_figures(table, advantages, delta_samples, ci, out, show=False):
    """Generate portable, English-labelled PNG charts (no Korean font needed)."""
    import matplotlib
    if not show:
        matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    blue, gray, teal = '#2156A4', '#A4AFBD', '#148477'
    plt.rcParams.update({'font.size': 11, 'axes.spines.top': False, 'axes.spines.right': False,
                         'figure.facecolor': 'white', 'axes.titleweight': 'bold'})
    figures = []
    def save(fig, name):
        fig.tight_layout()
        fig.savefig(out / name, dpi=180, bbox_inches='tight')
        figures.append(fig)
    def annotate(ax, bars, labels=None):
        for i, b in enumerate(bars):
            v = b.get_height()
            if np.isfinite(v):
                ax.annotate(labels[i] if labels is not None else f'{v:.3f}',
                            (b.get_x()+b.get_width()/2, v), xytext=(0, 6 if v >= 0 else -6),
                            textcoords='offset points', ha='center', va='bottom' if v >= 0 else 'top', fontsize=10)
    fig, ax = plt.subplots(figsize=(8, 4.7))
    x = np.arange(2)
    for venue, off, color in [('Home', -.19, blue), ('Away', .19, gray)]:
        values = [table.loc[(t, venue), 'mean_points'] for t in TYPES]
        labels = [f'{v:.3f}\n(n={table.loc[(t, venue), "matches"]})' for t,v in zip(TYPES,values)]
        bars = ax.bar(x+off, values, .34, label=venue, color=color)
        annotate(ax, bars, labels)
    ax.set(xticks=x, xticklabels=TYPES, ylabel='Mean points per match', ylim=(0,3), title='Chelsea points after a half-time draw')
    ax.legend(frameon=False); ax.grid(axis='y', alpha=.18); ax.set_axisbelow(True)
    save(fig, '01_mean_points.png')

    fig, ax = plt.subplots(figsize=(8, 4.7))
    vals = advantages.loc['All', ['advantage_0_0','advantage_scoring']].to_numpy(dtype=float)
    bars = ax.bar(TYPES, vals, color=[blue, gray], width=.48)
    annotate(ax, bars); ax.axhline(0,color='#333333',lw=.8)
    ax.set(ylabel='Home minus away points per match', title=f'Home advantage | Delta = {advantages.loc["All", "delta"]:+.3f}')
    ax.margins(y=.25); ax.grid(axis='y',alpha=.18); ax.set_axisbelow(True)
    save(fig, '02_home_advantage.png')

    fig, ax = plt.subplots(figsize=(8, 4.7))
    low, high = ci
    ax.hist(delta_samples, bins=35, color=blue, alpha=.8, edgecolor='white')
    ax.axvspan(low, high, color=teal, alpha=.12, label='95% percentile interval')
    ax.axvline(0, color='#B5443A', linestyle='--', label='No difference (0)')
    ax.axvline(advantages.loc['All','delta'], color='#172D4B', lw=2, label='Observed delta')
    ax.axvline(low, color=teal, linestyle=':'); ax.axvline(high, color=teal, linestyle=':')
    ax.set(xlabel='Delta (points per match)', ylabel='Resamples', title=f'Season bootstrap | 95% CI [{low:.3f}, {high:.3f}]')
    ax.legend(frameon=False, fontsize=9)
    save(fig, '03_bootstrap.png')

    fig, ax = plt.subplots(figsize=(8, 2.8))
    obs = advantages.loc['All','delta']
    ax.axvline(0,color='#B5443A',ls='--',label='No difference (0)')
    ax.hlines(0, low, high, color=blue, linewidth=3)
    ax.vlines([low,high], -.08,.08,color=blue,linewidth=2)
    ax.scatter([obs],[0],color=blue,s=60,zorder=3)
    for v,label,y in [(low,f'{low:.3f}',.17),(high,f'{high:.3f}',.17),(obs,f'{obs:+.3f}',-.2)]:
        ax.text(v,y,label,ha='center',va='center')
    ax.set(yticks=[],ylim=(-.42,.42),xlabel='Delta (points per match)',title='Observed delta and 95% bootstrap interval')
    ax.spines['left'].set_visible(False); ax.margins(x=.15)
    save(fig,'04_confidence_interval.png')

    fig, ax = plt.subplots(figsize=(8, 4.8))
    x = np.arange(len(advantages))
    for col, label, off, color in [('advantage_0_0','0-0',-.19,blue),('advantage_scoring','Scoring draw',.19,gray)]:
        bars = ax.bar(x+off,advantages[col],.34,label=label,color=color)
        annotate(ax,bars)
    ax.axhline(0,color='#333333',lw=.8)
    ax.set(xticks=x,xticklabels=advantages.index,ylabel='Home minus away points per match',title='Home advantage by prior opponent strength')
    ax.margins(y=.25); ax.legend(frameon=False); ax.grid(axis='y',alpha=.18); ax.set_axisbelow(True)
    save(fig,'05_opponent_strength.png')
    if show:
        plt.show()
    for fig in figures:
        plt.close(fig)


def run(csv_path, output, repeats=2000, seed=42, show=False):
    """Complete reproducible workflow: validate, calculate, export, visualize."""
    if repeats < 1:
        raise ValueError('Bootstrap repeats must be positive.')
    out = Path(output)
    out.mkdir(parents=True, exist_ok=True)
    matches = load_matches(csv_path)
    seasons = sorted(matches['season'].unique())
    chelsea = build_chelsea_matches(matches)
    draws = chelsea.loc[chelsea['draw_type'].isin(TYPES)].copy()
    table = summarize(draws)
    if table['matches'].eq(0).any():
        raise ValueError('At least one main comparison group has no matches.')
    subsets = {'All': draws, 'Strong': draws.loc[draws['strength'].eq('Strong')],
               'Weak': draws.loc[draws['strength'].eq('Weak')]}
    group_tables = {label: summarize(data) for label, data in subsets.items()}
    adv = pd.DataFrame.from_dict({k: home_advantage(v) for k,v in group_tables.items()},
                                 orient='index', columns=['advantage_0_0','advantage_scoring','delta'])
    adv.index.name = 'opponent_group'
    delta_samples, low, high, invalid = season_bootstrap(draws, seasons, repeats, seed)
    observed = float(adv.loc['All','delta'])
    direction = 'positive' if observed > 0 else 'negative' if observed < 0 else 'zero'
    if low > 0:
        interpretation = 'Positive difference; the 95% interval excludes zero.'
    elif high < 0:
        interpretation = 'Negative difference; the 95% interval excludes zero.'
    else:
        interpretation = 'The 95% interval includes zero; the direction is uncertain.'
    summary = dict(league_matches=len(matches), seasons=len(seasons), chelsea_matches=len(chelsea),
                   halftime_draw_matches=len(draws), strength_excluded_matches=int(draws['strength'].eq('Insufficient history').sum()),
                   bootstrap_repeats=repeats, bootstrap_valid=len(delta_samples), bootstrap_invalid=invalid,
                   random_seed=seed, observed_delta=observed, ci_95=[low,high],
                   observed_direction=direction, interpretation=interpretation)
    chelsea.to_csv(out/'chelsea_matches.csv',index=False)
    draws.to_csv(out/'halftime_draw_matches.csv',index=False)
    table.to_csv(out/'group_summary.csv')
    pd.concat(group_tables,names=['opponent_group']).to_csv(out/'strength_group_summary.csv')
    adv.to_csv(out/'home_advantage.csv')
    pd.DataFrame({'delta':delta_samples}).to_csv(out/'bootstrap_samples.csv',index=False)
    (out/'summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    lines = ['CHELSEA HOME ADVANTAGE PROJECT', '='*64,
             f'League matches: {len(matches)} | Seasons: {len(seasons)} | Chelsea: {len(chelsea)} | HT draws: {len(draws)}',
             '\n[1] Main comparison (points per match)', table.to_string(float_format=lambda x:f'{x:.3f}'),
             '\n[2] Home advantage and delta',adv.to_string(float_format=lambda x:f'{x:+.3f}'),
             '\n[3] Season bootstrap',f'Repeats: {repeats} | Valid: {len(delta_samples)} | Invalid: {invalid} | Seed: {seed}',
             f'Observed delta: {observed:+.3f} | 95% CI: [{low:+.3f}, {high:+.3f}]',interpretation,
             '\n[4] Opponent strength: prior PPG >= 1.5 (Strong), < 1.5 (Weak)',
             f'Excluded (<5 prior games): {summary["strength_excluded_matches"]}',
             pd.concat({k:v for k,v in group_tables.items() if k != 'All'},names=['opponent_group']).to_string(float_format=lambda x:f'{x:.3f}'),
             '\n[5] Conclusion',f'Observed difference: {direction}. '+('Consistent with the proposed direction.' if observed>0 else 'Not consistent with the proposed positive direction.'),
             'Observational comparison only; no causal claim. Strength strata are descriptive.']
    report='\n'.join(lines)+'\n'
    (out/'analysis_report.txt').write_text(report,encoding='utf-8')
    print(report)
    make_figures(table,adv,delta_samples,(low,high),out,show)
    print(f'Results saved to: {out.resolve()}')
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--csv', type=Path, default=DEFAULT_CSV, help='Input CSV path')
    parser.add_argument('--output', type=Path, default=ROOT/'results', help='Output directory')
    parser.add_argument('--repeats', type=int, default=2000, help='Number of season bootstrap resamples')
    parser.add_argument('--seed', type=int, default=42, help='Random seed')
    parser.add_argument('--show', action='store_true', help='Also display charts in interactive windows')
    args = parser.parse_args()
    try:
        run(args.csv,args.output,args.repeats,args.seed,args.show)
    except (OSError, ValueError, pd.errors.ParserError) as exc:
        parser.exit(1,f'Error: {exc}\n')


if __name__ == '__main__':
    main()
