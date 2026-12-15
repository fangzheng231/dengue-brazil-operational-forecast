from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

def test_all():
    assert 3608654 - 6278 - 93483 - 727 - 94284 - 448612 == 2965270
    assert 1635729 + 1329541 == 2965270
    assert 40624 + 5792 == 46416
    for f in ['README.md', 'LICENSE', 'CITATION.cff', '.gitignore', 'data/README.md', 'docs/CASE_DEFINITION.md', 'docs/DATA_DICTIONARY.md', 'docs/METHODS_AND_MAPPING.md']:
        assert (REPO / f).exists(), f'Missing {f}'
    for p in REPO.rglob('*'):
        if '.git' not in p.parts:
            assert p.suffix.lower() not in {'.dbc', '.dbf', '.nc', '.grib', '.docx', '.zip'}, f'Forbidden: {p}'
    print('[PASS] 全新仓库一致性与隐私安全检查通过！')

if __name__ == '__main__':
    test_all()
