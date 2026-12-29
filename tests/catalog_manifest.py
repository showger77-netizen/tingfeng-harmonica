"""Expected public library, independent of paging, search and user scores."""
import json
from pathlib import Path
BASE = Path(__file__).resolve().parent
CORE = set('sky always free farewell old grace birthday star tiger sakura silent scale chromatic breath slide book-mary book-bee book-row'.split())
CORE.update('book-jasmine book-kangding book-canon book-elise book-joy book-danube book-traumerei book-wings book-danny book-homesweet book-dreaming book-redriver book-susanna book-greensleeves book-scarborough book-swan book-newworld book-lullaby book-minuet book-turkish'.split())
JAY = set('jay-daoxiang jay-feng jay-anhao jay-geiwoyishougedeshijian jay-dengnixiake'.split())
def catalog():
    pop = ['pop-'+n for n in (BASE/'pop-selection.txt').read_text('utf8').split()]
    world = [s['id'] for s in json.loads((BASE/'results/world-list.json').read_text('utf8'))]
    ids = [*CORE, *JAY, *pop, *world]
    assert len(ids) == len(set(ids))
    return set(ids)

def verify_catalog(page):
    expected = catalog()
    actual = page.evaluate("Wind.library.map(s=>s.id)")
    assert len(actual) == len(expected) and set(actual) == expected, (len(actual), set(actual)^expected)
    return len(actual)
