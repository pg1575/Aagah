"""Search forgives Indian spelling: misspellings, old names, dropped or doubled letters, Hindi script, states."""
import pytest

from aagah_api import fuzzy, geo


@pytest.mark.parametrize('typed,expected', [
    ('manaly', 'Manali'), ('kulu', 'Kullu'), ('hrishikesh', 'Rishikesh'), ('shimlah', 'Shimla'), ('simla', 'Shimla'),
    ('dharmshala', 'Dharamshala'), ('banglore', 'Bengaluru'), ('bombay', 'Mumbai'), ('jaipurr', 'Jaipur'),
    ('pondicheri', 'Pondicherry'), ('varansi', 'Varanasi'), ('kanyakumary', 'Kanyakumari'),
])
def test_misspelt_and_old_names_find_the_place(typed, expected):
    labels = [h['label'] for h in geo.search(typed, 5)[:3]]
    assert expected in labels, labels


def test_exact_search_is_unchanged_and_not_marked_fuzzy():
    r = geo.search('manali', 5)
    assert r[0]['label'] == 'Manali' and not r[0].get('fuzzy')
    assert geo.search('110001', 3)[0]['ref'] == '110001'


def test_states_are_searchable():
    r = geo.search('goa', 5)
    assert r[0]['kind'] == 'state' and r[0]['label'] == 'Goa' and r[0]['ref'] == 'state:Goa'


def test_sound_keys():
    assert fuzzy.key('Kullu') == fuzzy.key('Kulu') and fuzzy.key('Shimla') == fuzzy.key('Simla')
    assert fuzzy.key('मनाली') == fuzzy.key('Manali')
    assert fuzzy.key('Ooty') != fuzzy.key('Agra')
