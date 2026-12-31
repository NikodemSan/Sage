import gzip, json, random
from collect import GAMES
from build import BOOK, sha
def starts(glob):
    return {line.split('"')[1] for f in sorted(GAMES.glob(glob)) for line in gzip.open(f,'rt') if line.startswith('[FEN "')}
if __name__ == '__main__':
    # Split by board, turn, castling rights and en passant, ignoring counters.
    key = lambda fen: ' '.join(fen.split()[:4])
    level={key(f) for f in starts('level*')}
    items=sorted({key(f):f for f in sorted(starts('uho*')) if key(f) not in level}.values())
    random.Random(6502).shuffle(items)
    assert len(items)>=1200
    BOOK.write_text(json.dumps(dict(inputs={f.name:sha(f) for f in sorted(GAMES.glob('*.gz'))},
        match=items[:600],reserve=items[600:1200],checks=items[1200:1248]),indent=1)+'\n',newline='\n')
    print(len(items),sha(BOOK))
