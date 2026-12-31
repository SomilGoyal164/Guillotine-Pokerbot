'''
TELL: the writer reproduces the golden files byte for byte from a replay of
their hands, pkbot.tell parses them to their .expected.json, and
engine-made logs round-trip and pass the golden checker.
'''
import gzip
import io
import json
import shutil
from pathlib import Path

import pytest
from conftest import golden_check

from engine import rules, tell
from engine.engine import MatchResult, run_match
from engine.limits import Limits
from engine.rules import Action, Game
from pkbot import tell as reader

HERE = Path(__file__).resolve().parent
GOLDEN = HERE / 'golden'
BOTS = HERE / 'bots'
TELLS = sorted(GOLDEN.glob('*.tell'))


def expected(path):
    return json.loads(path.with_suffix('.expected.json').read_text())


@pytest.mark.parametrize('path', TELLS, ids=lambda p: p.stem)
def test_parser_gives_expected_json(path):
    match = reader.load(path)
    want = expected(path)
    assert match.header == want['header']
    assert [h.as_dict() for h in match.hands] == want['hands']
    assert match.footer == want['footer']
    assert [h.as_dict() for h in reader.read(path)] == want['hands']
    assert reader.summary(path) == want['footer']


def replay(h, game):
    '''
    A golden hand rebuilt through rules.py from its parse. Hidden holes get
    any unused cards; the caller hides them again.
    '''
    holes = {s: h['holes'][s] for s in 'ab'}
    used = set(holes['a'] + holes['b'] + h['board']) - {'??'}
    spare = iter(c for c in rules.DECK if c not in used)
    holes = {s: [c if c != '??' else next(spare) for c in holes[s]] for s in 'ab'}
    head = holes['a'] + holes['b'] + h['board']
    hand = rules.new_hand(game, h['button'].lower(), tuple(head) + tuple(c for c in rules.DECK if c not in head))
    for seg in h['segments']:
        if seg['kind'] == 'guillotine':
            choice = {s: Action('keep') if seg[s] == 'k' else Action('sacrifice', card=seg[s]) for s in 'ab'}
            hand = rules.play_guillotine(hand, choice, seg['forced'])
        for a in seg.get('actions', []):
            hand = rules.play_bet(hand, Action(a['action'], to=a.get('to')), a.get('forced'))
    return hand


@pytest.mark.parametrize('path', TELLS, ids=lambda p: p.stem)
def test_writer_reproduces_golden_file(path):
    want = expected(path)
    head = want['header']
    game = Game(hands=head['hands'], stack=head['stack'], sb=head['sb'], bb=head['bb'])
    result = MatchResult(game=game, seed=0)
    out = io.StringIO()
    log = tell.TellWriter(out, match=head['match'], game=game, names=(head['a'], head['b']),
                          engine=head['engine'], phase=head.get('phase'))
    for h in want['hands']:
        hand = replay(h, game)
        result.hands.append(hand)
        result.time_ms.append(h['time_ms'])
        line = tell.hand_line(h['hand'], hand, h['time_ms'])
        # Hidden holes: the server never writes them, but the example has one.
        for s, i in (('a', 0), ('b', 1)):
            if '??' in h['holes'][s]:
                parts = line.split('\t')
                holes = parts[2].split(' ')
                holes[i] = '????'
                parts[2] = ' '.join(holes)
                line = '\t'.join(parts)
        out.write(line + '\n')
    if any('??' in h['holes']['a'] + h['holes']['b'] for h in want['hands']):
        # Hidden hands can't be scored, so the footer comes from the file.
        log.finish(want['footer'])
    else:
        assert result.stats() == want['footer']
        log.finish(result.stats())
    assert out.getvalue() == path.read_text()


def test_board_groups_and_net_sign():
    assert tell.board([]) == ''
    assert tell.board(['2c', '7d', '9h']) == '2c7d9h'
    assert tell.board(['2c', '7d', '9h', 'Ks', '3s']) == '2c7d9h Ks 3s'
    assert tell.clean_name('Ann\tLee\nX') == 'Ann Lee X'
    assert tell.clean_name('  Ann  Lee ') == 'Ann Lee' and tell.clean_name(' ') == '?'
    with pytest.raises(ValueError):
        tell.fields([('match', 'm 1')])


# --- engine-made logs ---------------------------------------------------------------


def engine_log(tmp_path, a, b, hands, seed, **kw):
    path = tmp_path / f'm_{seed}.tell'
    game = Game(hands=hands)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        log = tell.TellWriter(f, match=f'm_{seed}', game=game, names=(f'Bot {a}', f'Bot {b}'), phase='local',
                              versions={'a': 1, 'b': 2}, seed=seed)
        result = run_match(str(BOTS / f'{a}.py'), str(BOTS / f'{b}.py'), seed=seed, game=game, on_hand=log.hand, **kw)
        log.finish(result.stats())
    return path, result


def test_engine_logs_round_trip_and_pass_the_checker(tmp_path, monkeypatch):
    monkeypatch.setenv('PKB_TEST_ILLEGAL', '0.2')
    path, result = engine_log(tmp_path, 'randbot', 'randbot', 150, 21)
    match = reader.load(path)
    assert match.header['seed'] == 21 and match.header['versions'] == {'a': 1, 'b': 2}
    assert match.footer == result.stats()
    for parsed, hand, ms in zip(match.hands, result.hands, result.time_ms):
        assert parsed.net == hand.net['a'] and parsed.board == list(hand.dealt_board) and parsed.time_ms == ms
        assert parsed.final_board == list(hand.board)
        g = parsed.guillotine
        assert (g.doomed, g.cut) == (hand.doomed, hand.cut is not None) if g else hand.doomed is None
        assert parsed.holes == {s: list(hand.dealt[s]) for s in 'ab'}
        forced = [e.get('forced') for e in hand.history if e['action'] not in ('blind', 'keep', 'sacrifice')]
        assert [a.forced for seg in parsed.segments for a in seg.actions] == forced
    golden_check.check_file(path)


def test_engine_logs_with_timeouts_and_crashes_pass_the_checker(tmp_path, monkeypatch):
    monkeypatch.setenv('PKB_TEST_SLEEP', '0.15')
    # A crashes when it first acts in hand 3 (it has the button: it acts first).
    path, _ = engine_log(tmp_path, 'crash_at_3', 'slow', 6, 5, limits=Limits(per_action_ms=100, bank_ms=2000))
    text = path.read_text()
    assert '!t' in text and '!x' in text
    golden_check.check_file(path)


def test_gzip_crlf_and_unfinished_files(tmp_path):
    src = GOLDEN / 'tell-example.tell'
    for name in ('m.tell.gz', 'm.tell'):   # gzipped, whatever the name says
        gz = tmp_path / name
        with open(src, 'rb') as f, gzip.open(gz, 'wb') as g:
            shutil.copyfileobj(f, g)
        assert [h.as_dict() for h in reader.read(gz)] == expected(src)['hands']
    crlf = tmp_path / 'crlf.tell'
    crlf.write_bytes(src.read_bytes().replace(b'\n', b'\r\n'))
    assert reader.summary(crlf) == expected(src)['footer']
    cut = tmp_path / 'cut.tell'
    cut.write_text(''.join(src.read_text().splitlines(keepends=True)[:-1]))
    assert reader.summary(cut) is None and len(reader.load(cut).hands) == 5


@pytest.mark.parametrize('text, error', [
    ('#!tell 1 match=m engine=1 hands=1 stack=5 sb=1 bb=2\n#a A\n#b B\n', 'version 1'),
    ('hello\n', 'not a TELL file'),
    ('#!tell 2 match=m engine=1 hands=1 stack=5 sb=1 bb=2\n#b B\n', "'#a <name>'"),
    ('#!tell 2 match=m engine=1 hands=1 stack=5 sb=1 bb=2\n#a A\n#b B\n1\tA\tAsKd 8h7c\tq\t\t+0\t1,1\n', 'bad action'),
    ('#!tell 2 match=m engine=1 hands=1 stack=5 sb=1 bb=2\n#a A\n#b B\n1\tA\tAsKdQh \tf\t\t+0\t1,1\n', 'two cards'),
    ('#!tell 2 match=m engine=1 hands=1 stack=5 sb=1 bb=2\n#a A\n#b B\n#= hands=0\n1\tA\tAsKd 8h7c\tf\t\t-10\t1,1\n',
     'after the footer'),
    ('#!tell 2 match=m engine=1 hands=1 stack=5 sb=1 bb=2\n#a A\n#b B\n'
     '1\tA\tQsJc TcTh\tck/kk/kk/xk,k+Qd/kk\tQd8s8c 4h 3d\t-20\t1,1\n', 'unless exactly one sacrifices'),
    ('#!tell 2 match=m engine=1 hands=1 stack=5 sb=1 bb=2\n#a A\n#b B\n'
     '1\tA\tQsJc TcTh\tck/kk/kk/xJc,Th+Qd/kk\tQd8s8c 4h 3d\t-20\t1,1\n', 'unless exactly one sacrifices'),
    ('#!tell 2 match=m engine=1 hands=1 stack=5 sb=1 bb=2\n#a A\n#b B\n'
     '1\tA\tQsJc TcTh\tck/kk/kk/xk,k-8s/kk\tQd8s8c 4h 3d\t-20\t1,1\n', 'not the doomed card'),
    ('#!tell 2 match=m engine=1 hands=1 stack=5 sb=1 bb=2\n#a A\n#b B\n'
     '1\tA\tQsJc TcTh\tck/kk/kk/xk,k/kk\tQd8s8c 4h 3d\t-20\t1,1\n', 'bad guillotine segment'),
    (b'\xff\xfe not text', 'not a readable'),
])
def test_parse_errors(tmp_path, text, error):
    path = tmp_path / 'bad.tell'
    if isinstance(text, bytes):
        path.write_bytes(text)
    else:
        path.write_text(text)
    with pytest.raises(reader.TellError, match=error):
        reader.load(path)
