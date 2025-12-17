from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))

from logger import BotLogger
from state import StateManager, BotState


def test_logger_and_state():
    log_dir = Path('data/logs')
    log_dir.mkdir(parents=True, exist_ok=True)
    logger = BotLogger(log_dir)
    logger.log_event('TEST_EVENT', nav_base=123.45, reason='unit_test')

    state_path = Path('data/state.json')
    sm = StateManager(state_path)
    s = sm.load()
    s.global_tick_count += 1
    sm.save(s)
    s2 = sm.load()
    assert s2.global_tick_count == s.global_tick_count
    print('logger/state tests passed')


if __name__ == '__main__':
    test_logger_and_state()
