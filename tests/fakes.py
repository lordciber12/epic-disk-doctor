# Copyright (c) 2026 Anthony Atencio (Elementx Corporation) - MIT
"""Build FAKE Windows (Epic Games Launcher) and Linux (Heroic) layouts in a
temp folder. All data is invented; nothing here is real launcher data."""
import json
import os
import sys
import time

GUID_MOVED = "A1B2C3D4E5F60718293A4B5C6D7E8F90"
GUID_OK = "0F1E2D3C4B5A69788796A5B4C3D2E1F0"
GUID_ORPHAN = "11112222333344445555666677778888"
GUID_LOST = "99998888777766665555444433332222"
DAY = 86400


def write(path, data, mtime=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    mode = "wb" if isinstance(data, bytes) else "w"
    with open(path, mode) as fh:
        fh.write(data)
    if mtime is not None:
        os.utime(path, (mtime, mtime))
    return path


def blob(path, size):
    """Create a file of `size` bytes (sparse where the OS supports it)."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.truncate(size)


def game_dir(path, guid, size, bps_size=0):
    blob(os.path.join(path, "Game", "data.pak"), size)
    write(os.path.join(path, ".egstore", guid + ".manifest"), b"FAKE-MANIFEST")
    if bps_size:
        blob(os.path.join(path, ".egstore", "bps", "partial.chunk"), bps_size)
    return path


def item_bytes(app, name, guid, install, size, bom=True, crlf=True):
    egstore = install + "/.egstore"
    data = {
        "FormatVersion": 0, "bIsIncompleteInstall": False, "LaunchCommand": "",
        "LaunchExecutable": "Game/Game.exe", "ManifestLocation": egstore,
        "ManifestHash": "FAKEHASH", "bIsApplication": True, "bIsExecutable": True,
        "bIsManaged": False, "bNeedsValidation": False, "bRequiresAuth": True,
        "bAllowMultipleInstances": False, "bCanRunOffline": True,
        "bAllowUriCmdArgs": True, "bLaunchElevated": False,
        "BaseURLs": ["https://example.invalid/"], "BuildLabel": "FAKE",
        "AppCategories": ["public", "games", "applications"],
        "ChunkDbs": [], "CompatibleApps": [], "DisplayName": name,
        "InstallationGuid": guid, "InstallLocation": install,
        "InstallSessionId": "FAKESESSION", "InstallTags": [], "InstallComponents": [],
        "HostInstallationGuid": "", "PrereqIds": [], "PrereqSHA1Hash": "",
        "LastPrereqSucceededSHA1Hash": "", "StagingLocation": egstore + "/bps",
        "TechnicalType": "", "VaultThumbnailUrl": "", "VaultTitleText": "",
        "InstallSize": size, "MainWindowProcessName": "", "ProcessNames": [],
        "BackgroundProcessNames": [], "IgnoredProcessNames": [],
        "DlcProcessNames": [], "MandatoryAppFolderName": "", "OwnershipToken": "false",
        "CompleteManifestPath": egstore + "/" + guid + ".manifest",
        "AppName": app, "AppVersionString": "1.0.0", "MainGameAppName": app,
        "MainGameCatalogNamespace": "fake", "MainGameCatalogItemId": "fake",
        "CatalogNamespace": "fake", "CatalogItemId": "fake",
    }
    text = json.dumps(data, indent="\t")
    if crlf:
        text = text.replace("\n", "\r\n") + "\r\n"
    return (b"\xef\xbb\xbf" if bom else b"") + text.encode("utf-8")


def build_windows(base, scale=1024, moved_bom=True):
    """-> dict of useful paths. scale = bytes per 'unit' of data."""
    pd = os.path.join(base, "ProgramData")
    la = os.path.join(base, "LocalAppData")
    home = os.path.join(base, "home")
    lib = os.path.join(base, "NewLibrary")
    old = os.path.join(base, "OldDrive", "Epic Games")
    manifests = os.path.join(pd, "Epic", "EpicGamesLauncher", "Data", "Manifests")
    ok_dir = game_dir(os.path.join(base, "Games", "Healthy Game"), GUID_OK, 4 * scale, 1 * scale)
    moved_dir = game_dir(os.path.join(lib, "Moved Game"), GUID_MOVED, 10 * scale)
    orphan_dir = game_dir(os.path.join(lib, "Old Orphan"), GUID_ORPHAN, 6 * scale, 1 * scale)
    lost_old = old + "/Lost Game"
    moved_old = old + "/Moved Game"
    item_moved = write(os.path.join(manifests, "AAAA1111.item"),
                       item_bytes("MovedApp", "Moved Game", GUID_MOVED, moved_old, 10 * scale, bom=moved_bom))
    item_ok = write(os.path.join(manifests, "BBBB2222.item"),
                    item_bytes("HealthyApp", "Healthy Game", GUID_OK, ok_dir.replace("\\", "/"), 4 * scale,
                               bom=False, crlf=False))
    item_lost = write(os.path.join(manifests, "CCCC3333.item"),
                      item_bytes("LostApp", "Lost Game", GUID_LOST, lost_old, 2 * scale))
    dat = {"InstallationList": [
        {"InstallLocation": moved_old, "NamespaceId": "fake", "ItemId": "fake",
         "ArtifactId": "MovedApp", "AppVersion": "1.0.0", "AppName": "MovedApp"},
        {"InstallLocation": ok_dir.replace("\\", "/"), "NamespaceId": "fake", "ItemId": "fake",
         "ArtifactId": "HealthyApp", "AppVersion": "1.0.0", "AppName": "HealthyApp"}]}
    dat_path = write(os.path.join(pd, "Epic", "UnrealEngineLauncher", "LauncherInstalled.dat"),
                     json.dumps(dat, indent=4))
    saved = os.path.join(la, "EpicGamesLauncher", "Saved")
    blob(os.path.join(saved, "webcache_4430", "data.bin"), 8 * scale)
    blob(os.path.join(saved, "Logs", "launcher.log"), 2 * scale)
    blob(os.path.join(saved, "Crashes", "dump.dmp"), 3 * scale)
    # bait: credential-like files that must never be opened
    bait = [write(os.path.join(manifests, "user.json"), '{"token": "FAKE-NOT-REAL"}'),
            write(os.path.join(saved, "Config", "Windows", "GameUserSettings.ini"), "[Auth]\nToken=FAKE\n"),
            write(os.path.join(saved, "Config", "Windows", "tokens.json"), "{}"),
            write(os.path.join(saved, "webcache_4430", "Cookies"), "FAKE")]
    return dict(base=base, programdata=pd, localappdata=la, home=home, library=lib,
                moved_new=moved_dir, moved_old=moved_old, orphan=orphan_dir, ok=ok_dir,
                item_moved=item_moved, item_ok=item_ok, item_lost=item_lost, dat=dat_path,
                saved=saved, bait=bait, manifests=manifests, state=os.path.join(base, "state"))


def build_heroic(base, scale=1024):
    home = os.path.join(base, "home")
    cfg = os.path.join(home, ".config", "heroic")
    legendary = os.path.join(cfg, "legendaryConfig", "legendary")
    lib = os.path.join(home, "Games", "Heroic")
    ok_dir = game_dir(os.path.join(lib, "Healthy Heroic"), GUID_OK, 5 * scale)
    moved_dir = game_dir(os.path.join(base, "Disk2", "Heroic", "Moved Heroic"), GUID_MOVED, 9 * scale)
    orphan_dir = game_dir(os.path.join(lib, "Orphan Heroic"), GUID_ORPHAN, 3 * scale)
    old = os.path.join(base, "OldDisk", "Heroic")
    installed = {
        "HeroicOk": {"app_name": "HeroicOk", "title": "Healthy Heroic", "install_path": ok_dir,
                     "executable": "Game/Game.exe", "install_size": 5 * scale, "egl_guid": GUID_OK,
                     "version": "1"},
        "HeroicMoved": {"app_name": "HeroicMoved", "title": "Moved Heroic",
                        "install_path": old + "/Moved Heroic", "executable": "Game/Game.exe",
                        "install_size": 9 * scale, "egl_guid": GUID_MOVED, "version": "1"},
    }
    inst = write(os.path.join(legendary, "installed.json"), json.dumps(installed, indent=2) + "\n")
    bait = [write(os.path.join(legendary, "user.json"), '{"access_token": "FAKE-NOT-REAL"}'),
            write(os.path.join(cfg, "config.json"), '{"token": "FAKE"}')]
    now = time.time()
    write(os.path.join(cfg, "logs", "old-heroic.log"), "x" * 100, now - 45 * DAY)
    blob(os.path.join(cfg, "logs", "old-big.log"), 7 * scale)
    os.utime(os.path.join(cfg, "logs", "old-big.log"), (now - 90 * DAY, now - 90 * DAY))
    write(os.path.join(cfg, "logs", "fresh.log"), "y" * 100, now - 1 * DAY)
    blob(os.path.join(cfg, "Cache", "blob"), 4 * scale)
    blob(os.path.join(lib, "Prefixes", "default", "Some Game", "drive_c", "x.bin"), 20 * scale)
    return dict(base=base, home=home, cfg=cfg, installed=inst, library=lib, ok=ok_dir,
                moved_new=moved_dir, moved_old=old + "/Moved Heroic", orphan=orphan_dir,
                bait=bait, state=os.path.join(base, "state"), disk2=os.path.join(base, "Disk2", "Heroic"))


if __name__ == "__main__":  # python -m tests.fakes DIR  -> prints layout paths
    target = sys.argv[1]
    gib = 1024 ** 3
    w = build_windows(os.path.join(target, "win"), scale=gib // 2)
    h = build_heroic(os.path.join(target, "lin"), scale=gib // 2)
    print(json.dumps({"windows": {k: v for k, v in w.items() if isinstance(v, str)},
                      "heroic": {k: v for k, v in h.items() if isinstance(v, str)}}, indent=2))
