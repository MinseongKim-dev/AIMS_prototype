"""docker-compose.yml and docker/.env.example: the optional tunnel profiles must not break a plain `up`.
Run: python demo/tests/test_compose.py"""
import re
from pathlib import Path

from _util import PROTO, run

COMPOSE = (PROTO / 'docker-compose.yml').read_text(encoding='utf-8')
ENV = (PROTO / 'docker' / '.env.example').read_text(encoding='utf-8')


def services():
    try:
        import yaml
    except ImportError:
        print('skipped: PyYAML is not installed')
        return None
    return yaml.safe_load(COMPOSE)['services']


def test_the_backend_has_no_profile_and_stays_up_across_reboots():
    s = services()
    if s is None:
        return
    assert 'profiles' not in s['aims'] and s['aims']['restart'] == 'unless-stopped'
    assert s['aims']['ports'] == ['127.0.0.1:${AIMS_PORT:-8000}:8000']           # not exposed beyond the host


def test_tunnels_are_profiles_that_start_with_the_backend_and_come_back_after_a_reboot():
    s = services()
    if s is None:
        return
    for name in ('tunnel', 'ngrok'):
        assert s[name]['profiles'] == [name] and s[name]['restart'] == 'unless-stopped'
        assert s[name]['depends_on'] == ['aims'] and 'ports' not in s[name]
    assert s['ngrok']['command'] == 'http --url=${NGROK_DOMAIN:-} aims:8000'
    assert s['ngrok']['environment'] == {'NGROK_AUTHTOKEN': '${NGROK_AUTHTOKEN:-}'}


def test_no_variable_of_an_optional_profile_is_required():
    """compose interpolates every service, also those of an inactive profile: `:?` would break `up` for everyone."""
    required = re.findall(r'\$\{(\w+):\?', COMPOSE)
    assert required == ['AIMS_API_TOKEN'], required


def test_env_example_names_the_tunnel_variables_and_holds_no_secret():
    for name in ('AIMS_API_TOKEN', 'TUNNEL_TOKEN', 'NGROK_AUTHTOKEN', 'NGROK_DOMAIN'):
        assert re.search(rf'^{name}=$', ENV, re.M), f'{name}= (empty) missing from docker/.env.example'


if __name__ == '__main__':
    run(globals())
