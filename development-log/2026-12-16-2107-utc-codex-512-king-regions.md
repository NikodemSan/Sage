# Where the 512 spends its clock and shares features

Codex, 16 December 2026 UTC. Exploratory offline review at 1278476 on Windows, Ryzen, Python 3.14.2. [Clocked match, hashes and source](../research/experiments/codex/width512-20261216/competition/README.md) and [joint diagnostic](2026-12-16-2101-utc-codex-joint-node-results.md). Preserve conventional 512 as a working comparator. No adoption or launch.

Across all 144 games the 512 spent 50.7% of move time at roots with 21+ pieces. Restricting to absolute returned scores up to 100 cp gives 55.5%. Among 3,018 such high-material calls, 5,674 of 6,036 king perspectives use region 1, including 3,973 g1 and 733 e1. 386 calls had one king on each of these relative squares. The king piece feature still distinguishes squares. This measures shared piece input rows, not information loss, internal search frequency or loss causation.

Reproduce from the archived competition directory with python -B and the following snippet.

    import chess, gzip, json
    from collections import Counter
    from pathlib import Path
    s = Counter()
    for file in Path('evidence').glob('cpu*/match.jsonl.gz'):
        with gzip.open(file) as stream:
            for r in map(json.loads, stream):
                if r['event'] != 'move' or r['engine'] != 'wide512':
                    continue
                b = chess.Board(r['request']['fen'])
                high = len(b.piece_map()) >= 21
                cp = r['response'].get('score_cp')
                close = cp is not None and abs(cp) <= 100
                s[close, high] += r['elapsed_ms']
                if high and close:
                    kings = [b.king(chess.WHITE), b.king(chess.BLACK) ^ 56]
                    s['calls'] += 1
                    s['both'] += set(kings) == {4, 6}
                    for sq in kings:
                        s[chess.square_name(sq)] += 1
                        s['shared'] += 2 * (sq // 16) + (sq % 8 // 4) == 1
    print(s)

Local joint fast/run-4/verified.json on 837 quiet positions. Joint vs shallow 512 absolute error fell 10.40 cp at 7?8 pieces, 5.91 at 9?20, rose 0.025 at 21?32. The last band has 277 positions. On 500 timed positions at 21?32 pieces the joint choice lost 0.946 cp on average. The two samples and metrics differ. Reusing the 720 decisions.csv keys from the initial and joint screens, the identical conventional 512 changed choices 13 times between two-second runs and epoch four changed 6. The joint node adjustment changed 12. No independent replication inferred.

Proposal only. Split region 1 into e1/f1, g1, h1 and e2?h2 with the remaining seven regions unchanged. As a support check, sampled 64 blocks of 1,024 rows at integer numpy.linspace starts from zero to count minus 1,024 in each original 0-00, 1-00, 2-00 bin shard (little-endian int16, 40 columns, column 38 packed kings, black square XOR 56). Checked against piece columns 4 through 35. Each new group occupied at least 4.7% of all perspectives in each sampled shard. Convenience sample only. Measure refresh and cache cost with duplicated rows and identical searches before training. Test any trained challenger directly against same-data shallow 512 on fresh reversed-colour opening pairs with separate balanced and uneven strata and competition-clock confirmation. No predicted Elo.
