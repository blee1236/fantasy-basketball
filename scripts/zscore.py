"""Nine-category z-scores, shared by build.py and history.py."""
import statistics as st

POOL = 156     # 12 teams x 13 active roster spots


def zscores(rows):
    """rows: {id: [FGM, FGA, FTM, FTA, 3PM, PTS, REB, AST, ST, BLK, TO]}.

    Percentages are weighted by attempts. Returns ({id: (rank, value, z)}, baseline), where
    baseline is [league FG%, league FT%, means, standard deviations] of the top 156 players.
    """
    ids, z = list(rows), {}
    total = lambda i: sum(z[i])
    pool = sorted(ids, key=lambda i: -rows[i][5])[:POOL]
    for _ in range(12):
        fg = sum(rows[i][0] for i in pool) / sum(rows[i][1] for i in pool)
        ft = sum(rows[i][2] for i in pool) / sum(rows[i][3] for i in pool)
        v = {i: [r[0] - fg * r[1], r[2] - ft * r[3], *r[4:10], -r[10]] for i, r in rows.items()}
        mu = [st.mean(v[i][k] for i in pool) for k in range(9)]
        sd = [st.pstdev(v[i][k] for i in pool) for k in range(9)]
        z = {i: [(v[i][k] - mu[k]) / sd[k] for k in range(9)] for i in ids}
        pool = sorted(ids, key=lambda i: -total(i))[:POOL]
    ranked = sorted(ids, key=lambda i: -total(i))
    return {i: (n + 1, total(i), z[i]) for n, i in enumerate(ranked)}, [fg, ft, mu, sd]
