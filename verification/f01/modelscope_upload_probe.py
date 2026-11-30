"""Upload only the F01 diagnostic to the existing private global Studio."""
import argparse
import hashlib
import os
from pathlib import Path

REPO = 'ForgeStudio2026/forge-f01-gpu'
ENDPOINT = 'https://www.modelscope.ai'
REMOTE = 'app.py'


def transfer(api, source, upload=False):
    print('STAGE: account verification', flush=True)
    if api.whoami().username.casefold() != 'forgestudio2026':
        raise ValueError('Wrong ModelScope account')
    print('STAGE: Studio metadata', flush=True)
    api.get_repo(REPO, 'studio')
    print('STAGE: Studio file listing', flush=True)
    files = api.list_repo_files(REPO, 'studio')
    # Fail closed on unknown response schema; never overwrite an existing file.
    if not isinstance(files, list):
        raise ValueError('Unexpected file listing')
    paths = []
    for item in files:
        if isinstance(item, dict):
            path = item.get('Path') or item.get('path')
        else:
            path = getattr(item, 'path', None)
        if not isinstance(path, str) or not path:
            raise ValueError('Unrecognized file entry')
        paths.append(path)
    if REMOTE in paths:
        return 'EXISTS_NO_OVERWRITE'
    if not upload:
        return 'READY_READ_ONLY'
    api.upload_file(REPO, 'studio', str(source), REMOTE)
    remote = Path(api.download_file(REPO, 'studio', REMOTE))
    if hashlib.sha256(remote.read_bytes()).digest() != hashlib.sha256(source.read_bytes()).digest():
        raise ValueError('Uploaded file hash mismatch')
    return 'UPLOAD_VERIFIED'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--upload', action='store_true')
    args = parser.parse_args()
    token = os.environ.get('MODELSCOPE_API_TOKEN')
    if not token:
        print('BLOCKED: missing global ModelScope token')
        return 2
    source = Path(__file__).with_name('modelscope_compute_probe.py')
    try:
        from modelscope_hub import HubApi
        print('STAGE: SDK initialization', flush=True)
        api = HubApi(token=token, endpoint=ENDPOINT)
        print(transfer(api, source, args.upload))
    except Exception as exc:
        # Never emit remote errors that may contain credentials or request URLs.
        status = getattr(exc, 'status_code', None)
        print('BLOCKED:', type(exc).__name__, 'HTTP:', status if isinstance(status, int) else 'unknown')
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
