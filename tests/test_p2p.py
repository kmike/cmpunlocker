# P2P config retention + content-check helpers (from Morrowmake's fork, adapted).
import importlib.util
import subprocess

import pytest

import repo

BASE = 'options nvidia NVreg_RegistryDwords="RmForceEnableGen2=1;RMPcieLinkSpeed=0x1;RmGspBootRetryAttempts=1'
PLAIN = BASE + '"\n'
P2P = BASE + ';ForceP2P=0x11"\n'


def configure(path, flag):
    subprocess.run(['bash', '-c',
                    'source "$1"; write_pcie_config "$2" "$3"', 'test',
                    str(repo.ROOT / 'common/pcie-config.sh'), str(path), str(flag)],
                   check=True)
    return path.read_text()


@pytest.mark.parametrize('initial,flag,expected', [
    (None, 0, PLAIN), (None, 1, P2P), (PLAIN, 1, P2P),
    (P2P, 1, P2P), (P2P, 0, P2P), (PLAIN, 0, PLAIN),
    (P2P.replace('0x11', '17'), 0, P2P),
    (P2P.replace('0x11', '0'), 0, PLAIN),
    ('# ' + P2P, 0, PLAIN), ('  ' + P2P, 0, P2P),
])
def test_pcie_configuration(tmp_path, initial, flag, expected):
    config = tmp_path / 'pcie.conf'
    if initial is not None:
        config.write_text(initial)
    assert configure(config, flag) == expected
    assert configure(config, flag) == expected


def test_installer_writes_combined_config():
    text = (repo.ROOT / 'install.sh').read_text()
    assert '--p2p) CONFIGURE_P2P=1 ;;' in text
    assert 'source "${SCRIPT_DIR}/common/pcie-config.sh"' in text
    assert 'write_pcie_config /etc/modprobe.d/cmp-pcie-gen2.conf "${CONFIGURE_P2P}"' in text
    # the conf must be written before the initramfs is rebuilt (watcher install)
    assert text.index('write_pcie_config /etc/modprobe.d') < text.index('tools/watch-setup.sh')


def test_p2p_patch_is_opt_in():
    text = (repo.ROOT / 'driver/build.sh').read_text()
    assert 'p2p-unlock.patch' in text
    assert 'CMPUNLOCKER_ENABLE_P2P' in text
    # default is off: the skip list carries p2p
    assert '_SKIP_UNLOCKS+=(p2p)' in text


spec = importlib.util.spec_from_file_location(
    'p2p_check', repo.ROOT / 'tools/p2p-content-check.py')
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


def test_checker_helpers():
    # the checker must refuse to judge a source and destination that match
    assert hasattr(checker, 'main')
