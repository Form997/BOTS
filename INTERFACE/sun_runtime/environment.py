"""Explicit synthetic input feed; not a physical sensor or prerecorded state.

Host translates a deterministic environment schedule into DCL observation
frames. Existing DCL language, mission, approval and resource rules are unchanged.
"""
from DCL.life import LifeError

FEEDS = ('unknown', 'recovery')


def observation(feed, next_tick):
    if feed not in FEEDS or type(next_tick) is not int or next_tick < 1:
        raise LifeError('Invalid synthetic environment feed or tick.')
    if feed == 'unknown':
        return {}
    # Eight virtual warm intervals followed by shelter. These are abstract
    # sensor units; they are not degrees Celsius or measured weather.
    return {'warmth': 90 if next_tick <= 8 else 50,
            'food_near': 1, 'water_near': 1}


def describe(feed):
    return {'feed': feed, 'source': 'synthetic_environment',
            'clock_observations': 'missing_sensors_unknown' if feed == 'unknown' else 'deterministic_recovery_schedule',
            'physical_sensor': False, 'clock_schedule': 'committed_tick_not_wall_time',
            'history_note': 'All inputs are synthetic; current feed configuration does not label past manual or clock frames.'}
