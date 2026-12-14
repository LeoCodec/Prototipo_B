from pathlib import Path

def test_installer_is_per_user_and_preserves_data():
    s=(Path(__file__).resolve().parents[1]/'installer/IPPLIAP_Setup.iss').read_text(encoding='utf-8')
    assert 'PrivilegesRequired=lowest' in s
    assert '[UninstallDelete]' not in s and '[InstallDelete]' not in s
    assert 'AppMutex=IPPLIAPDesktopPanelV1,IPPLIAPDesktopServerV1' in s
    assert 'DefaultDirName={localappdata}\\Programs\\IPPLIAP Desktop' in s
    assert 'Firewall' not in s and 'caddy.exe' not in s
