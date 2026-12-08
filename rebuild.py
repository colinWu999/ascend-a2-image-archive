"""Reproduce the r246 linux/arm64 archive from public SWR blobs."""
import base64
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import time
import requests

REGISTRY = 'https://swr.cn-north-12.myhuaweicloud.com'
REPO = 'atlas_inference/vllm-ascend'
ARCHIVE = Path(os.environ['RUNNER_TEMP']) / 'vllm-ascend-a2-openeuler-arm64-20261207-r246.tar'
SIZE = 9120952320
SHA256 = 'b62e375745b04a39c0725753ff96d36e60a693b3e21b7aef2b6a935383ecd414'

def fetch(task):
    offset, length, digest = task
    with ARCHIVE.open('r+b') as target, requests.Session() as session:
        done = 0
        hasher = hashlib.sha256()
        for attempt in range(8):
            try:
                response = session.get(REGISTRY + '/swr/auth/v2/registry/auth/',
                    params={'service':'dockyard', 'scope':f'repository:{REPO}:pull'}, timeout=30)
                response.raise_for_status()
                auth = response.json()
                headers = {'Authorization':'Bearer ' + (auth.get('token') or auth['access_token']),
                           'Accept-Encoding':'identity'}
                if done:
                    headers['Range'] = f'bytes={done}-'
                with session.get(f'{REGISTRY}/v2/{REPO}/blobs/sha256:{digest}', headers=headers,
                                 timeout=(30,100), stream=True) as blob:
                    blob.raise_for_status()
                    if blob.status_code == 200:
                        done = 0
                        hasher = hashlib.sha256()
                    elif blob.status_code != 206 or not blob.headers.get('Content-Range','').startswith(f'bytes {done}-'):
                        raise ValueError('Unexpected range')
                    target.seek(offset + done)
                    for chunk in blob.raw.stream(1024*1024, decode_content=False):
                        if done + len(chunk) > length:
                            raise ValueError('Blob length exceeds descriptor')
                        target.write(chunk)
                        hasher.update(chunk)
                        done += len(chunk)
                if done != length:
                    raise ValueError('Incomplete blob')
                if hasher.hexdigest() != digest:
                    done = 0
                    hasher = hashlib.sha256()
                    raise ValueError('Blob checksum mismatch')
                print('Verified',digest[:12],length,flush=True)
                return
            except Exception as error:
                print('Retry',digest[:12],attempt+1,type(error).__name__,flush=True)
                if attempt == 7:
                    raise RuntimeError(f'Unable to fetch {digest}') from None
                time.sleep(min(30, 2**attempt))

def main():
    tasks = []
    with ARCHIVE.open('wb') as file:
        for entry in json.loads(Path('layout.json').read_text()):
            if 'literal' in entry:
                file.write(base64.b64decode(entry['literal']))
            else:
                tasks.append((file.tell(),entry['length'],entry['sha256']))
                file.seek(entry['length'], 1)
        assert file.tell() == SIZE
        file.truncate()
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        list(pool.map(fetch,tasks))
    with ARCHIVE.open('rb') as file:
        assert hashlib.file_digest(file,'sha256').hexdigest() == SHA256
    print('Verified complete archive', SHA256, flush=True)

if __name__ == '__main__':
    main()

