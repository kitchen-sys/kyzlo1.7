from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))

import utils


def test_to_raw_from_raw():
    assert utils.to_raw(1.0, 6) == 1000000
    assert utils.to_raw(0.5, 6) == 500000
    assert utils.from_raw(1500000, 6) == 1.5
    assert utils.to_raw(1.0, 9) == 1000000000
    print('utils tests passed')


if __name__ == '__main__':
    test_to_raw_from_raw()
