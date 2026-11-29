@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
    echo Save this CMD file in the FlightMonitor project root.
    exit /b 1
)
".venv\Scripts\python.exe" -c "import sys; from pathlib import Path; p=Path(sys.argv.pop(1)); exec(compile(p.read_text(encoding='utf-8').split('# === PYTHON ===\n',1)[1],str(p),'exec'))" "%~f0" %*
exit /b %errorlevel%
# === PYTHON ===
import argparse
import datetime
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

# Explicit allowlist. No recursive wildcard cleanup of the repository.
ITEMS = {
    'flight_console.py.bak': 'backups',
    'florence_overlay.py.bak': 'backups',
    'flight_monitor_diagnostics.log': 'logs',
    'output.txt': 'reports',
    'florence_fixture_results': 'experiment-results',
    'florence_ovd_results': 'experiment-results',
    'florence_plate_results': 'experiment-results',
    'fictional_camera_target.png': 'generated-fixtures',
    '__pycache__': 'cache',
    'archive.zip': 'dataset-backup',
}
EXPERIMENTS = {
    'florence_fixture_benchmark.py': 'local-experiments',
    'florence_ovd_test.py': 'local-experiments',
    'florence_plate_test.py': 'local-experiments',
    'florence_resolution_test.py': 'local-experiments',
    'florence_test_images': 'experiment-inputs',
}


def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args])


def tracked_paths(root):
    return {os.fsdecode(p).replace('\\', '/').casefold()
            for p in git(root, 'ls-files', '-z').split(b'\0') if p}


def is_tracked(name, tracked):
    n = name.casefold()
    return any(p == n or p.startswith(n + '/') for p in tracked)


def reparse(path):
    s = path.lstat()
    return path.is_symlink() or bool(getattr(s, 'st_file_attributes', 0) & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 1024))


def present(path):
    return os.path.lexists(path)


def save_manifest(path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, indent=2), encoding='utf-8')
    os.replace(tmp, path)


def plan(root, tracked, experiments):
    selected = dict(ITEMS)
    if experiments:
        selected.update(EXPERIMENTS)
    moves = []
    for name, group in selected.items():
        src = root / name
        if not present(src):
            continue
        if is_tracked(name, tracked):
            print('KEEP tracked:', name)
            continue
        if reparse(src):
            print('KEEP linked/junction path:', name)
            continue
        if name == 'archive.zip' and not (root / 'archive' / 'google_images').is_dir():
            print('KEEP ZIP: extracted dataset not found')
            continue
        moves.append({'source': name, 'destination': group + '/' + name})
    return moves


def main():
    parser = argparse.ArgumentParser(description='Reversible, allowlisted FlightMonitor cleanup. Default is preview.')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--apply', action='store_true')
    mode.add_argument('--restore', type=Path, metavar='BACKUP_FOLDER')
    parser.add_argument('--archive-experiments', action='store_true', help='Also archive specified untracked Florence benchmark scripts and test images.')
    args = parser.parse_args()
    root = Path.cwd().resolve()
    gitroot = Path(os.fsdecode(git(root, 'rev-parse', '--show-toplevel')).strip()).resolve()
    if root != gitroot or not (root / 'flight_console.py').is_file():
        raise RuntimeError('Run only from the actual FlightMonitor repository root.')
    tracked = tracked_paths(root)
    backup_root = root.parent / (root.name + '_CleanupBackup')
    if present(backup_root) and (reparse(backup_root) or not backup_root.is_dir()):
        raise RuntimeError('Backup location is not a normal directory.')
    if args.restore:
        folder = args.restore.resolve()
        if folder.parent != backup_root.resolve() or reparse(folder):
            raise RuntimeError('Restore only from a direct dated folder in ' + str(backup_root))
        manifest = folder / 'manifest.json'
        data = json.loads(manifest.read_text(encoding='utf-8'))
        if Path(data['project']).resolve() != root:
            raise RuntimeError('Manifest belongs to a different project.')
        allowed = dict(ITEMS, **EXPERIMENTS)
        for entry in data['moves']:
            name = entry['source']
            if name not in allowed or entry['destination'] != allowed[name] + '/' + name:
                raise RuntimeError('Unexpected manifest entry; restore aborted.')
            old, new = folder / entry['destination'], root / name
            if not present(old):
                print('SKIP already restored or never moved:', name)
                continue
            if reparse(old) or reparse(old.parent) or present(new) or is_tracked(name, tracked):
                print('SKIP restore collision or protected path:', name)
                continue
            old.rename(new)
            print('RESTORED', name)
        return
    print('Git working tree (existing changes are preserved):', flush=True)
    subprocess.run(['git', '-C', str(root), 'status', '--short', '--untracked-files=no'], check=True)
    moves = plan(root, tracked, args.archive_experiments)
    print('\n' + ('APPLY' if args.apply else 'PREVIEW ONLY') + ':', len(moves), 'items')
    for entry in moves:
        print('  ' + entry['source'] + ' -> ' + entry['destination'])
    if not args.apply or not moves:
        print('No files moved. Use --apply to archive the listed items.')
        return
    folder = backup_root / datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    folder.mkdir(parents=True, exist_ok=False)
    manifest = folder / 'manifest.json'
    data = {'project': str(root), 'moves': moves}
    save_manifest(manifest, data)
    failures = 0
    for entry in moves:
        src, dst = root / entry['source'], folder / entry['destination']
        try:
            if reparse(src) or present(dst):
                raise RuntimeError('Linked source or destination already exists')
            dst.parent.mkdir(parents=True, exist_ok=True)
            src.rename(dst)
            print('ARCHIVED', entry['source'])
        except (OSError, RuntimeError) as exc:
            failures += 1
            print('NOT MOVED:', entry['source'], '-', exc)
    print('\nBackup:', folder)
    print('Restore: Clean_FlightMonitor.cmd --restore "' + str(folder) + '"')
    print('Failed moves:', failures)
    print('No permanent deletions performed; tracked files and environments untouched.')
    if failures:
        sys.exit(1)


if __name__ == '__main__':
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        print('Cleanup stopped:', exc, file=sys.stderr)
        sys.exit(1)
